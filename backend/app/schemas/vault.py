from datetime import datetime
from decimal import Decimal
from enum import Enum
from uuid import UUID

from pydantic import BaseModel, Field


class VaultBalance(BaseModel):
    wallet_address: str
    token_mint: str
    token_symbol: str
    network: str
    balance: Decimal
    frozen: bool


class TransferRequest(BaseModel):
    department_id: UUID
    recommendation_id: UUID | None = None
    amount: Decimal = Field(gt=0)
    idempotency_key: str = Field(min_length=1, max_length=200)
    confirmed: bool


class FreezeRequest(BaseModel):
    department_id: UUID
    freeze: bool
    reason: str = Field(min_length=1, max_length=1000)
    idempotency_key: str = Field(min_length=1, max_length=200)
    confirmed: bool


class TransactionAction(str, Enum):
    TRANSFER = "transfer"
    FREEZE = "freeze"
    UNFREEZE = "unfreeze"
    DEPOSIT = "deposit"


class TransactionStatus(str, Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    FAILED = "failed"


class VaultTransaction(BaseModel):
    id: UUID
    department_id: UUID
    recommendation_id: UUID | None = None
    action: TransactionAction
    amount: Decimal | None = None
    status: TransactionStatus
    tx_signature: str | None = None
    explorer_url: str | None = None
    created_at: datetime
    confirmed_at: datetime | None = None
    error_message: str | None = None
