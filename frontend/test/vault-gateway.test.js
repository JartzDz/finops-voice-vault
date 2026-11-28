import assert from 'node:assert/strict'
import { createServer } from 'node:http'
import { after, before, test } from 'node:test'
import { createServer as createViteServer } from 'vite'
import deployedSession from '../api/secure/vault/session.js'
import deployedBalance from '../api/secure/vault/balance.js'
import { handleVault, vaultPrefix } from '../server/vault-gateway.js'

const adminKey = 'isolated-test-backend-key'
const password = 'isolated-demo-test-password'
const secret = 'a5'.repeat(32)
const origin = 'http://localhost:5173'
const secureOrigin = 'https://demo-vault.example'
const departmentId = '11111111-1111-4111-8111-111111111111'
const idempotencyKey = '22222222-2222-4222-8222-222222222222'
const transfer = { department_id: departmentId, idempotency_key: idempotencyKey, confirmed: true, amount: '0.000001' }
const freeze = { department_id: departmentId, idempotency_key: idempotencyKey, confirmed: true, freeze: false, reason: 'Fixture test' }
const calls = []
let env
let upstream

before(async () => {
  upstream = createServer(async (request, response) => {
    const chunks = []
    for await (const chunk of request) chunks.push(chunk)
    const raw = Buffer.concat(chunks).toString()
    const body = raw ? JSON.parse(raw) : undefined
    calls.push({ method: request.method, url: request.url, headers: request.headers, body })
    const path = new URL(request.url, 'http://localhost').pathname
    const send = (status, payload) => response.writeHead(status, { 'Content-Type': 'application/json' }).end(JSON.stringify(payload))
    if (path.includes('/redirect/')) return response.writeHead(307, { Location: '/destination' }).end()
    if (path.includes('/denied/')) return send(403, { detail: 'Fixture credentials rejected' })
    if (path.endsWith('/balance')) return send(200, { network: 'devnet', savings: { balance: '0' } })
    if (path.endsWith('/transactions')) return send(200, [{ status: 'confirmed' }])
    if (path.endsWith('/transfer')) return send(202, { status: 'pending', id: idempotencyKey })
    if (path.endsWith('/freeze')) return send(200, { status: 'confirmed', frozen: body.freeze })
    send(404, { detail: 'Unexpected fixture path' })
  })
  await new Promise((resolve, reject) => upstream.once('error', reject).listen(0, '127.0.0.1', resolve))
  env = {
    ADMIN_API_KEY: adminKey,
    VAULT_DEMO_PASSWORD: password,
    VAULT_SESSION_SECRET: secret,
    VAULT_BACKEND_URL: `http://127.0.0.1:${upstream.address().port}/api/v1`,
  }
})

after(async () => {
  if (upstream) await new Promise((resolve) => upstream.close(resolve))
})

function request(path, { method = 'GET', body, cookie, from, site = origin, headers = {} } = {}) {
  return new Request(`${site}${vaultPrefix}/${path}`, {
    method,
    headers: {
      ...(from ? { Origin: from } : {}),
      ...(cookie ? { Cookie: cookie } : {}),
      ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}),
      ...headers,
    },
    body: body === undefined ? undefined : typeof body === 'string' ? body : JSON.stringify(body),
  })
}

const gateway = (path, options) => handleVault(request(path, options), { env, local: true })

async function signIn() {
  const response = await gateway('session', { method: 'POST', body: { password }, from: origin })
  assert.equal(response.status, 200)
  return response.headers.get('set-cookie').split(';')[0]
}

test('Vault validates configuration and rejects unauthenticated requests and out-of-scope routes', async () => {
  const start = calls.length
  assert.equal((await handleVault(request('session'), { env: {}, local: true })).status, 503)
  assert.equal((await gateway('session')).status, 200)
  assert.deepEqual(await (await gateway('session')).json(), { authenticated: false, expiresAt: null })
  assert.equal((await gateway('balance')).status, 401)
  assert.equal((await gateway('transfer', { method: 'POST', body: transfer, from: origin })).status, 401)
  assert.equal((await gateway('freeze', { method: 'POST', body: freeze, from: origin })).status, 401)
  assert.equal((await gateway('balance', { method: 'POST', body: {}, from: origin })).status, 405)
  assert.equal((await gateway('analyze')).status, 404)
  assert.equal(calls.length, start)
})

