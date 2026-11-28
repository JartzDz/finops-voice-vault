from uuid import UUID

from app.core.database import supabase
from app.schemas.vault import VaultTransaction


class VaultRecord(VaultTransaction):
    request_payload: dict | None = None
    signed_transaction: str | None = None
    last_valid_block_height: int | None = None


class VaultRepository:
    # PostgREST otherwise decodes PostgreSQL numeric values as JSON floats.
    columns = (
        "id,department_id,recommendation_id,action,amount::text,status,tx_signature,"
        "explorer_url,created_at,confirmed_at,error_message,request_payload,"
        "signed_transaction,last_valid_block_height"
    )

    def find(self, key: UUID) -> VaultRecord | None:
        rows = (
            supabase.table("vault_transactions").select(self.columns)
            .eq("idempotency_key", str(key)).limit(1).execute().data
        )
        return VaultRecord.model_validate(rows[0]) if rows else None

    def reserve(self, key: UUID, values: dict) -> VaultRecord:
        supabase.table("vault_transactions").upsert(
            {"idempotency_key": str(key), **values},
            on_conflict="idempotency_key",
            ignore_duplicates=True,
            returning="minimal",
        ).execute()
        record = self.find(key)
        if record is None:
            raise RuntimeError("Vault reservation could not be read")
        return record

    def list(self, department_id: UUID | None, limit: int, offset: int) -> list[VaultRecord]:
        query = supabase.table("vault_transactions").select(self.columns)
        if department_id is not None:
            query = query.eq("department_id", str(department_id))
        rows = (
            query.order("created_at", desc=True).order("id", desc=True)
            .range(offset, offset + limit - 1).execute().data
        )
        return [VaultRecord.model_validate(row) for row in rows]

    def settle(self, record: VaultRecord, values: dict) -> VaultRecord:
        # A terminal result written by another worker wins over a stale read.
        supabase.table("vault_transactions").update(values, returning="minimal").eq(
            "id", str(record.id)
        ).eq("status", "pending").execute()
        row = (
            supabase.table("vault_transactions").select(self.columns)
            .eq("id", str(record.id)).single().execute().data
        )
        return VaultRecord.model_validate(row)

    def department_exists(self, department_id: UUID) -> bool:
        return bool(
            supabase.table("departments").select("id")
            .eq("id", str(department_id)).limit(1).execute().data
        )

    def recommendation_belongs_to(self, recommendation_id: UUID, department_id: UUID) -> bool:
        return bool(
            supabase.table("recommendations").select("id").eq("id", str(recommendation_id))
            .eq("department_id", str(department_id)).limit(1).execute().data
        )
