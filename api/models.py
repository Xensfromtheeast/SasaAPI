import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Numeric,
    String,
    UniqueConstraint,
    select,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class TransactionType(str, enum.Enum):
    CREDIT = "CREDIT"
    DEBIT = "DEBIT"


class HoldStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    RELEASED = "RELEASED"


class TransactionProvider(str, enum.Enum):
    MPESA = "mpesa"
    SYSTEM = "system"


# ── Users ──────────────────────────────────────────────────────────────────────

class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    name: Mapped[str | None] = mapped_column(String(255))
    provider_id: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    api_keys: Mapped[list["APIKey"]] = relationship(back_populates="user")
    transactions: Mapped[list["Transaction"]] = relationship(back_populates="user")
    holds: Mapped[list["Hold"]] = relationship(back_populates="user")


# ── API Keys ───────────────────────────────────────────────────────────────────

class APIKey(Base):
    __tablename__ = "api_keys"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    key_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)  # SHA-256 hex
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(100), default="default")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    user: Mapped["User"] = relationship(back_populates="api_keys")


# ── Transactions (immutable ledger) ────────────────────────────────────────────

class Transaction(Base):
    __tablename__ = "transactions"
    __table_args__ = (
        # Idempotency: prevent double-credit from duplicate Daraja callbacks
        UniqueConstraint("provider", "checkout_request_id", name="uq_provider_checkout"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    type: Mapped[TransactionType] = mapped_column(Enum(TransactionType), nullable=False)
    amount_kes: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500))
    provider: Mapped[TransactionProvider] = mapped_column(Enum(TransactionProvider), nullable=False)
    checkout_request_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    user: Mapped["User"] = relationship(back_populates="transactions")


# ── Holds (temporary pre-auth reserves) ────────────────────────────────────────

class Hold(Base):
    __tablename__ = "holds"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    api_key_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("api_keys.id"), nullable=False)
    amount_kes: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    status: Mapped[HoldStatus] = mapped_column(Enum(HoldStatus), default=HoldStatus.ACTIVE, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    user: Mapped["User"] = relationship(back_populates="holds")


# ── Transaction intents (pending M-Pesa STK Push) ──────────────────────────────

class TransactionIntentStatus(str, enum.Enum):
    PENDING = "PENDING"
    CONFIRMED = "CONFIRMED"
    FAILED = "FAILED"


class TransactionIntent(Base):
    __tablename__ = "transaction_intents"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    checkout_request_id: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    merchant_request_id: Mapped[str | None] = mapped_column(String(255))
    amount_kes: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    phone: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[TransactionIntentStatus] = mapped_column(
        Enum(TransactionIntentStatus), default=TransactionIntentStatus.PENDING
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)


# ── Ledger helpers ─────────────────────────────────────────────────────────────

async def _sum_transactions(db: AsyncSession, user_id: uuid.UUID, tx_type: TransactionType) -> float:
    q = await db.execute(
        select(func.coalesce(func.sum(Transaction.amount_kes), 0)).where(
            Transaction.user_id == user_id,
            Transaction.type == tx_type,
        )
    )
    return float(q.scalar())


async def _sum_active_holds(db: AsyncSession, user_id: uuid.UUID) -> float:
    q = await db.execute(
        select(func.coalesce(func.sum(Hold.amount_kes), 0)).where(
            Hold.user_id == user_id,
            Hold.status == HoldStatus.ACTIVE,
        )
    )
    return float(q.scalar())


async def get_available_balance(db: AsyncSession, user_id: uuid.UUID) -> float:
    """balance = SUM(CREDITs) - SUM(DEBITs) - SUM(ACTIVE holds). Caller must hold row lock."""
    import asyncio
    credits, debits, holds = await asyncio.gather(
        _sum_transactions(db, user_id, TransactionType.CREDIT),
        _sum_transactions(db, user_id, TransactionType.DEBIT),
        _sum_active_holds(db, user_id),
    )
    return credits - debits - holds


async def get_reserved_balance(db: AsyncSession, user_id: uuid.UUID) -> float:
    return await _sum_active_holds(db, user_id)