test('login enforces origin and password, uses a signed expiring cookie and supports logout', async (t) => {
  const start = calls.length
  assert.equal((await gateway('session', { method: 'POST', body: { password } })).status, 403)
  assert.equal((await gateway('session', { method: 'POST', body: { password }, from: 'http://example.test' })).status, 403)
  assert.equal((await gateway('session', { method: 'POST', body: { password: 'wrong' }, from: origin })).status, 401)
  const session = await gateway('session', { method: 'POST', body: { password }, from: origin })
  const setCookie = session.headers.get('set-cookie')
  assert.match(setCookie, /HttpOnly; SameSite=Strict; Max-Age=1800/)
  assert.doesNotMatch(setCookie, /; Secure/)
  assert.equal(session.headers.get('cache-control'), 'private, no-store')
  const cookie = setCookie.split(';')[0]
  const result = await session.json()
  assert.equal(result.authenticated, true)
  assert.equal((await gateway('balance', { cookie: cookie.replace(/.$/, (character) => character === 'A' ? 'B' : 'A') })).status, 401)
  assert.equal((await gateway('balance', { cookie: `${cookie}; ${cookie}` })).status, 401)
  assert.equal((await gateway('session', { method: 'DELETE', cookie })).status, 403)
  const logout = await gateway('session', { method: 'DELETE', cookie, from: origin })
  assert.match(logout.headers.get('set-cookie'), /Max-Age=0/)
  assert.deepEqual(await logout.json(), { authenticated: false, expiresAt: null })

  t.mock.method(Date, 'now', () => result.expiresAt * 1000)
  assert.equal((await gateway('balance', { cookie })).status, 401)
  assert.equal(calls.length, start)
})

test('authenticated reads send only allowed paths, parameters and server credentials', async () => {
  const cookie = await signIn()
  const start = calls.length
  const balance = await gateway('balance', { cookie, headers: { 'X-Admin-Key': 'browser-placeholder' } })
  assert.equal(balance.status, 200)
  assert.equal((await balance.json()).network, 'devnet')
  const query = `department_id=${departmentId}&limit=10&offset=0`
  const history = await gateway(`transactions?${query}`, { cookie })
  assert.equal(history.status, 200)
  assert.equal((await history.json())[0].status, 'confirmed')
  assert.equal(calls[start].headers['x-admin-key'], adminKey)
  assert.equal(calls[start].headers.cookie, undefined)
  assert.equal(calls[start + 1].url, `/api/v1/vault/transactions?${query}`)
  for (const path of ['balance?limit=1', 'transactions?limit=0', 'transactions?limit=101',
    'transactions?limit=10&limit=11', 'transactions?offset=-1', 'transactions?offset=9007199254740993',
    'transactions?department_id=invalid', 'transactions?url=other', 'freeze?path=elsewhere']) {
    if (path.startsWith('freeze')) {
      assert.equal((await gateway(path, { method: 'POST', from: origin, cookie, body: freeze })).status, 422)
    } else {
      assert.equal((await gateway(path, { cookie })).status, 422)
    }
  }
  assert.equal(calls.length, start + 2)
})

