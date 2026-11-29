# Database

Supabase PostgreSQL stores the FinOps reporting dataset, persisted recommendations, and Solana Vault audit trail. FastAPI accesses these tables through the Supabase SDK and PostgREST. The baseline enables row-level security on all five tables and declares no public policies. The backend uses its server-side Supabase service credential to access them.

## Data model

| Table | Purpose and keys |
| --- | --- |
| `departments` | Department UUIDs, unique names, and monthly USD budgets. The baseline seeds Engineering, Data & AI, Operations, and Product. |
| `focus_cost_usage` | Synthetic AWS and Azure billing records with FOCUS-inspired provider, service, resource, cost, currency, and billing and charge periods. Each row belongs to a department. |
| `resource_metrics` | Timestamped CPU or disk attachment observations. The baseline enforces uniqueness on the cost record and observation timestamp. |
| `recommendations` | Period-specific findings with department, optional cost row, type, severity, estimated monthly savings, and workflow status. A unique `deduplication_key` preserves one saved finding per rule and scope. |
| `vault_transactions` | Department and optional recommendation references, action, exact decimal amount, wallet addresses, request UUID, Solana signature, Explorer URL, submission data, and status timestamps. |

## Migrations

The hackathon Supabase project uses the baseline tables and the applied Vault incremental migration. Live Devnet transfer, freeze, and unfreeze results are stored as confirmed rows.

For a new Supabase project, apply these SQL files in order using the SQL Editor or a linked Supabase migration workflow.

1. The baseline creates the tables, indexes, constraints, and demo department budgets. [Initial schema](../supabase/migrations/202611270001_initial.sql)
2. The Vault migration preserves full token precision with unrestricted PostgreSQL `numeric` and adds `request_payload`, `signed_transaction`, and `last_valid_block_height`. It enforces completeness for signed reservations and reloads the PostgREST schema. [Vault idempotency migration](../supabase/migrations/202611280001_vault_idempotency.sql)

For an existing project, use the SQL audit to inspect the baseline before applying incremental migrations. Apply each migration once. The deployed baseline also enforces uniqueness on cost records by provider, resource, and period, and on recommendations by `(cost_usage_id, recommendation_type)`. The demo imports use a different cost UUID for each resource period, so saved findings remain separate by month. [Read-only schema audit](../supabase/schema_audit.sql)

## Persistence and reconciliation

- **Cost ingestion.** `python -m scripts.seed_data` upserts deterministic cost records and metrics for the demo. A rerun updates matching demo rows. Use a dedicated project or dataset when seeding.
- **Recommendations.** The deduplication key combines the UTC reporting month, department UUID, rule type, and the cost record UUID or department-wide scope. Upsert ignores existing keys and preserves the recommendation UUID, status, and saved estimates. Dashboard analysis and scenario simulation are read-only.
- **Vault reservations.** PostgreSQL enforces a unique `idempotency_key` UUID and a unique `tx_signature`. The backend commits the canonical request, signed transaction bytes, signature, and blockhash expiration height before broadcast. Identical retries reuse the saved reservation. A changed request under the same UUID returns HTTP `409`. Historical rows with no canonical payload remain in the audit trail and keep their UUIDs reserved.
- **Vault finality.** Solana RPC reconciles the signature to a terminal status. A guarded update moves only a pending row to confirmed or failed. API amounts are read from PostgreSQL as text and returned as decimal strings.

## Verification

Run the backend test suite from `backend/`. The opt-in Supabase check reads the seeded dataset and verifies saved recommendation identities and analysis totals.

```bash
python -m pytest -q
FINOPS_TEST_SUPABASE_READONLY=1 python -m pytest -q tests/integration/test_supabase_readonly.py
```

From the repository root, run `python backend/scripts/test_postgres_migration.py` with Docker and `postgres:17-alpine` to exercise the initial schema, RLS, and concurrent recommendation deduplication in disposable PostgreSQL. The Vault integration tests cover reservation-before-send, replay, conflicts, and finalized status updates. The live evidence links open the corresponding Devnet transactions. [Devnet evidence](../README.md#solana-devnet-evidence)
