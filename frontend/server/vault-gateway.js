import { createHash, createHmac, randomBytes, timingSafeEqual } from 'node:crypto'

export const vaultPrefix = '/api/secure/vault'
const renderApi = 'https://finops-voice-vault.onrender.com/api/v1'
const sessionSeconds = 30 * 60
const bodyLimit = 16 * 1024
const maxTokenUnits = 18446744073709551615n
const uuid = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i
const routes = new Map([
  [`${vaultPrefix}/session`, ['GET', 'POST', 'DELETE']],
  [`${vaultPrefix}/balance`, ['GET']],
  [`${vaultPrefix}/transactions`, ['GET']],
  [`${vaultPrefix}/transfer`, ['POST']],
  [`${vaultPrefix}/freeze`, ['POST']],
])

class GatewayError extends Error {
  constructor(status, message) {
    super(message)
    this.status = status
  }
}

function json(status, data, headers = {}) {
  return Response.json(data, {
    status,
    headers: { 'Cache-Control': 'private, no-store', 'X-Content-Type-Options': 'nosniff', ...headers },
  })
}

function loopback(url) {
  return ['localhost', '127.0.0.1', '[::1]'].includes(url.hostname)
}

function settings(env, local) {
  const adminKey = env.ADMIN_API_KEY
  const password = env.VAULT_DEMO_PASSWORD
  const secret = env.VAULT_SESSION_SECRET
  if (!adminKey?.trim() || /[^\x20-\x7e]/.test(adminKey) || password?.length < 20 ||
    !password || password.length > 256 || !/^[0-9a-f]{64}$/i.test(secret ?? '')) return null

  try {
    const backend = new URL(env.VAULT_BACKEND_URL || renderApi)
    if ((backend.protocol !== 'https:' && !(local && backend.protocol === 'http:' && loopback(backend))) ||
      backend.username || backend.password || backend.search || backend.hash) return null

    const passwordHash = createHash('sha256').update(password).digest()
    const sessionKey = createHmac('sha256', Buffer.from(secret, 'hex')).update(passwordHash).digest()
    return { adminKey, passwordHash, sessionKey, backend: backend.href.replace(/\/+$/, '') }
  } catch {
    return null
  }
}

const now = () => Math.floor(Date.now() / 1000)
const cookieName = (secure) => secure ? '__Host-finops-vault' : 'finops-vault-local'
const sign = (payload, key) => createHmac('sha256', key).update(payload).digest('base64url')

function cookie(secure, token, maxAge) {
  return `${cookieName(secure)}=${token}; Path=/; HttpOnly; SameSite=Strict; Max-Age=${maxAge}${secure ? '; Secure' : ''}`
}

function sessionExpiry(request, secure, key) {
  const cookies = request.headers.get('cookie')?.split(';').map((entry) => entry.trim()) ?? []
  const prefix = `${cookieName(secure)}=`
  const matches = cookies.filter((entry) => entry.startsWith(prefix))
  if (matches.length !== 1) return null
  const [match, expires, nonce, mac] = /^(\d{10})\.([a-f0-9]{32})\.([\w-]{43})$/.exec(matches[0].slice(prefix.length)) ?? []
  const expiry = Number(expires)
  const current = now()
  if (!match || expiry <= current || expiry > current + sessionSeconds) return null
  const expected = sign(`${expires}.${nonce}`, key)
  return timingSafeEqual(Buffer.from(mac), Buffer.from(expected)) ? expiry : null
}

async function readJson(request) {
  if (request.headers.get('content-type')?.split(';')[0].trim().toLowerCase() !== 'application/json') {
    throw new GatewayError(415, 'Send the request as application/json.')
  }
  if (Number(request.headers.get('content-length')) > bodyLimit) throw new GatewayError(413, 'Request body is too large.')
  if (!request.body) throw new GatewayError(400, 'A JSON request body is required.')

  const reader = request.body.getReader()
  const chunks = []
  let size = 0
  try {
    while (true) {
      const { value, done } = await reader.read()
      if (done) break
      size += value.byteLength
      if (size > bodyLimit) {
        void reader.cancel().catch(() => {})
        throw new GatewayError(413, 'Request body is too large.')
      }
      chunks.push(value)
    }
    const payload = JSON.parse(new TextDecoder('utf-8', { fatal: true }).decode(Buffer.concat(chunks)))
    if (payload && typeof payload === 'object' && !Array.isArray(payload)) return payload
  } catch (error) {
    if (error instanceof GatewayError) throw error
  } finally {
    reader.releaseLock()
  }
  throw new GatewayError(400, 'Send a valid JSON object.')
}

function queryFor(url, operation) {
  const clean = new URLSearchParams()
  for (const [key, value] of url.searchParams) {
    const valid = operation === 'transactions' && !clean.has(key) && (
      (key === 'department_id' && uuid.test(value)) ||
      (key === 'limit' && /^[0-9]{1,3}$/.test(value) && Number(value) >= 1 && Number(value) <= 100) ||
      (key === 'offset' && /^[0-9]{1,16}$/.test(value) && Number.isSafeInteger(Number(value)))
    )
    if (!valid) throw new GatewayError(422, 'Invalid Vault query parameters.')
    clean.append(key, value)
  }
  return clean
}

