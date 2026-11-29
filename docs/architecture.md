# Architecture

FinOps Voice Vault combines a cloud cost engine, a voice and pricing copilot, a Solana Devnet vault, and a React dashboard. The application runs as a Dockerized FastAPI service on Render and a Vite application with Vault gateway functions on Vercel. Supabase PostgreSQL stores the cloud reporting data and the Vault audit trail.

```mermaid
flowchart LR
  Operator["FinOps operator"] --> UI["React / Vite dashboard"]
  UI -->|"Reporting, simulation, copilot"| API["FastAPI on Render"]
  UI -->|"Same-origin operator session"| Gateway["Vault gateway on Vercel"]
  Gateway -->|"X-Admin-Key"| API
  Seed["Deterministic AWS and Azure import"] --> DB[("Supabase PostgreSQL")]
  API --> Engine["FinOps rules and projections"]
  Engine --> DB
  API --> Copilot["Voice and pricing services"]
  Copilot --> Gemini["Gemini"]
  Copilot --> ElevenLabs["ElevenLabs"]
  Copilot --> Firecrawl["Firecrawl"]
  API --> Vault["Vault service"]
  Vault -->|"Reserve and reconcile"| DB
  Vault -->|"Signed SPL operations"| Solana["Solana Devnet"]
  UI -->|"Transaction links"| Explorer["Solana Explorer"]
```

## FinOps and data

The seed script upserts deterministic, synthetic AWS and Azure cost and usage records with resource metrics into a FOCUS-inspired data model. The engine analyzes a UTC reporting month and produces findings for sustained low compute utilization, detached disks, month-over-month cost anomalies, and budget overruns. Configurable thresholds control the CPU, anomaly, and rightsizing rules. The engine aggregates eligible USD costs and calculates estimated monthly and annual savings.

Dashboard reads compute a fresh summary. The administrative analyze route persists recommendations with deterministic deduplication keys. The simulator uses persisted, eligible compute and disk recommendations to calculate projected spending, savings, and budget utilization as a read-only scenario. [Database and migrations](database.md) · [HTTP contracts](api-contracts.md)

## Voice and pricing

The browser converts microphone input into text where speech recognition is available and also accepts typed questions. FastAPI sends the selected period's summary, department names and budgets, cost records, and recommendations to Gemini. Gemini returns a message and classified intent. The dashboard requests ElevenLabs MP3 audio on demand and plays the decoded result. The pricing oracle queries Firecrawl at request time for published provider prices and returns structured rates, source links, and a retrieval timestamp.

A sensitive voice intent signals that the operator must use a separate authorized workflow. The Vault confirmation dialog provides explicit intent, the Vercel gateway verifies the operator session, and FastAPI verifies the service credential before a mutation. [Integration guide](integration-guide.md)

## Solana Devnet Vault

Wallet 1 owns the operating token account, signs transactions, pays SOL network fees, and holds the SPL mint's freeze authority. Wallet 2 owns the savings token account. FastAPI derives and validates the two associated token accounts for the configured six-decimal USDC-Test mint and reads finalized SOL and SPL balances from Devnet. The same configured savings wallet receives transfers for every department. Department and optional recommendation UUIDs record the business context.

A transfer uses SPL checked transfer instructions. The Kill-Switch uses SPL freeze or thaw instructions to change the state of both Vault token accounts. Frozen accounts block SPL transfers and burns. The scope is the two associated accounts for the demo mint. [Public addresses and finalized transactions](../README.md#solana-devnet-evidence)

```mermaid
sequenceDiagram
  participant UI as React dashboard
  participant GW as Same-origin Vault gateway
  participant API as FastAPI Vault
  participant DB as Supabase PostgreSQL
  participant RPC as Solana Devnet
  UI->>GW: Confirm operation with UUID and session cookie
  GW->>API: Forward validated request with X-Admin-Key
  API->>DB: Check existing UUID
  alt Same UUID with different payload
    API-->>GW: HTTP 409
    GW-->>UI: Idempotency conflict
  else New operation or matching retry
    alt New operation
      API->>RPC: Verify accounts and get a recent blockhash
      API->>DB: Reserve UUID, payload, signature, and signed bytes
      API->>RPC: Broadcast the persisted transaction
    else Matching retry
      API->>RPC: Reconcile or replay only the persisted bytes when needed
    end
    opt Finalized Solana outcome
      RPC-->>API: Finalized signature status
      API->>DB: Record confirmed or failed result
    end
    API-->>GW: Transaction status, signature, and Explorer link
    GW-->>UI: JSON response
  end
```

## Dashboard and trust boundaries

The dashboard renders spend analytics, recommendations, a scenario simulator, the voice assistant, public pricing, and Vault controls. Public FinOps and copilot calls go directly to FastAPI across CORS. Vault calls go through same-origin gateway functions. The gateway uses a 30-minute signed session in an HttpOnly, SameSite=Strict cookie with Secure on HTTPS. It forwards the service credential only to the allowlisted Vault endpoints. [Gateway contract](api-contracts.md#browser-vault-gateway)

Keep the Supabase service key, provider keys, and Solana signer in the backend environment. Only the matching administrative service key and gateway session credentials belong in the frontend server environment. Keep the demo dataset suitable for public access because the FinOps reads and copilot routes are public. [Deployment](deployment.md)
