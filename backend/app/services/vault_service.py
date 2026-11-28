from base64 import b64decode, b64encode
from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

from postgrest.exceptions import APIError
from solana.rpc.api import Client
from solana.rpc.commitment import Confirmed, Finalized
from solders.keypair import Keypair
from solders.pubkey import Pubkey
from solders.signature import Signature
from solders.transaction import Transaction
from solders.transaction_status import TransactionConfirmationStatus, TransactionStatus as SolanaStatus
from spl.memo.constants import MEMO_PROGRAM_ID
from spl.memo.instructions import MemoParams, create_memo
from spl.token.constants import TOKEN_PROGRAM_ID
from spl.token.instructions import (
    FreezeAccountParams, ThawAccountParams, TransferCheckedParams,
    freeze_account, thaw_account, transfer_checked,
)

from app.repositories.vault_repository import VaultRecord, VaultRepository
from app.schemas.vault import (
    USDC_DECIMALS, FreezeRequest, TransactionAction, TransactionStatus, TransferRequest,
    VaultBalance, VaultTransaction, VaultWalletBalance,
)
from app.services.solana.client import (
    SEND_OPTIONS, TOKEN_SYMBOL, VaultError, WalletSnapshot, configured_mint, configured_wallets,
    connect_devnet, solana_errors, wallet_snapshots,
)


