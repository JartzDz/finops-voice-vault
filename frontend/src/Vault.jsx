import { useCallback, useEffect, useRef, useState } from 'react'
import { ArrowLeftRight, ExternalLink, History, LoaderCircle, LockKeyhole, LogIn, LogOut, RefreshCw, Shield, ShieldCheck, UnlockKeyhole, Wallet } from 'lucide-react'
import { api, vaultAvailable } from './api'
import { explorerUrl, readable, shortAddress, solAmount, timestamp, tokenAmount } from './format'
import { Badge, Notice, PanelHeading, ResourceState, SectionHeading } from './ui'
import { useResource } from './useResource'

const PAGE_SIZE = 10
const statusTone = { confirmed: 'green', pending: 'warning', failed: 'danger' }
const storageKey = `finops.vault.pending:${(import.meta.env.VITE_VAULT_GATEWAY_PATH ?? '/api/secure').trim().replace(/\/$/, '')}`
const terminal = (transaction) => ['confirmed', 'failed'].includes(transaction?.status)

function restoreOperation() {
  if (!vaultAvailable) return null
  try {
    const operation = JSON.parse(sessionStorage.getItem(storageKey))
    if (['transfer', 'freeze'].includes(operation?.route) && operation.payload?.idempotency_key && !terminal(operation.transaction)) return operation
  } catch {
    // The current tab can still retry in memory when storage is unavailable.
  }
  return null
}

function rememberOperation(operation) {
  try {
    if (operation && !terminal(operation.transaction)) sessionStorage.setItem(storageKey, JSON.stringify(operation))
    else sessionStorage.removeItem(storageKey)
  } catch {
    // The same payload remains in memory.
  }
}

function ExplorerLink({ transaction }) {
  const url = explorerUrl(transaction)
  return url
    ? <a className="inline-link" href={url} target="_blank" rel="noreferrer">Explorer <ExternalLink size={13} /></a>
    : <span className="muted">—</span>
}

function VaultWallet({ wallet, title, token }) {
  return (
    <div className="wallet-line">
      <div><strong>{title}</strong><code title={wallet.wallet_address}>{shortAddress(wallet.wallet_address)}</code></div>
      <div><strong>{tokenAmount(wallet.balance)} {token}</strong><span>{solAmount(wallet.sol_balance)} SOL</span></div>
      <Badge tone={wallet.frozen ? 'warning' : 'green'}>{wallet.frozen ? 'Frozen' : 'Active'}</Badge>
    </div>
  )
}

function Confirmation({ action, departments, token, onClose, onConfirm }) {
  const dialog = useRef(null)
  const [error, setError] = useState(null)
  const transfer = action === 'transfer'
  const freeze = action === 'freeze'
  const actionLabel = transfer ? 'Confirm transfer' : freeze ? 'Activate Kill Switch' : 'Resume transfers'

  useEffect(() => {
    const element = dialog.current
    element.showModal()
    return () => element.close()
  }, [])

  function submit(event) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const value = String(form.get('value')).trim()
    if (transfer && (!/^\d+(?:\.\d{1,6})?$/.test(value) || !/[1-9]/.test(value))) {
      setError('Enter a positive amount with up to six decimal places.')
      return
    }
    if (!transfer && !value) {
      setError('Enter a reason for the audit history.')
      return
    }
    onConfirm({
      route: transfer ? 'transfer' : 'freeze',
      payload: {
        department_id: form.get('department'),
        confirmed: true,
        idempotency_key: crypto.randomUUID(),
        ...(transfer ? { amount: value } : { freeze, reason: value }),
      },
    })
  }

  return (
    <dialog ref={dialog} className="confirmation-dialog" aria-labelledby="confirmation-title" onCancel={(event) => { event.preventDefault(); onClose() }}>
      <header><h3 id="confirmation-title">{actionLabel}</h3>
        <p>{transfer ? `Move ${token} from the operating vault to the savings vault on Solana Devnet.` : freeze ? `Freeze both ${token} token accounts on Devnet to block token transfers.` : `Thaw both ${token} token accounts on Devnet to permit token transfers again.`}</p>
      </header>
      <form className="form-stack" onSubmit={submit}>
        <label>Department<select name="department" required defaultValue="">
          <option value="" disabled>Select a department</option>
          {departments.map((department) => <option value={department.id} key={department.id}>{department.name}</option>)}
        </select></label>
        {transfer ? <label>Amount ({token})<input name="value" type="text" inputMode="decimal" required maxLength={21} placeholder="0.00" /></label>
          : <label>Reason<textarea name="value" rows="3" required maxLength={1000} placeholder="Record why this action is needed" /></label>}
        {error && <Notice>{error}</Notice>}
        <div className="dialog-actions">
          <button className="button secondary" type="button" onClick={onClose}>Cancel</button>
          <button className={`button ${freeze ? 'danger-button' : 'primary'}`} type="submit">{actionLabel}</button>
        </div>
      </form>
    </dialog>
  )
}

