# FinOps Voice Vault

**Dev3pack hackathon submission** · [Live Demo](https://finops-voice-vault.vercel.app/) · **Demo Video (< 3 min)** · [Live API reference](https://finops-voice-vault.onrender.com/docs)

<!-- [Demo Video (< 3 min)](VIDEO_URL) -->

FinOps Voice Vault brings multicloud spend analysis, a voice and pricing copilot, and operator-controlled Solana transactions into one dashboard. A reviewer can inspect AWS and Azure spend, project the impact of a recommendation, ask a question about the reporting period, and verify a USDC-Test transfer or Kill-Switch action on Solana Devnet.

The demo uses synthetic AWS and Azure records in a FOCUS-inspired schema. Savings estimates are denominated in USD. The Vault moves a separate Devnet test token through real on-chain transactions.

## Architecture

```mermaid
flowchart LR
  UI["Web dashboard: React / Vite on Vercel"] -->|"FinOps, voice, and pricing"| API["FastAPI on Render"]
  UI -->|"Same-origin operator session"| GW["Vault gateway: Vercel Functions"]
  GW -->|"X-Admin-Key"| API
  API --> FIN["FinOps and data engine"]
  FIN --> DB[("Supabase PostgreSQL")]
  API --> AI["Copilot: Gemini, ElevenLabs, Firecrawl"]
  API --> V["Solana Devnet Vault"]
  V -->|"Idempotency and audit trail"| DB
  V -->|"SPL transfers, freeze, and thaw"| S["Solana Devnet"]
```

| Module | What it delivers |
| --- | --- |
| [FinOps and data](docs/database.md) | Ingests synthetic AWS and Azure costs and metrics into Supabase PostgreSQL. Detects low compute utilization, detached disks, cost anomalies, and budget overruns. Persists deduplicated findings and projects savings using the migrated schema. |
| [Voice and pricing copilot](docs/api-contracts.md#voice-and-pricing) | Gemini answers natural-language questions with FinOps context. ElevenLabs synthesizes playable audio. Firecrawl retrieves current public pricing pages and extracts rates with source links and retrieval timestamps. |
| [Solana Devnet Vault](docs/architecture.md#solana-devnet-vault) | Transfers USDC-Test to the configured savings wallet and freezes or thaws both SPL accounts on-chain. FastAPI requires `X-Admin-Key`. PostgreSQL reserves a unique UUID and the signed transaction before broadcast. Identical retries retain the original signature, and a changed payload under the same UUID returns `409`. |
| [Web dashboard](docs/integration-guide.md#dashboard-integration) | React and Vite present spend metrics, recommendations, a scenario simulator, microphone and typed copilot input, pricing results, and authenticated Vault controls. |

## Solana Devnet evidence

| Public configuration | Address |
| --- | --- |
| `SOLANA_USDC_MINT` | [`5R6npgTbP3PZn1myPrMg2xfpP61uVDTLjEAqdbh5MXwL`](https://explorer.solana.com/address/5R6npgTbP3PZn1myPrMg2xfpP61uVDTLjEAqdbh5MXwL?cluster=devnet) |
| `SOLANA_SAVINGS_PUBLIC_KEY` | [`guD1spzAPpqnSxCXQztywEEcTEvutM4Pe17UjgcLqqW`](https://explorer.solana.com/address/guD1spzAPpqnSxCXQztywEEcTEvutM4Pe17UjgcLqqW?cluster=devnet) |

The linked transactions have finalized successfully on Devnet and their audit records are confirmed in Supabase. [USDC-Test transfer](https://explorer.solana.com/tx/2CoW8iJw8kyjdBQ8jLjnwzRdvg4SS9LRgNpPmVb2byj55CSJR2crWX2EmVa1wmqeJfSfMpa2q5eHjecUoLLbBVHb?cluster=devnet) · [Kill-Switch activation](https://explorer.solana.com/tx/2eKsdtu2Lr2GE35GwVNivo7EfEk7hUWjLFYa2KmNVBZC2GhrhWSspu2NtKPaXLYfKJJuLy7r58yvnYNW9nw1DgMi?cluster=devnet) · [Resume transfers](https://explorer.solana.com/tx/2EpwEoXJn92w9U7bXdqu8ipLFX8MqcoHrX6aKnoDZMw1Qoemg8FFC6yoYRCteN1obk3rpU86jjQUu6jKSTncnyHj?cluster=devnet)

## Run locally

Use Python 3.14, Node.js 24, npm, a Supabase project, and provider credentials. The commands below use a Bash-compatible shell. On Windows PowerShell, activate the Python environment with `.\.venv\Scripts\Activate.ps1` and use `Copy-Item` for the environment templates.

### Backend

From the repository root, install the backend and configure `backend/.env` using the deployment guide. Initialize an empty Supabase project with both migrations. Use the provisioned team vault or initialize a dedicated Devnet vault with the setup script. [Database setup](docs/database.md#migrations) · [Environment settings](docs/deployment.md#render-backend) · [Devnet provisioning](docs/integration-guide.md#solana-devnet-vault)

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
test -f .env || cp .env.example .env
```

For a new demo dataset, run the seed and recommendation scripts from `backend/`.

```bash
python -m scripts.check_connection
python -m scripts.seed_data
python -m scripts.save_recommendations
```

Start FastAPI from `backend/`. [Local Swagger UI](http://localhost:8000/docs) · [Local OpenAPI schema](http://localhost:8000/openapi.json)

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### Frontend

Open a second terminal at the repository root and prepare the Vite app.

```bash
cd frontend
npm ci
test -f .env.local || cp .env.example .env.local
```

In `frontend/.env.local`, set `VITE_API_BASE_URL` and `VAULT_BACKEND_URL` to `http://localhost:8000/api/v1`, keep `VITE_VAULT_GATEWAY_PATH=/api/secure`, and configure the matching administrative key and the two operator session credentials. Start Vite and open the dashboard. [Local dashboard](http://localhost:5173) · [Frontend settings](docs/deployment.md#vercel-frontend)

```bash
npm run dev
```

## Tests

```bash
# From backend/
python -m pytest -q
FINOPS_TEST_SUPABASE_READONLY=1 python -m pytest -q tests/integration/test_supabase_readonly.py

# From frontend/
npm test
npm run lint
npm run build
```

The optional Supabase test uses the configured demo dataset. The browser gateway tests run against an isolated upstream. [Database verification](docs/database.md#verification)

## Documentation

- [Architecture](docs/architecture.md)
- [HTTP contracts and Vault gateway](docs/api-contracts.md)
- [Database and migrations](docs/database.md)
- [Integration guide](docs/integration-guide.md)
- [Render and Vercel deployment](docs/deployment.md)
- [Live demo walkthrough](docs/demo-guide.md)
