from fastapi import APIRouter, HTTPException

from app.schemas.vault import FreezeRequest, TransferRequest, VaultBalance, VaultTransaction

router = APIRouter(prefix="/vault", tags=["Vault"])
NOT_IMPLEMENTED = {501: {"description": "Vault integration not implemented"}}


def unavailable():
    raise HTTPException(status_code=501, detail="Vault integration not implemented")


@router.get("/balance", response_model=VaultBalance, responses=NOT_IMPLEMENTED)
def balance():
    return unavailable()


@router.post("/transfer", response_model=VaultTransaction, responses=NOT_IMPLEMENTED)
def transfer(request: TransferRequest):
    return unavailable()


@router.post("/freeze", response_model=VaultTransaction, responses=NOT_IMPLEMENTED)
def freeze(request: FreezeRequest):
    return unavailable()


@router.get("/transactions", response_model=list[VaultTransaction], responses=NOT_IMPLEMENTED)
def transactions():
    return unavailable()
