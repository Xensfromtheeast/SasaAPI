import asyncio
import json
import logging
import os
import uuid
from datetime import datetime, timezone

import redis.asyncio as aioredis
from arq import cron, run_worker
from arq.connections import RedisSettings
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

import sys
sys.path.insert(0, "/app/api")

from models import Hold, HoldStatus, Transaction, TransactionProvider, TransactionType

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("worker")

DATABASE_URL = os.environ["DATABASE_URL"]
REDIS_URL = os.environ["REDIS_URL"]
KESUSD_RATE = float(os.environ.get("KESUSD_RATE", "130.0"))

MODEL_COST_PER_1M: dict[str, float] = {
    "openai/gpt-4o": 5.0,
    "openai/gpt-4o-mini": 0.15,
    "anthropic/claude-3-5-haiku": 0.80,
    "anthropic/claude-3-5-sonnet": 3.0,
    "default": 1.0,
}

engine = create_async_engine(DATABASE_URL, echo=False)
AsyncSession = async_sessionmaker(engine, expire_on_commit=False)

# Module-level Redis pool shared across all cron invocations
_redis: aioredis.Redis | None = None


def _get_redis() -> aioredis.Redis:
    global _redis
    if _redis is None:
        _redis = aioredis.from_url(REDIS_URL)
    return _redis


# ── Billing Finalization ───────────────────────────────────────────────────────

async def finalize_billing(ctx: dict, *, hold_id: str, user_id: str, key_id: str, model: str, total_tokens: int):
    rate_per_1m = MODEL_COST_PER_1M.get(model, MODEL_COST_PER_1M["default"])
    cost_kes = (total_tokens / 1_000_000) * rate_per_1m * KESUSD_RATE * 1.4

    async with AsyncSession() as db:
        async with db.begin():
            hold_result = await db.execute(
                select(Hold).where(Hold.id == uuid.UUID(hold_id)).with_for_update()
            )
            hold = hold_result.scalar_one_or_none()

            if hold is None or hold.status != HoldStatus.ACTIVE:
                logger.info(f"Hold {hold_id} already released or not found — skipping")
                return

            db.add(Transaction(
                user_id=uuid.UUID(user_id),
                type=TransactionType.DEBIT,
                amount_kes=cost_kes,
                description=f"API usage: {model} ({total_tokens} tokens)",
                provider=TransactionProvider.SYSTEM,
                checkout_request_id=None,
            ))
            hold.status = HoldStatus.RELEASED

    logger.info(f"Billed {cost_kes:.4f} KES for {total_tokens} tokens ({model})")


# ── Reaper Cron ───────────────────────────────────────────────────────────────

async def reaper_task(ctx: dict):
    now = datetime.now(timezone.utc)

    async with AsyncSession() as db:
        async with db.begin():
            expired_result = await db.execute(
                select(Hold)
                .where(Hold.status == HoldStatus.ACTIVE, Hold.expires_at < now)
                .with_for_update()
            )
            expired_holds = expired_result.scalars().all()
            for hold in expired_holds:
                hold.status = HoldStatus.RELEASED

    count = len(expired_holds)
    if count:
        logger.info(f"Reaper: released {count} orphaned hold(s)")
    else:
        logger.debug("Reaper: no orphaned holds found")


# ── Queue Consumer ────────────────────────────────────────────────────────────

async def consume_billing_queue(ctx: dict):
    """Drains billing_queue and dispatches finalize_billing jobs to Arq."""
    client = _get_redis()
    while True:
        item = await client.lpop("billing_queue")
        if item is None:
            break
        event = json.loads(item)
        await ctx["redis"].enqueue_job("finalize_billing", **event)


# ── Worker Settings ───────────────────────────────────────────────────────────

class WorkerSettings:
    functions = [finalize_billing, consume_billing_queue]
    cron_jobs = [
        cron(reaper_task, run_every=60),
        cron(consume_billing_queue, run_every=5),
    ]

    @staticmethod
    def redis_settings() -> RedisSettings:
        return RedisSettings.from_dsn(REDIS_URL)


if __name__ == "__main__":
    asyncio.run(run_worker(WorkerSettings))
