# MpesaAI — AI API Proxy for Kenya

OpenRouter AI models, billed via M-Pesa. Drop-in OpenAI-compatible API for Kenyan developers.

## Architecture

```
Internet → Nginx (SSL) → Next.js dashboard (port 3000)
                       → FastAPI gateway  (port 8000)
                            ├── PostgreSQL  (immutable ledger)
                            ├── Redis       (rate limiting, hold cache, job queue)
                            └── Arq worker  (billing finalization, hold reaper)
```

## Prerequisites

- VPS running Ubuntu 22.04+ (1 vCPU / 1 GB RAM minimum, 2 GB recommended)
- Docker + Docker Compose v2 installed
- A domain name with DNS A record pointing to the VPS
- Accounts on:
  - [Safaricom Developer Portal](https://developer.safaricom.co.ke) — Daraja API credentials
  - [OpenRouter](https://openrouter.ai) — AI API key
  - GitHub OAuth App and/or Google OAuth credentials (for NextAuth)

---

## Setup

### 1. Clone and configure

```bash
git clone <your-repo-url> mpesa-ai-proxy
cd mpesa-ai-proxy
cp .env.example .env
```

Edit `.env` and fill in every value:

| Variable | Description |
|---|---|
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | Database credentials |
| `DATABASE_URL` | Must match the above (format: `postgresql+asyncpg://user:pass@db:5432/dbname`) |
| `REDIS_URL` | `redis://redis:6379/0` (no change needed unless you modify the service name) |
| `OPENROUTER_API_KEY` | Your OpenRouter API key (`sk-or-...`) |
| `DARAJA_CONSUMER_KEY` / `DARAJA_CONSUMER_SECRET` | From Safaricom Developer Portal |
| `DARAJA_SHORTCODE` | Your M-Pesa PayBill or Till number |
| `DARAJA_PASSKEY` | From Safaricom Developer Portal |
| `DARAJA_CALLBACK_URL` | Must be publicly accessible: `https://yourdomain.com/api/billing/callback` |
| `DARAJA_ENV` | `sandbox` for testing, `production` for live |
| `KESUSD_RATE` | Current KES/USD exchange rate (e.g. `130.0`) |
| `SECRET_KEY` | 32 random bytes hex: `openssl rand -hex 32` |
| `NEXTAUTH_URL` | Your domain: `https://yourdomain.com` |
| `NEXTAUTH_SECRET` | 32 random bytes base64: `openssl rand -base64 32` |
| `GITHUB_CLIENT_ID` / `GITHUB_CLIENT_SECRET` | From GitHub OAuth App settings |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | From Google Cloud Console |
| `ALLOWED_ORIGINS` | Your domain: `https://yourdomain.com` |
| `DOMAIN` | Your bare domain: `yourdomain.com` |

### 2. Configure Nginx

Edit `nginx/nginx.conf` and replace every occurrence of `yourdomain.com` with your actual domain:

```bash
sed -i 's/yourdomain.com/yourdomain.com/g' nginx/nginx.conf
# (replace the second value with your actual domain)
```

### 3. Provision SSL certificate

Run Certbot once before starting the stack (Nginx needs the cert to exist):

```bash
sudo apt install certbot
sudo certbot certonly --standalone -d yourdomain.com
```

Certificates are written to `/etc/letsencrypt/live/yourdomain.com/` and mounted into Nginx via `docker-compose.yml`.

### 4. Build and start

```bash
docker compose up -d --build
```

Check all containers are healthy:

```bash
docker compose ps
```

Expected output — all services should show `running` or `healthy`:

```
NAME        STATUS
nginx       running
web         running
api         running
worker      running
db          healthy
redis       healthy
```

### 5. Verify the stack

```bash
# Health check
curl https://yourdomain.com/health

# Expected: {"status":"ok"}
```

---

## Daraja Webhook Setup

In the Safaricom Developer Portal, set your callback URL to:

```
https://yourdomain.com/api/billing/callback
```

The callback uses **zero-trust verification**: every callback triggers an active Server-to-Server QueryStkStatus call before any credit is written. Replayed or forged callbacks are silently dropped.

---

## OAuth App Setup

**GitHub:**
1. GitHub → Settings → Developer settings → OAuth Apps → New OAuth App
2. Homepage URL: `https://yourdomain.com`
3. Callback URL: `https://yourdomain.com/api/auth/callback/github`

**Google:**
1. Google Cloud Console → APIs & Services → Credentials → Create OAuth 2.0 Client ID
2. Authorized redirect URI: `https://yourdomain.com/api/auth/callback/google`

---

## Developer Usage

Users sign in via GitHub or Google. On first login, an API key is generated and shown **once** — they must copy it immediately.

### Python

```python
import requests

response = requests.post(
    "https://yourdomain.com/v1/chat/completions",
    headers={"Authorization": "Bearer mpai-YOUR_API_KEY"},
    json={
        "model": "openai/gpt-4o-mini",
        "messages": [{"role": "user", "content": "Hello!"}],
        "stream": True,
    },
    stream=True,
)
for line in response.iter_lines():
    if line:
        print(line.decode())
```

### cURL

```bash
curl -X POST "https://yourdomain.com/v1/chat/completions" \
  -H "Authorization: Bearer mpai-YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"model": "openai/gpt-4o-mini", "messages": [{"role": "user", "content": "Hello!"}], "stream": true}'
```

Any OpenAI-compatible SDK works — just change the `base_url` to `https://yourdomain.com/v1`.

---

## Billing Model

| Step | What happens |
|---|---|
| API call arrives | Key authenticated, balance checked, **Hold** created (5 min TTL) |
| Stream in progress | OpenRouter streamed directly to client — no billing computation |
| Stream ends | Token usage metadata pushed to Redis queue |
| Worker picks up | Computes `cost = tokens × model_rate_usd × KES_rate × 1.4` and writes DEBIT |
| Reaper (every 60s) | Releases any Hold older than 5 min (protects against crashes) |

Balance = `SUM(CREDITs) - SUM(DEBITs) - SUM(ACTIVE holds)` — no mutable balance column.

---

## Maintenance

### Update FX rate

```bash
# Edit .env, then restart only the API and worker (no downtime for DB/Redis)
docker compose up -d --no-deps api worker
```

### View logs

```bash
docker compose logs -f api       # FastAPI gateway
docker compose logs -f worker    # Arq billing + reaper
docker compose logs -f nginx     # Access logs
```

### Database access

```bash
docker compose exec db psql -U $POSTGRES_USER -d $POSTGRES_DB
```

### Renew SSL certificate

Certbot auto-renews certificates. After renewal, reload Nginx:

```bash
sudo certbot renew
docker compose exec nginx nginx -s reload
```

### Backup the database

```bash
docker compose exec db pg_dump -U $POSTGRES_USER $POSTGRES_DB > backup_$(date +%Y%m%d).sql
```

---

## Supported Models

Model costs are defined in `worker/worker.py` under `MODEL_COST_PER_1M`. Add any OpenRouter model slug with its per-1M-token USD price. Unknown models fall back to `default: $1.00/1M tokens`.

```python
MODEL_COST_PER_1M = {
    "openai/gpt-4o": 5.0,
    "openai/gpt-4o-mini": 0.15,
    "anthropic/claude-3-5-haiku": 0.80,
    "anthropic/claude-3-5-sonnet": 3.0,
    "default": 1.0,
}
```

---

## Security Notes

- API keys are stored as **SHA-256 hashes only** — plaintext is never persisted
- Daraja callbacks are treated as **untrusted** — S2S verification required before any credit write
- `UNIQUE(provider, checkout_request_id)` prevents double-credit on duplicate callbacks
- `SELECT FOR UPDATE` row locks prevent concurrent balance over-spend
- CORS is locked to `ALLOWED_ORIGINS` — wildcard `*` is not used in production
- No database or Redis ports are exposed to the public internet

---

## License

MIT