test('confirmed operations retain exact payloads and idempotency across retries', async () => {
  const cookie = await signIn()
  const options = { method: 'POST', from: origin, cookie }
  const start = calls.length
  for (const body of [{ ...transfer, confirmed: false }, { ...transfer, amount: 1 },
    { ...transfer, amount: '0.0000001' }, { ...transfer, amount: '18446744073709.551616' },
    { ...transfer, idempotency_key: 'bad' }, { ...transfer, wallet: 'bad' }]) {
    assert.equal((await gateway('transfer', { ...options, body })).status, 422)
  }
  assert.equal((await gateway('freeze', { ...options, body: { ...freeze, freeze: 'false' } })).status, 422)
  assert.equal((await gateway('freeze', { ...options, body: { ...freeze, reason: '  ' } })).status, 422)
  assert.equal((await gateway('freeze', { ...options, from: 'http://example.test', body: freeze })).status, 403)
  assert.equal((await gateway('transfer', { ...options, body: '[]' })).status, 400)
  assert.equal((await gateway('transfer', { ...options, body: '{' })).status, 400)
  assert.equal((await gateway('transfer', { ...options, body: transfer, headers: { 'Content-Type': 'text/plain' } })).status, 415)
  assert.equal((await gateway('transfer', { ...options, body: { ...transfer, amount: '0'.repeat(17000) } })).status, 413)
  assert.equal(calls.length, start)

  for (let attempt = 0; attempt < 2; attempt++) {
    const response = await gateway('transfer', { ...options, body: transfer })
    assert.equal(response.status, 202)
    assert.equal((await response.json()).status, 'pending')
  }
  const freezeBodies = [{ ...freeze, freeze: true }, freeze]
  for (const body of freezeBodies) {
    const freezeResponse = await gateway('freeze', { ...options, body })
    assert.equal(freezeResponse.status, 200)
    assert.equal((await freezeResponse.json()).frozen, body.freeze)
  }
  assert.deepEqual(calls.slice(start).map(({ body }) => body), [transfer, transfer, ...freezeBodies])
})

test('backend redirects are rejected and backend auth failures are distinct from an expired session', async () => {
  const cookie = await signIn()
  const start = calls.length
  const redirect = await handleVault(request('balance', { cookie }), { local: true, env: { ...env, VAULT_BACKEND_URL: env.VAULT_BACKEND_URL.replace('/api/v1', '/redirect/api/v1') } })
  const denied = await handleVault(request('balance', { cookie }), { local: true, env: { ...env, VAULT_BACKEND_URL: env.VAULT_BACKEND_URL.replace('/api/v1', '/denied/api/v1') } })
  assert.equal(redirect.status, 502)
  assert.equal(denied.status, 502)
  assert.match((await denied.json()).detail, /gateway credentials/)
  assert.equal(calls.length, start + 2)
})

test('the Vercel entry points use a Secure host-only cookie and HTTPS', async (t) => {
  const deployedEnv = { ...env, VAULT_BACKEND_URL: 'https://vault-backend.example/api/v1' }
  const previous = Object.fromEntries(Object.keys(deployedEnv).map((key) => [key, process.env[key]]))
  Object.assign(process.env, deployedEnv)
  t.after(() => {
    for (const [key, value] of Object.entries(previous)) {
      if (value === undefined) delete process.env[key]
      else process.env[key] = value
    }
  })
  assert.equal((await deployedSession.fetch(request('session'))).status, 403)
  assert.equal((await deployedBalance.fetch(request('balance', { site: secureOrigin }))).status, 401)
  const response = await deployedSession.fetch(request('session', { method: 'POST', body: { password }, from: secureOrigin, site: secureOrigin }))
  assert.equal(response.status, 200)
  const cookie = response.headers.get('set-cookie')
  assert.match(cookie, /^__Host-finops-vault=.+; Path=\/; HttpOnly; SameSite=Strict; Max-Age=1800; Secure$/)
  assert.equal((await (await deployedSession.fetch(request('session', { cookie: cookie.split(';')[0], site: secureOrigin }))).json()).authenticated, true)
})

test('Vite serves the same gateway locally and keeps server modules private', async (t) => {
  const previous = Object.fromEntries(Object.keys(env).map((key) => [key, process.env[key]]))
  Object.assign(process.env, env)
  t.after(() => {
    for (const [key, value] of Object.entries(previous)) {
      if (value === undefined) delete process.env[key]
      else process.env[key] = value
    }
  })
  const vite = await createViteServer({ server: { host: '127.0.0.1', port: 0, ws: false }, logLevel: 'silent' })
  t.after(() => vite.close())
  await vite.listen()
  const site = `http://127.0.0.1:${vite.httpServer.address().port}`
  const login = await fetch(request('session', { method: 'POST', body: { password }, site, from: site }))
  assert.equal(login.status, 200)
  const cookie = login.headers.get('set-cookie').split(';')[0]
  assert.equal((await fetch(request('balance', { site, cookie }))).status, 200)
  assert.equal((await fetch(`${site}/server/vault-gateway.js`)).status, 403)
})