function validAmount(amount) {
  if (typeof amount !== 'string' || !/^[0-9]{1,14}(?:\.[0-9]{1,6})?$/.test(amount)) return false
  const [units, fraction = ''] = amount.split('.')
  const baseUnits = BigInt(units + fraction.padEnd(6, '0'))
  return baseUnits > 0n && baseUnits <= maxTokenUnits
}

function validateOperation(operation, payload) {
  const transfer = operation === 'transfer'
  const fields = ['department_id', 'recommendation_id', 'idempotency_key', 'confirmed', ...(transfer ? ['amount'] : ['freeze', 'reason'])]
  const validId = (value) => typeof value === 'string' && uuid.test(value)
  if (Object.keys(payload).some((key) => !fields.includes(key)) ||
      !validId(payload.department_id) || !validId(payload.idempotency_key) || payload.confirmed !== true ||
      (payload.recommendation_id != null && !validId(payload.recommendation_id))) {
    throw new GatewayError(422, 'Vault operations require valid IDs and explicit confirmation.')
  }
  if (transfer && !validAmount(payload.amount)) {
    throw new GatewayError(422, 'Enter a positive amount with up to six decimals within the USDC-Test limit.')
  }
  if (!transfer && (typeof payload.freeze !== 'boolean' || typeof payload.reason !== 'string' ||
    !payload.reason.trim() || [...payload.reason].length > 1000)) {
    throw new GatewayError(422, 'Choose a freeze state and enter a reason of up to 1,000 characters.')
  }
}

async function sessionResponse(request, secure, config) {
  if (request.method === 'GET') {
    const expiresAt = sessionExpiry(request, secure, config.sessionKey)
    return json(200, { authenticated: expiresAt !== null, expiresAt })
  }
  if (request.method === 'DELETE') {
    if (request.body) throw new GatewayError(400, 'Sign out does not take a request body.')
    return json(200, { authenticated: false, expiresAt: null }, { 'Set-Cookie': cookie(secure, '', 0) })
  }

  const { password, ...other } = await readJson(request)
  if (typeof password !== 'string' || !password || password.length > 256 || Object.keys(other).length) {
    throw new GatewayError(422, 'Enter the operator password.')
  }
  const suppliedHash = createHash('sha256').update(password).digest()
  if (!timingSafeEqual(suppliedHash, config.passwordHash)) throw new GatewayError(401, 'Incorrect operator password.')

  const expiresAt = now() + sessionSeconds
  const payload = `${expiresAt}.${randomBytes(16).toString('hex')}`
  const token = `${payload}.${sign(payload, config.sessionKey)}`
  return json(200, { authenticated: true, expiresAt }, { 'Set-Cookie': cookie(secure, token, sessionSeconds) })
}

async function callBackend(config, operation, query, body) {
  const url = `${config.backend}/vault/${operation}${query.size ? `?${query}` : ''}`
  const deadline = AbortSignal.timeout(25000)
  try {
    const response = await fetch(url, {
      method: body === undefined ? 'GET' : 'POST',
      headers: {
        Accept: 'application/json',
        'X-Admin-Key': config.adminKey,
        ...(body === undefined ? {} : { 'Content-Type': 'application/json' }),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: deadline,
      redirect: 'error',
      cache: 'no-store',
    })
    if (response.status === 401 || response.status === 403) {
      return json(502, { detail: 'The Vault backend rejected the gateway credentials.' })
    }
    if (response.headers.get('content-type')?.split(';')[0].trim() !== 'application/json') {
      return json(502, { detail: 'The Vault backend returned an unreadable response.' })
    }
    const data = await response.json()
    if (!data || typeof data !== 'object') return json(502, { detail: 'The Vault backend returned an unreadable response.' })
    return json(response.status, data)
  } catch {
    return deadline.aborted
      ? json(504, { detail: 'The Vault backend timed out. Retry the original operation if submission status is unknown.' })
      : json(502, { detail: 'Could not reach the Vault backend.' })
  }
}

export async function handleVault(request, { env = process.env, local = false } = {}) {
  const url = new URL(request.url)
  const methods = routes.get(url.pathname)
  if (!methods) return json(404, { detail: 'Vault route not found.' })
  if (!methods.includes(request.method)) return json(405, { detail: 'Method not allowed.' }, { Allow: methods.join(', ') })

  const secure = url.protocol === 'https:'
  if (!secure && !(local && url.protocol === 'http:' && loopback(url))) {
    return json(403, { detail: 'Vault access requires HTTPS or local development on localhost.' })
  }
  const origin = request.headers.get('origin')
  if ((origin && origin !== url.origin) || (request.method !== 'GET' && origin !== url.origin)) {
    return json(403, { detail: 'Vault requests must come from the same origin.' })
  }

  const config = settings(env, local)
  if (!config) return json(503, { detail: 'The Vault gateway is missing valid server configuration.' })
  const operation = url.pathname.slice(vaultPrefix.length + 1)
  try {
    const query = queryFor(url, operation)
    if (operation === 'session') return await sessionResponse(request, secure, config)
    if (sessionExpiry(request, secure, config.sessionKey) === null) throw new GatewayError(401, 'Sign in to access the Vault.')

    const body = request.method === 'POST' ? await readJson(request) : undefined
    if (body) validateOperation(operation, body)
    return await callBackend(config, operation, query, body)
  } catch (error) {
    if (error instanceof GatewayError) return json(error.status, { detail: error.message })
    return json(500, { detail: 'Could not process the Vault request.' })
  }
}
