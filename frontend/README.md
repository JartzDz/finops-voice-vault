# FinOps Voice Vault frontend

Run `npm install` and `npm run dev` in this directory. Open `http://localhost:5173` when using the public Render API. Use `npm run lint` and `npm run build` to validate changes.

The dashboard opens in November 2026, the backend's default period. It reads the public Render API at `https://finops-voice-vault.onrender.com/api/v1`. Set the optional public `VITE_API_BASE_URL` in `.env.local` to point to another instance, for example `http://localhost:8000/api/v1`. The backend's `CORS_ORIGINS` must include the exact frontend origin for cross-origin requests.

The microphone uses the browser's English speech recognition on HTTPS or localhost. Typed questions work in browsers without speech recognition. Gemini answers the question, and the separate ElevenLabs action generates playable audio. The pricing oracle depends on the backend's Firecrawl configuration.

## Solana Vault

The gateway serves `/api/secure/vault` on the dashboard's origin. Operators sign in with a shared demo password. Their signed session lasts 30 minutes and uses an HttpOnly, SameSite=Strict cookie with Secure on HTTPS. Signing out clears the browser cookie. Changing the demo password or session secret invalidates existing sessions.

| Variable | Value |
| --- | --- |
| `VITE_VAULT_GATEWAY_PATH` | `/api/secure` (public, also the default) |
| `ADMIN_API_KEY` | The exact server key configured on the backend receiving Vault requests |
| `VAULT_DEMO_PASSWORD` | A random password of at least 20 characters, shared privately with demo operators |
| `VAULT_SESSION_SECRET` | An independent random 32-byte value encoded as 64 hexadecimal characters |
| `VAULT_BACKEND_URL` | Optional server-only API base. The default is `https://finops-voice-vault.onrender.com/api/v1`. Include `/api/v1` and use HTTPS on Vercel. |

### Local setup

1. From `frontend`, copy `.env.example` to `.env.local` and fill the three server-only values above. For the password and signing secret, run `node -e "console.log(require('node:crypto').randomBytes(32).toString('hex'))"` twice and use one distinct value for each variable. Keep the `ADMIN_API_KEY` from the backend you point to.
2. Run `npm run dev` and open `http://localhost:5173`. Vite runs the same gateway locally. To use a local FastAPI instance for Vault, set `VAULT_BACKEND_URL=http://localhost:8000/api/v1` in the same file. Restart Vite after editing variables.
3. In **Solana Vault → Operator access**, sign in with `VAULT_DEMO_PASSWORD` and verify that balances and transaction history load. The confirmation dialogs submit only when the operator explicitly confirms.

### Vercel setup

1. In the Vercel project settings, set **Root Directory** to `frontend` and use the **Vite** framework preset. The built frontend is in `dist` and the gateway functions are under `frontend/api`. [Vite on Vercel](https://vercel.com/docs/frameworks/frontend/vite)
2. In **Project → Settings → Environment Variables**, add the four required variables from the table for **Production** and for any **Preview** environment where operators should have Vault access. Mark the three server-only credentials as sensitive. Keep the `VITE_` prefix for the public path only. Set `VAULT_BACKEND_URL` in the same settings only when overriding Render. [Vercel environment variables](https://vercel.com/docs/environment-variables/managing-environment-variables)
3. Redeploy so the frontend build and Functions receive the variables. Open the deployment's HTTPS URL and sign in. Add the deployed frontend origin to Render's `CORS_ORIGINS` for the dashboard's direct public API calls. Vault calls go through the same-origin Functions.

The gateway exposes session login and logout, reads for balance and history, and confirmed POSTs for transfer and freeze or unfreeze. It validates requests before attaching the server key to the allowed backend paths. The dashboard keeps the idempotency key and payload for retries in the current browser tab and polls history for pending operations. `npm test` exercises the gateway against an isolated test backend. Run `npm run build` and `npm run lint` for the frontend checks.

See the backend [HTTP contracts](../docs/api-contracts.md) and [integration guide](../docs/integration-guide.md).
