# Integration Guide

## Connect the application

1. Use the migrated Supabase project or apply the baseline and Vault migrations to a new project. Configure the backend with the project's server-side Supabase credential and use the seed and recommendation scripts to populate a new demo dataset. [Database setup](database.md#migrations)
2. Configure the FastAPI provider and Solana environment variables. Point the dashboard's public API base and the server-side Vault gateway at the same FastAPI instance. Use the same `ADMIN_API_KEY` in FastAPI and the gateway. [Environment variables](deployment.md)
3. Open the dashboard in November 2026, run a scenario in **Optimization**, and sign in as an operator in **Solana Vault**. [Demo walkthrough](demo-guide.md)

## FinOps reporting and simulation

Pass `year` and `month` to the FinOps reads and voice commands for the selected reporting period. Use department IDs from `GET /departments` and persisted recommendation IDs from `GET /recommendations`. Symbols such as currency and percentage formatting belong in the presentation layer. Keep decimal money values as strings at the API boundary.

`GET /dashboard` computes a fresh summary. `POST /analyze` uses the administrative service header and persists recommendations. `POST /simulate` projects the eligible persisted recommendations for the requested period and returns current and projected spending, savings, and per-department budget utilization. Recommendation IDs, types, and department filters narrow the scenario. [HTTP contracts](api-contracts.md#finops)

## Voice and pricing

Send `text`, `language`, `year`, and `month` to `POST /voice/command`. The dashboard sends English prompts and supports browser speech recognition on HTTPS or localhost as well as typed input. Gemini receives the period summary, departments, cost records, and recommendations. If the response sets `requires_confirmation`, present the authorized operator workflow for a Vault action.

Set `synthesize_audio: true` to return audio with the voice response, or pass the response text to `POST /voice/synthesize` for on-demand playback. Decode `audio_base64` with the returned `audio_mime_type`. Use `POST /pricing/oracle` with a provider, service, and optional region to retrieve public rates through Firecrawl. Render provider links and the `retrieved_at` timestamp alongside extracted prices. [Copilot contracts](api-contracts.md#voice-and-pricing)

## Solana Devnet Vault

Wallet 1 signs, pays SOL fees, and controls minting and freeze authority for the demo mint it provisions. Wallet 2 has a public owner address. The backend derives both associated token accounts for `SOLANA_USDC_MINT` and uses the configured savings wallet as the single authorized transfer destination. Each write records the department and the optional linked recommendation. [Public Devnet addresses](../README.md#solana-devnet-evidence)

For a new demo vault, fund Wallet 1 with Devnet SOL, configure the wallet keys and HTTPS RPC, and run `python -m scripts.setup_devnet_usdc` from `backend/`. The script provisions the six-decimal SPL mint, both associated token accounts, and the initial 500 USDC-Test supply in one transaction. Save the printed mint address in `SOLANA_USDC_MINT`. A rerun recovers the configured or deterministic mint. The established demo vault uses the public mint and savings wallet listed in the README.

The browser uses `/api/secure/vault` on its own origin. Sign in through the gateway for a signed 30-minute operator session. The gateway validates each allowed request and adds `X-Admin-Key` when calling FastAPI. The header and Solana signer stay server-side.

- For a transfer, send `amount` as a positive string with up to six decimal places and submit an explicit confirmation. Use the department UUID from the reporting API.
- For the Kill-Switch, send `freeze: true` to freeze both associated USDC-Test accounts and `freeze: false` to thaw them. Include a reason and use a separate UUID for each action.
- Generate a UUID once per operation and preserve the payload for retries. A matching request reuses the reserved transaction. A conflicting payload under that UUID returns `409`.
- Display the pending state for `202` and use transaction history or the same POST to reconcile it. Show the Explorer link returned by the backend and confirm the terminal `status`. If the blockhash expires with no recorded transaction, verify the signature and balances before submitting a new operation. [Vault contracts](api-contracts.md#vault) · [Solana confirmation and expiry](https://solana.com/developers/docs/core/transactions/confirmation)

## Dashboard integration

Use `VITE_API_BASE_URL` for browser requests to FastAPI and `VITE_VAULT_GATEWAY_PATH=/api/secure` for the same-origin gateway. Include the dashboard origin in FastAPI's `CORS_ORIGINS`. The Vite dev server mounts the shared gateway locally and Vercel Functions mount it on HTTPS. The dashboard keeps unresolved mutation UUIDs and payloads in the current browser tab and offers **Retry original request**. [Deployment settings](deployment.md) · [Gateway contract](api-contracts.md#browser-vault-gateway)