function OperatorAccess({ session, authorized, refreshSession, operationBusy }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  async function changeSession(event) {
    event.preventDefault()
    if (busy) return
    const form = event.currentTarget
    const password = new FormData(form).get('password')
    form.reset()
    setBusy(true)
    setError(null)
    try {
      if (authorized) await api.vaultSignOut()
      else await api.vaultSignIn(password)
      refreshSession()
    } catch (failure) {
      setError(failure.message)
    } finally {
      setBusy(false)
    }
  }

  if (!vaultAvailable) return <Notice tone="info">The Vault gateway is unavailable.</Notice>
  return (
    <article className="panel section-card operator-panel">
      <PanelHeading icon={LockKeyhole} title="Operator access"
        description={authorized ? 'Your Vault session is active' : 'Sign in to view balances and manage Vault operations'}
        aside={authorized ? <Badge tone="green">Signed in</Badge> : null} />
      {session.loading && <p className="form-hint" role="status">Checking Vault session…</p>}
      {session.error && <div className="state-stack"><Notice>{session.error.message}</Notice><button className="button secondary" type="button" onClick={refreshSession}>Retry</button></div>}
      {!session.loading && !session.error && (
        <form className="operator-form" onSubmit={changeSession}>
          {!authorized && <label htmlFor="vault-password">Demo password
            <input name="password" id="vault-password" type="password" autoComplete="current-password" required maxLength={256} disabled={busy} />
          </label>}
          <button className={`button ${authorized ? 'secondary' : 'primary'}`} type="submit" disabled={busy || operationBusy}>
            {busy ? <LoaderCircle size={17} className="spin" /> : authorized ? <LogOut size={17} /> : <LogIn size={17} />}
            {authorized ? 'Sign out' : 'Sign in'}
          </button>
        </form>
      )}
      {error && <Notice>{error}</Notice>}
    </article>
  )
}

function HistoryTable({ resource, departments, token, offset, setOffset, onRefresh, authorized }) {
  const rows = resource.data ?? []
  const names = new Map(departments.map((row) => [row.id, row.name]))
  return (
    <article className="panel section-card history-panel">
      <PanelHeading icon={History} tone="blue" title="Transaction history" description="Transfers and Kill Switch activity on Devnet"
        aside={authorized && <button className="button secondary icon-button" type="button" onClick={onRefresh} disabled={resource.loading} aria-label="Refresh transaction history"><RefreshCw size={16} /></button>} />
      {authorized ? (
        <>
          <ResourceState resource={resource} retry={onRefresh} empty={!rows.length && 'No transactions on this page.'}>
            <div className="table-scroll" tabIndex={0} role="region" aria-label="Vault transactions">
              <table><thead><tr><th scope="col">Action</th><th scope="col">Department</th><th scope="col">Amount</th><th scope="col">Status</th><th scope="col">Submitted</th><th scope="col">Transaction</th></tr></thead>
                <tbody>{rows.map((row) => (
                  <tr key={row.id}>
                    <td>{readable(row.action)}</td><td>{names.get(row.department_id) ?? shortAddress(row.department_id)}</td>
                    <td>{row.amount != null && ['transfer', 'deposit'].includes(row.action) ? `${tokenAmount(row.amount)} ${token}` : '—'}</td>
                    <td><Badge tone={statusTone[row.status]}>{readable(row.status)}</Badge>{row.error_message && <small className="table-note">{row.error_message}</small>}{row.confirmed_at && <small className="table-note">{timestamp(row.confirmed_at)}</small>}</td>
                    <td>{timestamp(row.created_at)}</td><td><ExplorerLink transaction={row} /></td>
                  </tr>
                ))}</tbody>
              </table>
            </div>
          </ResourceState>
          {(offset > 0 || rows.length > PAGE_SIZE) && (
            <div className="pagination">
              <button className="button secondary" type="button" disabled={offset === 0 || resource.loading} onClick={() => setOffset(offset - PAGE_SIZE)}>Previous</button>
              <span>Page {offset / PAGE_SIZE + 1}</span>
              <button className="button secondary" type="button" disabled={rows.length <= PAGE_SIZE || resource.loading} onClick={() => setOffset(offset + PAGE_SIZE)}>Next</button>
            </div>
          )}
        </>
      ) : <div className="empty-state compact">Sign in to view transaction history.</div>}
    </article>
  )
}

