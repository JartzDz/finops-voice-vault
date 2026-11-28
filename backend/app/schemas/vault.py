from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, PlainSerializer, StrictBool, computed_field


USDC_DECIMALS = 6
MAX_USDC_AMOUNT = Decimal("18446744073709.551615")  # u64 in base units
JsonDecimal = Annotated[
    Decimal, PlainSerializer(lambda value: format(value, "f"), when_used="json", return_type=str)
]


def decimal_string(value: object) -> object:
    if not isinstance(value, (str, Decimal)):
        raise ValueError("amount must be a decimal string")
    return value


class VaultWalletBalance(BaseModel):
    wallet_address: str
    sol_balance: JsonDecimal
    balance: JsonDecimal
    frozen: bool


class VaultBalance(VaultWalletBalance):
    token_mint: str
    token_symbol: str
    network: str
    savings: VaultWalletBalance


class TransferRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    department_id: UUID
    recommendation_id: UUID | None = None
    amount: Annotated[
        Decimal, BeforeValidator(decimal_string, json_schema_input_type=str)
    ] = Field(gt=0, le=MAX_USDC_AMOUNT, decimal_places=USDC_DECIMALS)
    idempotency_key: UUID
    confirmed: StrictBool


class FreezeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    department_id: UUID
    recommendation_id: UUID | None = None
    freeze: StrictBool
    reason: str = Field(min_length=1, max_length=1000, pattern=r"\S")
    idempotency_key: UUID
    confirmed: StrictBool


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
    amount: JsonDecimal | None = None
    status: TransactionStatus
    tx_signature: str | None = None
    explorer_url: str | None = None
    created_at: datetime
    confirmed_at: datetime | None = None
    error_message: str | None = None

    @computed_field
    @property
    def solana_tx(self) -> str | None:
        return self.tx_signature

    @computed_field
    @property
    def frozen(self) -> bool | None:
        if self.status == TransactionStatus.CONFIRMED:
            if self.action == TransactionAction.FREEZE:
                return True
            if self.action == TransactionAction.UNFREEZE:
                return False
        return None
