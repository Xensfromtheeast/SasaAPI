import json
import os
from datetime import datetime, timedelta, timezone

import httpx
import redis.asyncio as aioredis
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from auth import get_api_key
from database import get_db
from models import APIKey, Hold, HoldStatus, get_available_balance

router = APIRouter()

OPENROUTER_BASE_URL = os.environ.get("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
OPENROUTER_API_KEY = os.environ["OPENROUTER_API_KEY"]
HOLD_ESTIMATE_KES = float(os.environ.get("HOLD_ESTIMATE_KES", "50.0"))
HOLD_TTL_MINUTES = 5

_redis: aioredis.Redis | None = None


def _get_redis() -> aioredis.Redis:
    global _redis
    if _redis is None:
        _redis = aioredis.from_url(os.environ["REDIS_URL"])
    return _redis


@router.post("/v1/chat/completions")
async def chat_completions(
    request_body: dict,
    api_key: APIKey = Depends(get_api_key),
    db: AsyncSession = Depends(get_db),
):
    # ── 1. Check available balance with row lock ───────────────────────────────
    async with db.begin():
        # Lock user's active holds to prevent concurrent over-spend
        await db.execute(
            select(Hold)
            .where(Hold.user_id == api_key.user_id, Hold.status == HoldStatus.ACTIVE)
            .with_for_update()
        )

        available = await get_available_balance(db, api_key.user_id)
        if available < HOLD_ESTIMATE_KES:
            raise HTTPException(status_code=402, detail="Insufficient balance")

        # ── 2. Create pre-auth hold ────────────────────────────────────────────
        hold = Hold(
            user_id=api_key.user_id,
            api_key_id=api_key.id,
            amount_kes=HOLD_ESTIMATE_KES,
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=HOLD_TTL_MINUTES),
        )
        db.add(hold)
        await db.flush()
        hold_id = str(hold.id)

    # ── 3. Stream from OpenRouter ──────────────────────────────────────────────
    return StreamingResponse(
        _stream_openrouter(request_body, api_key, hold_id),
        media_type="text/event-stream",
    )


async def _stream_openrouter(body: dict, api_key: APIKey, hold_id: str):
    redis_client = _get_redis()

    total_tokens = 0
    model = body.get("model", "unknown")

    try:
        async with httpx.AsyncClient(timeout=None) as client:
            async with client.stream(
                "POST",
                f"{OPENROUTER_BASE_URL}/chat/completions",
                json={**body, "stream": True},
                headers={
                    "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                    "HTTP-Referer": "https://mpesaai.ke",
                    "X-Title": "MpesaAI",
                },
            ) as resp:
                if resp.status_code != 200:
                    error_body = await resp.aread()
                    yield error_body
                    return

                async for line in resp.aiter_lines():
                    if not line:
                        continue
                    yield f"{line}\n\n"

                    # Extract token usage from stream chunks (non-blocking)
                    if line.startswith("data: ") and line != "data: [DONE]":
                        try:
                            chunk = json.loads(line[6:])
                            usage = chunk.get("usage") or {}
                            if usage.get("total_tokens"):
                                total_tokens = usage["total_tokens"]
                        except (json.JSONDecodeError, KeyError):
                            pass

    finally:
        # ── 4. Push billing event to Redis queue (never blocks stream) ─────────
        event = json.dumps({
            "hold_id": hold_id,
            "user_id": str(api_key.user_id),
            "key_id": str(api_key.id),
            "model": model,
            "total_tokens": total_tokens,
        })
        await redis_client.rpush("billing_queue", event)