export default function Vault({ balance, departments, revision, refreshBalance, session, authorized, refreshSession }) {
  const [offset, setOffset] = useState(0)
  const [historyRevision, setHistoryRevision] = useState(0)
  const [action, setAction] = useState(null)
  const [operation, setOperation] = useState(() => authorized ? restoreOperation() : null)
  const [busy, setBusy] = useState(false)
  const [operationError, setOperationError] = useState(null)
  const operationInFlight = useRef(false)
  const loadHistory = useCallback(async (signal) => {
    return api.vaultHistory({ limit: PAGE_SIZE + 1, offset }, signal)
  }, [offset])
  const history = useResource(authorized ? loadHistory : null, `${revision}:${historyRevision}`, 15000)
  const historyRows = history.data?.slice(0, PAGE_SIZE)
  const transactionId = operation?.transaction?.id
  const operationDepartment = operation?.payload.department_id
  const waitingForFinality = operation?.transaction?.status === 'pending'

  const reconcile = useCallback(async (signal) => {
    const rows = await api.vaultHistory({ department_id: operationDepartment, limit: 100 }, signal)
    const transaction = rows.find((row) => row.id === transactionId)
    if (terminal(transaction) && !signal.aborted) {
      setOperation((current) => current?.transaction?.id === transaction.id ? { ...current, transaction } : current)
      setOperationError(null)
      refreshBalance()
    }
    return transaction
  }, [operationDepartment, refreshBalance, transactionId])
  const reconciliation = useResource(authorized && waitingForFinality ? reconcile : null, revision, 8000)

  useEffect(() => {
    if (authorized) rememberOperation(operation)
  }, [authorized, operation])

  async function sendOperation(next, retrying = false) {
    if (!authorized || operationInFlight.current) return
    operationInFlight.current = true
    setAction(null)
    setOperationError(null)
    setBusy(true)
    setOperation(next)
    rememberOperation(next)
    try {
      const transaction = await api.vaultOperation(next.route, next.payload)
      setOperation((current) => current?.payload.idempotency_key === next.payload.idempotency_key &&
        terminal(current.transaction) ? current : { ...next, transaction })
      setOffset(0)
      setHistoryRevision((value) => value + 1)
      refreshBalance()
    } catch (failure) {
      setOperationError(failure.message)
      if ((!retrying && failure.status >= 400 && failure.status < 500 && failure.status !== 408 && failure.status !== 429)
        || (retrying && !next.transaction && [400, 409, 422].includes(failure.status))) setOperation(null)
    } finally {
      operationInFlight.current = false
      setBusy(false)
    }
  }

  const vault = balance.data
  const frozen = vault?.frozen || vault?.savings.frozen
  const frozenBoth = vault?.frozen && vault?.savings.frozen
  const token = vault?.token_symbol ?? 'USDC-Test'
  const unresolved = operation && !terminal(operation.transaction)
  const canOperate = authorized && vault && !balance.error && departments.length > 0 && !unresolved && !busy && window.isSecureContext
  const pendingInHistory = historyRows?.some((row) => row.status === 'pending')

  return (
    <section id="vault" className="workspace-section">
      <SectionHeading title="Solana Vault" description="Manage test-token reserves and review on-chain activity." aside={<Badge tone="teal"><span className="status-dot" /> Solana Devnet</Badge>} />
      <OperatorAccess session={session} authorized={authorized} refreshSession={refreshSession} operationBusy={busy} />
      <div className="vault-grid">
        <article className="panel section-card">
          <PanelHeading icon={Wallet} tone="teal" title="Vault balances" description={`${token} and network balances`}
            aside={authorized && <button type="button" className="button secondary icon-button" aria-label="Refresh vault balances" onClick={refreshBalance} disabled={balance.loading}><RefreshCw size={16} /></button>} />
          {authorized ? (
            <ResourceState resource={balance} retry={refreshBalance}>
              {vault && <div className="wallet-list">
                <VaultWallet title="Operating vault" wallet={vault} token={token} />
                <VaultWallet title="Savings vault" wallet={vault.savings} token={token} />
              </div>}
            </ResourceState>
          ) : <div className="empty-state compact"><LockKeyhole size={19} /> Sign in to view balances.</div>}
        </article>
        <article className="panel section-card">
          <PanelHeading icon={Shield} tone="violet" title="Vault controls" description="Authorize transfers or change the freeze state" />
          <div className="vault-controls">
            <button className="button primary" type="button" disabled={!canOperate || frozen} onClick={() => setAction('transfer')}><ArrowLeftRight size={17} /> Transfer {token}</button>
            {(!frozenBoth || !vault) && <button className="button danger-button" type="button" disabled={!canOperate} onClick={() => setAction('freeze')}><Shield size={17} /> Activate Kill Switch</button>}
            {frozen && <button className="button secondary" type="button" disabled={!canOperate} onClick={() => setAction('unfreeze')}><UnlockKeyhole size={17} /> Resume transfers</button>}
          </div>
          <p className="form-hint">The Kill Switch freezes both {token} accounts on Devnet.</p>
          {vault && !departments.length && <p className="form-hint">A department is required for the audit record.</p>}
          {vaultAvailable && !window.isSecureContext && <Notice tone="warning">Vault actions require HTTPS or localhost.</Notice>}
          {operationError && <Notice>{operationError}</Notice>}
          {operation && (
            <div className="operation-result" aria-live="polite">
              {busy ? <span><LoaderCircle size={16} className="spin" /> Submitting operation…</span> : (
                <>
                  {operation.transaction ? <div className="operation-status">
                    <Badge tone={statusTone[operation.transaction.status]}>{readable(operation.transaction.status)}</Badge>
                    <strong>{readable(operation.transaction.action)}</strong>
                    <ExplorerLink transaction={operation.transaction} />
                  </div> : <p>Submission status is unknown. Retry the original request to recover its status.</p>}
                  {waitingForFinality && <p>{reconciliation.error ? 'Could not refresh finality. Check Explorer or retry the original request.' : 'Waiting for Solana Devnet finality.'}</p>}
                  {operation.transaction?.error_message && <p>{operation.transaction.error_message}</p>}
                  {unresolved && <button className="button secondary" type="button" onClick={() => sendOperation(operation, true)}><RefreshCw size={15} /> Retry original request</button>}
                </>
              )}
            </div>
          )}
          {!operation && pendingInHistory && <p className="form-hint"><ShieldCheck size={15} /> Pending transactions refresh automatically in the history.</p>}
        </article>
      </div>
      <HistoryTable resource={history} departments={departments} token={token} offset={offset} setOffset={setOffset}
        onRefresh={() => setHistoryRevision((value) => value + 1)} authorized={authorized} />
      {action && <Confirmation action={action} departments={departments} token={token} onClose={() => setAction(null)} onConfirm={sendOperation} />}
    </section>
  )
}
