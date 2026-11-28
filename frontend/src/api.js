const apiBase = (import.meta.env.VITE_API_BASE_URL || 'https://finops-voice-vault.onrender.com/api/v1').replace(/\/+$/, '')
const gatewayPath = (import.meta.env.VITE_VAULT_GATEWAY_PATH ?? '/api/secure').trim()

// The gateway lives on the app's origin and authenticates the browser session there.
export const vaultAvailable = /^\/[\w-]+(?:\/[\w-]+)*\/?$/.test(gatewayPath)
const vaultBase = gatewayPath.replace(/\/$/, '')
export const vaultSessionExpired = 'vault:session-expired'
const featureNames = {
  '/voice/command': 'The voice assistant',
  '/voice/synthesize': 'ElevenLabs audio',
  '/pricing/oracle': 'The Firecrawl pricing oracle',
}

export class ApiError extends Error {
  constructor(message, status) {
    super(message)
    this.status = status
  }
}

async function request(path, { query, body, method = body === undefined ? 'GET' : 'POST', signal, vault = false, timeout = 65000 } = {}) {
  if (vault && !vaultAvailable) throw new ApiError('The authenticated Vault gateway is not configured.')

  const search = new URLSearchParams(Object.entries(query ?? {}).filter(([, value]) => value != null))
  const base = vault ? vaultBase : apiBase
  const url = `${base}${path}${search.size ? `?${search}` : ''}`
  const deadline = AbortSignal.timeout(timeout)
  const requestSignal = signal ? AbortSignal.any([signal, deadline]) : deadline
  let response
  let payload

  try {
    response = await fetch(url, {
      method,
      headers: body === undefined ? { Accept: 'application/json' } : {
        Accept: 'application/json', 'Content-Type': 'application/json',
      },
      body: body === undefined ? undefined : JSON.stringify(body),
      credentials: vault ? 'same-origin' : 'omit',
      redirect: vault ? 'error' : 'follow',
      cache: 'no-store',
      signal: requestSignal,
    })
    payload = await response.json().catch(() => null)
    requestSignal.throwIfAborted()
  } catch (error) {
    if (signal?.aborted) throw error
    throw new ApiError(deadline.aborted
      ? 'The request timed out. Please try again.'
      : 'Could not reach the service. Check your connection and try again.')
  }

  if (!response.ok) {
    const detail = payload?.detail
    if (vault && path !== '/vault/session' && response.status === 401) {
      window.dispatchEvent(new Event(vaultSessionExpired))
      throw new ApiError('Sign in to access the Vault.', 401)
    }
    const feature = vault ? 'The Solana Vault' : featureNames[path]
    if (feature && [404, 501].includes(response.status)) {
      throw new ApiError(`${feature} is unavailable in the current API deployment (HTTP ${response.status}).`, response.status)
    }
    const validation = Array.isArray(detail)
      ? detail.map(({ loc, msg }) => `${loc?.slice(1).join('.') || 'Request'}: ${msg}`).join(' · ')
      : ''
    throw new ApiError(
      (typeof detail === 'string' ? detail : validation) || `The service returned HTTP ${response.status}.`,
      response.status,
    )
  }
  if (payload == null) throw new ApiError('The service returned an unreadable response.', response.status)
  return payload
}

export const api = {
  dashboard: (query, signal) => request('/dashboard', { query, signal }),
  departments: (query, signal) => request('/departments', { query, signal }),
  costs: (query, signal) => request('/costs', { query, signal }),
  recommendations: (query, signal) => request('/recommendations', { query, signal }),
  simulate: (body, signal) => request('/simulate', { body, signal }),
  voiceCommand: (body, signal) => request('/voice/command', { body, signal }),
  speech: (body, signal) => request('/voice/synthesize', { body, signal }),
  pricing: (body, signal) => request('/pricing/oracle', { body, signal, timeout: 240000 }),
  vaultSession: (signal) => request('/vault/session', { signal, vault: true }),
  vaultSignIn: (password) => request('/vault/session', { body: { password }, vault: true }),
  vaultSignOut: () => request('/vault/session', { method: 'DELETE', vault: true }),
  vaultBalance: (signal) => request('/vault/balance', { signal, vault: true }),
  vaultHistory: (query, signal) => request('/vault/transactions', { query, signal, vault: true }),
  vaultOperation: (operation, body) => request(`/vault/${operation}`, { body, vault: true }),
}
