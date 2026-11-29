# Live Demo Guide

Use the dashboard, Supabase history, and Solana Explorer as the evidence on screen. The walkthrough fits a three-minute recording when the services and pricing results are prepared in advance. [Live dashboard](https://finops-voice-vault.vercel.app/) · [API health check](https://finops-voice-vault.onrender.com/health)

## Before presenting

1. Open the hosted dashboard and Render health endpoint. Use November 2026 and verify that the spend, recommendations, and departments load.
2. Verify the demo deployment settings. Render uses `APP_ENV`, `SUPABASE_URL`, `SUPABASE_SECRET_KEY`, `ADMIN_API_KEY`, `CORS_ORIGINS`, `GEMINI_API_KEY`, `ELEVENLABS_API_KEY`, `ELEVENLABS_VOICE_ID`, `FIRECRAWL_API_KEY`, `SOLANA_RPC_URL`, `SOLANA_VAULT_PRIVATE_KEY`, `SOLANA_SAVINGS_PUBLIC_KEY`, and `SOLANA_USDC_MINT`. Vercel uses the public `VITE_API_BASE_URL` and `VITE_VAULT_GATEWAY_PATH` and the server values `VAULT_BACKEND_URL`, `ADMIN_API_KEY`, `VAULT_DEMO_PASSWORD`, and `VAULT_SESSION_SECRET`. [Values, defaults, and hosting settings](deployment.md)
3. Sign in through **Solana Vault → Operator access** using the demo password off-screen. Verify both USDC-Test accounts are active, the operating account has spending balance and Devnet SOL, and recent transactions open in Devnet Explorer. [Public addresses and sample transactions](../README.md#solana-devnet-evidence)
4. Allow microphone access in a supported browser or prepare a typed question. Start an AWS EC2 pricing lookup in a second dashboard tab so published rates and sources are available while the recording runs.

## Walkthrough

| Time | Action and evidence |
| --- | --- |
| 0:00–0:40 | Open **Overview** and **Spend analytics**. Show AWS and Azure spend, department budgets, anomalies, and the November baseline of $6,634.94 in spend, 17 findings, and $1,756.72 in estimated monthly savings. |
| 0:40–1:10 | Open **Optimization**, select an eligible compute or disk finding, and click **Run simulation**. Show current and projected spend and department budget utilization. |
| 1:10–1:45 | Ask **Voice assistant** “Which department is over budget, and where can we reduce its cloud spend?” Show the grounded answer and click **Listen with ElevenLabs**. Show the **Cloud pricing** tab with the Firecrawl retrieval timestamp and published source links. |
| 1:45–2:20 | Open **Solana Vault**, note both balances, select **Transfer USDC-Test**, choose Engineering, and enter `0.000001`. Confirm and show the status, history entry, and Explorer link. Once confirmed, show the change in both balances. |
| 2:20–2:55 | Select **Activate Kill Switch**, choose Engineering, and enter a demo reason. After confirmation, show the frozen state and disabled transfer control. Select **Resume transfers**, enter a reason, and show both accounts active again. |

The November seed dataset projects $21,080.64 in annual savings from the full analysis. For the Engineering compute-only scenario, the baseline spend is $3,123.37, the estimated reduction is $1,261.95, and projected spend is $1,861.42 against a $1,500.00 budget. Present those values as modeled USD projections. The Vault proof uses the separately provisioned USDC-Test mint on Devnet.

## Confirm the on-chain result

Use **Transaction history** to show confirmed transfer, freeze, and unfreeze entries. Open **Explorer** for the relevant entry and verify the `cluster=devnet` transaction. Use the dashboard balance refresh after finality.

If a request shows an uncertain result, use **Retry original request** to preserve its UUID and payload. For a transaction that is still pending, use history and the existing signature to track finality. Finish the live walkthrough by confirming **Resume transfers** and verifying that both account states are active. [Vault HTTP contract](api-contracts.md#vault)
