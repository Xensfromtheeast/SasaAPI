import base64
import json
import os
import secrets
from datetime import datetime, timezone

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from auth import get_api_key, hash_key
from database import get_db
from models import (
    APIKey,
    Transaction,
    TransactionIntent,
    TransactionIntentStatus,
    TransactionProvider,
    TransactionType,
    User,
    get_available_balance,
    get_reserved_balance,
)

router = APIRouter()

# ── Daraja config ──────────────────────────────────────────────────────────────

DARAJA_ENV = os.environ.get("DARAJA_ENV", "sandbox")
DARAJA_BASE = (
    "https://sandbox.safaricom.co.ke"
    if DARAJA_ENV == "sandbox"
    else "https://api.safaricom.co.ke"
)
DARAJA_SHORTCODE = os.environ["DARAJA_SHORTCODE"]
DARAJA_PASSKEY = os.environ["DARAJA_PASSKEY"]
DARAJA_CONSUMER_KEY = os.environ["DARAJA_CONSUMER_KEY"]
DARAJA_CONSUMER_SECRET = os.environ["DARAJA_CONSUMER_SECRET"]
DARAJA_CALLBACK_URL = os.environ["DARAJA_CALLBACK_URL"]


_daraja_client = httpx.AsyncClient()


async def _daraja_access_token() -> str:
    creds = base64.b64encode(f"{DARAJA_CONSUMER_KEY}:{DARAJA_CONSUMER_SECRET}".encode()).decode()
    resp = await _daraja_client.get(
        f"{DARAJA_BASE}/oauth/v1/generate?grant_type=client_credentials",
        headers={"Authorization": f"Basic {creds}"},
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


def _stk_password() -> tuple[str, str]:
    ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    password = base64.b64encode(f"{DARAJA_SHORTCODE}{DARAJA_PASSKEY}{ts}".encode()).decode()
    return password, ts


async def _daraja_credentials() -> tuple[str, str, str]:
    """Returns (token, password, timestamp) — used in both STK Push and S2S query."""
    token = await _daraja_access_token()
    password, ts = _stk_password()
    return token, password, ts


# ── Initiate STK Push ──────────────────────────────────────────────────────────

@router.post("/api/billing/initiate")
async def initiate_stk_push(
    payload: dict,
    api_key: APIKey = Depends(get_api_key),
    db: AsyncSession = Depends(get_db),
):
    phone: str = payload.get("phone", "")
    amount: int = int(payload.get("amount", 0))

    if amount < 10:
        raise HTTPException(status_code=400, detail="Minimum top-up is KES 10")

    # ── Idempotency: check for existing PENDING intent from this user ──────────
    existing = await db.execute(
        select(TransactionIntent).where(
            TransactionIntent.user_id == api_key.user_id,
            TransactionIntent.status == TransactionIntentStatus.PENDING,
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="A pending top-up already exists")

    token, password, ts = await _daraja_credentials()

    resp = await _daraja_client.post(
        f"{DARAJA_BASE}/mpesa/stkpush/v1/processrequest",
        json={
            "BusinessShortCode": DARAJA_SHORTCODE,
            "Password": password,
            "Timestamp": ts,
            "TransactionType": "CustomerPayBillOnline",
            "Amount": amount,
            "PartyA": phone,
            "PartyB": DARAJA_SHORTCODE,
            "PhoneNumber": phone,
            "CallBackURL": DARAJA_CALLBACK_URL,
            "AccountReference": "MpesaAI Credits",
            "TransactionDesc": f"Top up {amount} KES",
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    resp.raise_for_status()
    data = resp.json()

    intent = TransactionIntent(
        user_id=api_key.user_id,
        checkout_request_id=data["CheckoutRequestID"],
        merchant_request_id=data.get("MerchantRequestID"),
        amount_kes=amount,
        phone=phone,
    )
    db.add(intent)
    await db.commit()

    return {"checkout_request_id": data["CheckoutRequestID"], "status": "PENDING"}


# ── Poll STK Push status ───────────────────────────────────────────────────────

@router.get("/api/billing/status/{checkout_request_id}")
async def get_stk_status(
    checkout_request_id: str,
    api_key: APIKey = Depends(get_api_key),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(TransactionIntent).where(
            TransactionIntent.checkout_request_id == checkout_request_id,
            TransactionIntent.user_id == api_key.user_id,
        )
    )
    intent = result.scalar_one_or_none()
    if not intent:
        raise HTTPException(status_code=404, detail="Intent not found")

    return {"status": intent.status.value}


# ── Zero-Trust Daraja Callback ─────────────────────────────────────────────────

_DARAJA_OK = {"ResultCode": 0, "ResultDesc": "Accepted"}


@router.post("/api/billing/callback")
async def daraja_callback(request: Request, db: AsyncSession = Depends(get_db)):
    body = await request.json()
    callback = body.get("Body", {}).get("stkCallback", {})
    checkout_request_id = callback.get("CheckoutRequestID")

    if not checkout_request_id:
        return _DARAJA_OK

    result = await db.execute(
        select(TransactionIntent).where(
            TransactionIntent.checkout_request_id == checkout_request_id,
            TransactionIntent.status == TransactionIntentStatus.PENDING,
        )
    )
    intent = result.scalar_one_or_none()

    if not intent:
        return _DARAJA_OK

    # S2S verify — required before any CREDIT write (zero-trust policy)
    try:
        token, password, ts = await _daraja_credentials()
        s2s_resp = await _daraja_client.post(
            f"{DARAJA_BASE}/mpesa/stkpushquery/v1/query",
            json={
                "BusinessShortCode": DARAJA_SHORTCODE,
                "Password": password,
                "Timestamp": ts,
                "CheckoutRequestID": checkout_request_id,
            },
            headers={"Authorization": f"Bearer {token}"},
        )
        s2s_data = s2s_resp.json()
    except Exception:
        return _DARAJA_OK

    result_code = int(s2s_data.get("ResultCode", -1))

    if result_code != 0:
        # Payment not confirmed — mark intent FAILED
        intent.status = TransactionIntentStatus.FAILED
        await db.commit()
        return {"ResultCode": 0, "ResultDesc": "Accepted"}

    # ── 3. Write CREDIT to immutable ledger (idempotent via UniqueConstraint) ──
    try:
        credit = Transaction(
            user_id=intent.user_id,
            type=TransactionType.CREDIT,
            amount_kes=intent.amount_kes,
            description=f"M-Pesa top-up via {checkout_request_id}",
            provider=TransactionProvider.MPESA,
            checkout_request_id=checkout_request_id,
        )
        db.add(credit)
        intent.status = TransactionIntentStatus.CONFIRMED
        await db.commit()
    except IntegrityError:
        # Duplicate callback — UniqueConstraint caught it, already credited
        await db.rollback()

    return {"ResultCode": 0, "ResultDesc": "Accepted"}


# ── Dashboard balance endpoint ─────────────────────────────────────────────────

@router.get("/api/dashboard/balance")
async def get_balance(
    api_key: APIKey = Depends(get_api_key),
    db: AsyncSession = Depends(get_db),
):
    available = await get_available_balance(db, api_key.user_id)
    reserved = await get_reserved_balance(db, api_key.user_id)
    return {"available_kes": round(available, 2), "reserved_kes": round(reserved, 2)}


# ── User sync (called by NextAuth on first login) ──────────────────────────────

@router.post("/api/users/sync")
async def sync_user(payload: dict, db: AsyncSession = Depends(get_db)):
    email = payload.get("email")
    name = payload.get("name")
    provider_id = payload.get("provider_id")

    if not email:
        raise HTTPException(status_code=400, detail="email required")

    existing = await db.execute(select(User).where(User.email == email))
    user = existing.scalar_one_or_none()

    first_login = user is None
    raw_key = None

    if first_login:
        user = User(email=email, name=name, provider_id=provider_id)
        db.add(user)
        await db.flush()

        raw_key = f"mpai-{secrets.token_urlsafe(32)}"
        api_key = APIKey(user_id=user.id, key_hash=hash_key(raw_key), name="default")
        db.add(api_key)

    await db.commit()

    response = {"user_id": str(user.id), "first_login": first_login}
    if raw_key:
        response["api_key"] = raw_key  # Returned once only — never stored plaintext

    return response