class VaultService:
    def __init__(self, repository: VaultRepository | None = None):
        self.repository = repository if repository is not None else VaultRepository()

    def balance(self) -> VaultBalance:
        payer, savings = configured_wallets()
        mint = configured_mint()
        main, saved = wallet_snapshots(connect_devnet(), mint, payer.pubkey(), savings, Finalized)
        return VaultBalance(
            **self._balance(main).model_dump(),
            savings=self._balance(saved), token_mint=str(mint), token_symbol=TOKEN_SYMBOL, network="devnet",
        )

    @staticmethod
    def _balance(wallet: WalletSnapshot) -> VaultWalletBalance:
        return VaultWalletBalance(
            wallet_address=str(wallet.owner), sol_balance=Decimal(wallet.lamports).scaleb(-9),
            balance=Decimal(wallet.token_units).scaleb(-USDC_DECIMALS), frozen=wallet.frozen,
        )

    def transactions(self, department_id: UUID | None, limit: int, offset: int) -> list[VaultTransaction]:
        records = self.repository.list(department_id, limit, offset)
        pending = [record for record in records if self._pending_signed(record)]
        if pending:
            try:
                with solana_errors():
                    rpc = connect_devnet()
                    signatures = [Signature.from_string(record.tx_signature) for record in pending]
                    statuses = rpc.get_signature_statuses(signatures, search_transaction_history=True).value
            except VaultError:
                # History remains readable while the Solana RPC is unavailable.
                return [self._public(record) for record in records]
            settled = {
                record.id: self._settle(record, status)
                for record, status in zip(pending, statuses, strict=True)
            }
            records = [settled.get(record.id, record) for record in records]
        return [self._public(record) for record in records]

    def execute(self, request: TransferRequest | FreezeRequest) -> VaultTransaction:
        key = request.idempotency_key
        payload = request.model_dump(mode="json", exclude={"idempotency_key"})
        if isinstance(request, TransferRequest):
            action = TransactionAction.TRANSFER
            payload["amount"] = format(request.amount, ".6f")
        else:
            action = TransactionAction.FREEZE if request.freeze else TransactionAction.UNFREEZE

        record = self.repository.find(key)
        rpc = None
        if record is None:
            self._validate(request)
            payer, savings = configured_wallets()
            mint = configured_mint()
            rpc = connect_devnet()
            try:
                values = self._prepare(rpc, payer, savings, mint, request, action, payload)
            except VaultError:
                # A concurrent call can reserve and execute during these checks.
                record = self.repository.find(key)
                if record is None:
                    raise
            else:
                try:
                    record = self.repository.reserve(key, values)
                except APIError as exc:
                    if exc.code == "23503":
                        raise VaultError(422, "Department or recommendation no longer exists") from exc
                    raise

        if record.request_payload != payload or record.action != action:
            raise VaultError(409, "idempotency_key is already reserved for a different request")
        if self._pending_signed(record):
            record = self._relay(record, rpc)
        return self._public(record)

    def _validate(self, request: TransferRequest | FreezeRequest) -> None:
        if not request.confirmed:
            raise VaultError(422, "Explicit confirmation is required")
        if not self.repository.department_exists(request.department_id):
            raise VaultError(422, "Unknown department_id")
        if request.recommendation_id is not None and not self.repository.recommendation_belongs_to(
            request.recommendation_id, request.department_id,
        ):
            raise VaultError(422, "recommendation_id must belong to department_id")

    def _prepare(
        self, rpc: Client, payer: Keypair, savings: Pubkey, mint: Pubkey,
        request: TransferRequest | FreezeRequest, action: TransactionAction, payload: dict,
    ) -> dict:
        owner = payer.pubkey()
        main, saved = wallet_snapshots(rpc, mint, owner, savings, Confirmed)
        if isinstance(request, TransferRequest):
            units = int(request.amount.scaleb(USDC_DECIMALS))
            if main.frozen or saved.frozen:
                raise VaultError(409, "USDC-Test spending is frozen")
            if units > main.token_units:
                raise VaultError(409, "Insufficient USDC-Test balance")
            instructions = [transfer_checked(TransferCheckedParams(
                program_id=TOKEN_PROGRAM_ID, source=main.token_account, mint=mint, dest=saved.token_account,
                owner=owner, amount=units, decimals=USDC_DECIMALS,
            ))]
        else:
            instruction, params = (freeze_account, FreezeAccountParams) if request.freeze else (thaw_account, ThawAccountParams)
            instructions = [
                instruction(params(program_id=TOKEN_PROGRAM_ID, account=wallet.token_account, mint=mint, authority=owner))
                for wallet in (main, saved) if wallet.frozen != request.freeze
            ]
            if not instructions:
                raise VaultError(409, "Both USDC-Test accounts already have the requested freeze state")

        # Different operations must sign different messages, even in the same block.
        instructions.append(create_memo(MemoParams(MEMO_PROGRAM_ID, owner, str(request.idempotency_key).encode("ascii"))))
        with solana_errors():
            block = rpc.get_latest_blockhash(commitment=Confirmed).value
            signed = Transaction.new_signed_with_payer(instructions, owner, [payer], block.blockhash)
            fee = rpc.get_fee_for_message(signed.message, commitment=Confirmed).value
        if fee is None:
            raise VaultError(502, "Solana Devnet could not calculate the transaction fee")
        if main.lamports < fee:
            raise VaultError(409, "Insufficient Devnet SOL for the transaction fee")

        signature = str(signed.signatures[0])
        return {
            "department_id": str(request.department_id),
            "recommendation_id": payload.get("recommendation_id"),
            "action": action.value,
            "amount": payload.get("amount", "0"),
            "source_wallet": str(owner),
            "destination_wallet": str(savings),
            "request_payload": payload,
            "signed_transaction": b64encode(bytes(signed)).decode("ascii"),
            "last_valid_block_height": block.last_valid_block_height,
            "tx_signature": signature,
            "explorer_url": f"https://explorer.solana.com/tx/{signature}?cluster=devnet",
            "status": TransactionStatus.PENDING.value,
        }

    def _relay(self, record: VaultRecord, rpc: Client | None) -> VaultRecord:
        signature = Signature.from_string(record.tx_signature)
        expired = False
        try:
            with solana_errors():
                rpc = rpc if rpc is not None else connect_devnet()
                status = rpc.get_signature_statuses([signature], search_transaction_history=True).value[0]
                if status is None:
                    expired = rpc.get_block_height(commitment=Finalized).value > record.last_valid_block_height
                    if not expired:
                        # Always broadcast the durable bytes, even when this worker lost the insert race.
                        rpc.send_raw_transaction(b64decode(record.signed_transaction), opts=SEND_OPTIONS)
                    status = rpc.get_signature_statuses([signature], search_transaction_history=True).value[0]
        except VaultError as exc:
            if exc.status_code != 502:
                raise
            # A timeout or a preflight rejection can race with a prior successful send.
            return record
        if expired and status is None:
            return self.repository.settle(record, {
                "status": TransactionStatus.FAILED.value,
                "error_message": "Blockhash expired without a recorded transaction on Devnet",
            })
        return self._settle(record, status)

    def _settle(self, record: VaultRecord, status: SolanaStatus | None) -> VaultRecord:
        if status is None or status.confirmation_status != TransactionConfirmationStatus.Finalized:
            return record
        if status.err is not None:
            return self.repository.settle(record, {
                "status": TransactionStatus.FAILED.value,
                "error_message": "Transaction failed on Solana Devnet",
            })
        return self.repository.settle(record, {
            "status": TransactionStatus.CONFIRMED.value,
            "confirmed_at": datetime.now(timezone.utc).isoformat(),
        })

    @staticmethod
    def _pending_signed(record: VaultRecord) -> bool:
        return record.status == TransactionStatus.PENDING and record.signed_transaction is not None

    @staticmethod
    def _public(record: VaultRecord) -> VaultTransaction:
        return VaultTransaction.model_validate(record.model_dump(include=set(VaultTransaction.model_fields)))
