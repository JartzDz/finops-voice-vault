# HTTP API Contracts

FastAPI serves the API under `/api/v1`. The local base is `http://localhost:8000/api/v1`. OpenAPI defines the schemas and validation. FinOps amounts and Vault balances use JSON decimal strings. [Hosted Swagger UI](https://finops-voice-vault.onrender.com/docs) · [Hosted OpenAPI](https://finops-voice-vault.onrender.com/openapi.json)

## FinOps

Reporting reads accept `year` (2000–2100) and `month` (1–12), defaulting to November 2026. Reporting periods start at midnight UTC on the first day of the month.

| Method and path | Request and successful response |
| --- | --- |
| `GET /dashboard` | Reporting period. Returns a fresh `FinOpsSummary` with spend, budget, finding counts, and estimated monthly and annual savings. |
| `GET /costs` | Reporting period, optional `provider` and `department_id`. Returns cost rows, count, and total. |
| `GET /departments` | Reporting period. Returns department UUIDs, budgets, spend, utilization, and finding counts. |
| `GET /recommendations` | Reporting period and optional `department_id`, `recommendation_type`, `severity`, and `status`. Returns saved recommendation IDs and estimates. |
| `POST /simulate` | JSON with period, optional `department_id`, `recommendation_ids`, and `recommendation_types`, plus `projection_months` from 1 to 36 (default 12). Returns a read-only projection with spending and savings totals and department outcomes. |
| `POST /analyze` | Reporting period as query parameters and `X-Admin-Key`. Returns `summary`, `persisted_count`, and persisted `recommendations`. |

The simulator uses saved compute rightsizing and detached-disk findings with a recommendation status of `pending` or `approved`. It returns `400` for invalid selections, including overlapping findings for a cost or estimated savings above the corresponding cost. Invalid input returns `422`.

```bash
curl -fsS 'http://localhost:8000/api/v1/dashboard?year=2026&month=11'
curl -fsS 'http://localhost:8000/api/v1/simulate' \
  -H 'Content-Type: application/json' \
  -d '{"year":2026,"month":11,"recommendation_types":["underutilized_compute"],"projection_months":12}'
```

## Voice and pricing

| Method and path | Request | Successful response |
| --- | --- | --- |
| `POST /voice/command` | `text` (1–4,000 characters), optional `language` (default `es`), period, and `synthesize_audio` (default `false`). | `intent`, `message`, `data`, `requires_confirmation`, and optional audio fields. Gemini uses the selected period's FinOps context. |
| `POST /voice/synthesize` | `text` (1–4,000 characters). | Base64 MP3 in `audio_base64` and MIME type in `audio_mime_type`. |
| `POST /pricing/oracle` | `provider` (2–80 characters), `service` (2–120), and optional `region` (up to 80). | Echoed query, extracted `prices`, source URLs in `sources`, and `retrieved_at`. Price entries include item, price, currency, and billing unit when extracted. |

Sensitive intents such as `transfer` and `freeze` set `requires_confirmation`. The dashboard prompts the operator to use the separately authorized workflow. Provider failures return `502` and missing provider configuration returns `503`.

## Vault

Every FastAPI `/vault/*` endpoint requires `X-Admin-Key`. The browser uses the same-origin gateway described below.

| Method and path | Request | Successful response |
| --- | --- | --- |
| `GET /vault/balance` | No body. | `200` with Wallet 1 in the root and Wallet 2 under `savings`. Each has `wallet_address`, `sol_balance`, `balance` in USDC-Test, and finalized SPL `frozen` state. The root also includes `network`, `token_mint`, and `token_symbol`. |
| `GET /vault/transactions` | Optional `department_id`, `limit` from 1 to 100 (default 50), and `offset` ≥ 0 (default 0). | `200` with `VaultTransaction[]`, newest first. Reconciles available finalized statuses. An empty history returns `[]`. |
| `POST /vault/transfer` | `department_id`, `idempotency_key`, `confirmed: true`, and a positive decimal string `amount` with up to six decimal places. Optional `recommendation_id`. | `202` for a pending transaction or `200` for a terminal transaction. |
| `POST /vault/freeze` | `department_id`, `idempotency_key`, `confirmed: true`, boolean `freeze`, and a nonblank `reason` up to 1,000 characters. Optional `recommendation_id`. | `202` for a pending transaction or `200` for a terminal transaction. A confirmed freeze or thaw records the resulting `frozen` value. |

`department_id`, `idempotency_key`, and any supplied `recommendation_id` are UUIDs. The linked recommendation must belong to the department. Use a new idempotency UUID for a new operation such as thawing after a freeze. Reuse the original UUID and payload when retrying the same operation.

### Balance example

```json
{
  "wallet_address": "WALLET_1",
  "sol_balance": "1.982217520",
  "balance": "500.000000",
  "frozen": false,
  "token_mint": "5R6npgTbP3PZn1myPrMg2xfpP61uVDTLjEAqdbh5MXwL",
  "token_symbol": "USDC-Test",
  "network": "devnet",
  "savings": {
    "wallet_address": "guD1spzAPpqnSxCXQztywEEcTEvutM4Pe17UjgcLqqW",
    "sol_balance": "0.000000000",
    "balance": "0.000000",
    "frozen": false
  }
}
```

### Transaction example

The same `VaultTransaction` shape is returned by both POST routes and in history. `solana_tx` and `tx_signature` expose the same signature. `explorer_url` opens the transaction on Devnet.

```json
{
  "id": "00000000-0000-4000-8000-000000000002",
  "department_id": "00000000-0000-4000-8000-000000000001",
  "recommendation_id": null,
  "action": "transfer",
  "amount": "0.000001",
  "status": "confirmed",
  "solana_tx": "SOLANA_SIGNATURE",
  "tx_signature": "SOLANA_SIGNATURE",
  "explorer_url": "https://explorer.solana.com/tx/SOLANA_SIGNATURE?cluster=devnet",
  "created_at": "2026-11-28T18:00:00Z",
  "confirmed_at": "2026-11-28T18:00:15Z",
  "error_message": null,
  "frozen": null
}
```

- `pending` means the reservation exists and the service awaits a terminal Solana outcome. The assigned signature is available with `202`.
- `confirmed` means Solana finalized the transaction successfully. For a confirmed `freeze` or `unfreeze` action, `frozen` is `true` or `false`, respectively.
- `failed` is also terminal and includes `error_message`. In this case the POST still returns the transaction record with HTTP `200`. History can contain older records with null signatures or Explorer URLs.

| HTTP | Meaning |
| --- | --- |
| `403` | A protected FastAPI route received a missing or incorrect administrative key. |
| `409` | The UUID is reserved for a different payload, funds are insufficient, a token account blocks spending, or both token accounts already match the requested freeze state. |
| `422` | Input validation failed, confirmation is missing, the department does not exist, or a recommendation belongs to another department. |
| `502` | A Devnet balance read or an RPC request before reservation failed. |
| `503` | Administrative, Vault, or Supabase configuration is unavailable, or the data service fails. |

## Browser Vault gateway

The Vite server exposes the gateway in local development, and the Vercel Functions expose it on the dashboard's origin in the deployed app. Its base is `/api/secure/vault`.

| Method and path | Browser contract |
| --- | --- |
| `GET /session` | Returns `{ authenticated, expiresAt }`. `expiresAt` is Unix epoch seconds or null. |
| `POST /session` | Accepts JSON with `password` and starts a 30-minute signed session on successful operator sign-in. |
| `DELETE /session` | Clears the session cookie and returns an unauthenticated session. |
| `GET /balance` and `GET /transactions` | Require the signed session and proxy the FastAPI read contracts. |
| `POST /transfer` and `POST /freeze` | Require the signed session, same-origin request, JSON payload, and explicit confirmation. The gateway forwards the matching FastAPI response. |

The gateway attaches `X-Admin-Key` on the server after validating the operator session. The browser receives `401` for a missing session on protected routes or an invalid operator password. The gateway can return `502` for an unreachable upstream or rejected service credential and `504` for an upstream timeout. Retry an uncertain operation with the original UUID and payload. [Gateway configuration](deployment.md#vercel-frontend)
