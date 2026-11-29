# Deployment

FinOps Voice Vault uses Render for FastAPI, Vercel for the React dashboard and Vault gateway, Supabase for PostgreSQL, and Solana Devnet for SPL transactions. [Live dashboard](https://finops-voice-vault.vercel.app/) · [Render health endpoint](https://finops-voice-vault.onrender.com/health) · [API reference](https://finops-voice-vault.onrender.com/docs)

## Supabase

The demo database uses the baseline schema and the applied Vault migration. For a new project, apply both migration files in order, then run `python -m scripts.seed_data` and `python -m scripts.save_recommendations` from `backend/` with the new Supabase credentials. Use a dedicated project for demo data. [Database and migrations](database.md#migrations)

## Render backend

1. Create or configure a Render Web Service from the repository and select the **Docker** runtime. Set **Root Directory** to `backend`, **Dockerfile Path** to `./Dockerfile`, and **Docker Build Context** to `.`. The Dockerfile starts Uvicorn on `0.0.0.0` using Render's `PORT`. [Render monorepos](https://render.com/docs/monorepo-support) · [Docker on Render](https://render.com/docs/docker)
2. Set the HTTP health check path to `/health` and configure the environment below. This route checks process liveness. Use the dashboard and Vault reads to check downstream services. [Render health checks](https://render.com/docs/health-checks)

| Variable | Value for the demo | Scope |
| --- | --- | --- |
| `APP_ENV` | `production` | Backend setting |
| `APP_NAME` | Optional, defaults to `FinOps Voice Vault` | Backend setting |
| `SUPABASE_URL` | HTTPS project URL | Backend setting |
| `SUPABASE_SECRET_KEY` | Supabase server credential with service-role access | Secret |
| `ADMIN_API_KEY` | A strong printable ASCII service key, shared with the Vercel gateway | Secret |
| `CORS_ORIGINS` | JSON array of allowed browser origins, e.g. `["https://finops-voice-vault.vercel.app"]`. Add each authorized preview or local origin explicitly. | Backend setting |
| `GEMINI_API_KEY` | Gemini API credential | Secret |
| `GEMINI_MODEL` | Optional, defaults to `gemini-3.5-flash-lite` | Backend setting |
| `ELEVENLABS_API_KEY` | ElevenLabs API credential | Secret |
| `ELEVENLABS_VOICE_ID` | ElevenLabs voice identifier | Backend setting |
| `ELEVENLABS_MODEL_ID` | Optional, defaults to `eleven_multilingual_v2` | Backend setting |
| `FIRECRAWL_API_KEY` | Firecrawl API credential | Secret |
| `SOLANA_RPC_URL` | HTTPS Devnet RPC, defaults to `https://api.devnet.solana.com`. Treat a provider URL with embedded credentials as a secret. | Backend setting |
| `SOLANA_VAULT_PRIVATE_KEY` | Wallet 1 signer as a Base58 keypair or Solana CLI JSON array. Wallet 1 holds Devnet SOL for fees. | Secret |
| `SOLANA_SAVINGS_PUBLIC_KEY` | Wallet 2 public owner address | Public address |
| `SOLANA_USDC_MINT` | Public address of the six-decimal USDC-Test mint | Public address |
| `CPU_THRESHOLD` | Optional, defaults to `10` percent | Backend setting |
| `ANOMALY_THRESHOLD` | Optional, defaults to `30` percent | Backend setting |
| `RIGHTSIZING_SAVINGS_RATE` | Optional, defaults to `0.5` | Backend setting |

The README lists the established public mint and savings wallet. The signer must match the operating wallet and mint freeze authority. Use the provisioning flow for a dedicated Devnet deployment. [Public addresses](../README.md#solana-devnet-evidence) · [Vault provisioning](integration-guide.md#solana-devnet-vault)

## Vercel frontend

1. Import the repository and set the Vercel **Root Directory** to `frontend` and **Framework Preset** to **Vite**. With Node.js 24, use `npm ci` to install, `npm run build` to build, and `dist` as the output directory. Vercel serves `frontend/api/secure/vault/*.js` as Functions using the checked-in `vercel.json`. [Vite on Vercel](https://vercel.com/docs/frameworks/frontend/vite) · [Node.js versions](https://vercel.com/docs/functions/runtimes/node-js/node-js-versions)
2. Configure the following variables in **Production** and in each **Preview** environment used for the demo. Redeploy after changing values so the frontend build and Functions use the same configuration. [Vercel environment variables](https://vercel.com/docs/environment-variables)

| Variable | Value for the demo | Scope |
| --- | --- | --- |
| `VITE_API_BASE_URL` | FastAPI base ending in `/api/v1`. The app defaults to `https://finops-voice-vault.onrender.com/api/v1`. | Public build variable |
| `VITE_VAULT_GATEWAY_PATH` | `/api/secure`, also the default | Public build variable |
| `VAULT_BACKEND_URL` | Server-side FastAPI base ending in `/api/v1`. Defaults to the same Render API. Use HTTPS on Vercel. | Server only |
| `ADMIN_API_KEY` | Exact match for Render's service key | Server secret |
| `VAULT_DEMO_PASSWORD` | Random operator password, 20–256 characters | Server secret |
| `VAULT_SESSION_SECRET` | Independent random 32-byte value encoded as 64 hexadecimal characters | Server secret |

To generate fresh demo credentials, run the command below separately for the operator password and signing secret. Store the two outputs in Vercel or the ignored `frontend/.env.local` for local development.

```bash
node -e "console.log(require('node:crypto').randomBytes(32).toString('hex'))"
```

Use the `VITE_` prefix exclusively for browser-visible settings. Store the Supabase service credential, Solana signer, and provider keys on Render. Share the demo operator password privately. Rotating it or the session signing secret invalidates existing operator sessions.

## Smoke checks

1. Open the Render health endpoint and the dashboard for the November 2026 period. Confirm the Vercel origin is allowed by Render's CORS configuration.
2. Open **Voice assistant**, ask a question, and click **Listen with ElevenLabs**. Run a public lookup in **Cloud pricing** and check the source links and retrieval timestamp.
3. In **Solana Vault**, use **Operator access** to sign in. Verify the Devnet balances and transaction history. The first signed-in read checks the gateway credential, the migrated database, and the Solana RPC across the balance and history requests.
4. Run the transfer and Kill-Switch walkthrough with the demo mint. Verify the final transaction status and Explorer link, then restore spending. [Live demo runbook](demo-guide.md)
