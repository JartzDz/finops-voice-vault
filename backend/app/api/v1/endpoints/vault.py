from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response

from app.api.dependencies import require_admin_key
from app.schemas.vault import FreezeRequest, TransactionStatus, TransferRequest, VaultBalance, VaultTransaction
from app.services.vault_service import VaultService


router = APIRouter(prefix="/vault", tags=["Vault"], dependencies=[Depends(require_admin_key)])
MUTATION_RESPONSES = {
    202: {"model": VaultTransaction, "description": "Waiting for Solana finality"},
    409: {"description": "Idempotency conflict or incompatible vault state"},
}


@router.get("/balance", response_model=VaultBalance)
def balance() -> VaultBalance:
    return VaultService().balance()


@router.post("/transfer", response_model=VaultTransaction, responses=MUTATION_RESPONSES)
def transfer(request: TransferRequest, response: Response) -> VaultTransaction:
    return execute(request, response)


@router.post("/freeze", response_model=VaultTransaction, responses=MUTATION_RESPONSES)
def freeze(request: FreezeRequest, response: Response) -> VaultTransaction:
    return execute(request, response)


@router.get("/transactions", response_model=list[VaultTransaction])
def transactions(
    department_id: UUID | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> list[VaultTransaction]:
    return VaultService().transactions(department_id, limit, offset)


def execute(request: TransferRequest | FreezeRequest, response: Response) -> VaultTransaction:
    result = VaultService().execute(request)
    if result.status == TransactionStatus.PENDING:
        response.status_code = 202
    return result
