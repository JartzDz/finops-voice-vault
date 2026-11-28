import { useCallback, useEffect, useRef, useState } from 'react'
import { AudioLines, CalendarDays, ChartNoAxesColumnIncreasing, ChevronDown, Gauge, Layers3, Lightbulb, Menu, RefreshCw, Shield, Tags, X } from 'lucide-react'
import { api, vaultAvailable, vaultSessionExpired } from './api'
import { DataHealth, Metrics, OverviewHero, Spending } from './Dashboard'
import { periodName } from './format'
import Optimization from './Optimization'
import Pricing from './Pricing'
import { Notice } from './ui'
import { useResource } from './useResource'
import Vault from './Vault'
import Voice from './Voice'

const defaultPeriod = { year: 2026, month: 11 }
const navigation = [
  { id: 'overview', label: 'Overview', icon: Gauge },
  { id: 'spending', label: 'Spend analytics', icon: ChartNoAxesColumnIncreasing },
  { id: 'optimization', label: 'Optimization', icon: Lightbulb },
  { id: 'assistant', label: 'Voice assistant', icon: AudioLines },
  { id: 'pricing', label: 'Cloud pricing', icon: Tags },
  { id: 'vault', label: 'Solana Vault', icon: Shield },
]
const monthLabel = new Intl.DateTimeFormat('en-US', { month: 'long', timeZone: 'UTC' })
const months = Array.from({ length: 12 }, (_, index) => monthLabel.format(Date.UTC(2026, index, 1)))

function currentSection() {
  const hash = window.location.hash.slice(1)
  return navigation.some(({ id }) => id === hash) ? hash : 'overview'
}

function Sidebar({ open, section, onNavigate, onClose, closeButton }) {
  return (
    <aside className={`sidebar${open ? ' sidebar-open' : ''}`} id="workspace-navigation">
      <div className="sidebar-brand">
        <a href="#overview" className="brand" onClick={onNavigate}>
          <span className="brand-mark"><Layers3 size={23} strokeWidth={1.8} /></span>
          <span><strong>FinOps Voice</strong><small>VAULT</small></span>
        </a>
        <button ref={closeButton} className="button secondary icon-button mobile-close" type="button" onClick={onClose} aria-label="Close navigation"><X size={20} /></button>
      </div>
      <nav aria-label="Workspace">
        {navigation.map(({ id, label, icon: Icon }) => (
          <a key={id} href={`#${id}`} aria-current={section === id ? 'location' : undefined} onClick={onNavigate}>
            <Icon size={19} strokeWidth={1.8} /><span>{label}</span>
          </a>
        ))}
      </nav>
      <div className="sidebar-footer">
        <span className="icon-tile teal"><Shield size={16} /></span>
        <div><strong>Solana Devnet</strong><small>Dev3pack demo workspace</small></div>
      </div>
    </aside>
  )
}

function PeriodPicker({ period, onChange }) {
  const picker = useRef(null)

  return (
    <details ref={picker} className="period-picker" onKeyDown={(event) => {
      if (event.key === 'Escape' && picker.current.open) {
        picker.current.open = false
        picker.current.querySelector('summary').focus()
      }
    }}>
      <summary className="button secondary"><CalendarDays size={17} /><span>{periodName(period)}</span><ChevronDown size={15} className="period-chevron" /></summary>
      <form key={`${period.year}-${period.month}`} className="period-popover form-stack" onSubmit={(event) => {
        event.preventDefault()
        const form = new FormData(event.currentTarget)
        onChange({ year: Number(form.get('year')), month: Number(form.get('month')) })
        picker.current.open = false
        picker.current.querySelector('summary').focus()
      }}>
        <label>Month<select name="month" defaultValue={period.month}>{months.map((month, index) => <option key={month} value={index + 1}>{month}</option>)}</select></label>
        <label>Year<input name="year" type="number" min="2000" max="2100" required defaultValue={period.year} /></label>
        <button className="button primary" type="submit">Apply period</button>
      </form>
    </details>
  )
}

export default function App() {
  const [period, setPeriod] = useState(defaultPeriod)
  const [revision, setRevision] = useState(0)
  const [balanceRevision, setBalanceRevision] = useState(0)
  const [sessionRevision, setSessionRevision] = useState(0)
  const [section, setSection] = useState(currentSection)
  const [menuOpen, setMenuOpen] = useState(false)
  const menuButton = useRef(null)
  const closeButton = useRef(null)

  const loadSummary = useCallback((signal) => api.dashboard(period, signal), [period])
  const loadDepartments = useCallback((signal) => api.departments(period, signal), [period])
  const loadCosts = useCallback((signal) => api.costs(period, signal), [period])
  const loadRecommendations = useCallback((signal) => api.recommendations(period, signal), [period])
  const summary = useResource(loadSummary, revision)
  const departments = useResource(loadDepartments, revision)
  const costs = useResource(loadCosts, revision)
  const recommendations = useResource(loadRecommendations, revision)
  const session = useResource(vaultAvailable ? api.vaultSession : null, sessionRevision, 30000)
  const authorized = !session.error && session.data?.authenticated === true
  const balance = useResource(authorized ? api.vaultBalance : null, `${sessionRevision}:${revision}:${balanceRevision}`)
  const refreshBalance = useCallback(() => setBalanceRevision((value) => value + 1), [])
  const refreshSession = useCallback(() => setSessionRevision((value) => value + 1), [])
  const onRefresh = () => setRevision((value) => value + 1)
  const loading = [summary, departments, costs, recommendations].some((resource) => resource.loading)
  const periodKey = `${period.year}-${period.month}`

  useEffect(() => {
    window.addEventListener(vaultSessionExpired, refreshSession)
    return () => window.removeEventListener(vaultSessionExpired, refreshSession)
  }, [refreshSession])

  const expiresAt = session.data?.expiresAt
  useEffect(() => {
    if (!authorized || !expiresAt) return
    const timer = window.setTimeout(refreshSession, Math.max(0, expiresAt * 1000 - Date.now()) + 1000)
    return () => window.clearTimeout(timer)
  }, [authorized, expiresAt, refreshSession])

  useEffect(() => {
    const onHashChange = () => setSection(currentSection())
    window.addEventListener('hashchange', onHashChange)
    return () => window.removeEventListener('hashchange', onHashChange)
  }, [])

  const closeMenu = useCallback(() => {
    setMenuOpen(false)
    window.requestAnimationFrame(() => menuButton.current?.focus())
  }, [])

  useEffect(() => {
    if (!menuOpen) return
    closeButton.current?.focus()
    const onKeyDown = (event) => { if (event.key === 'Escape') closeMenu() }
    const desktop = window.matchMedia('(min-width: 901px)')
    const onResize = (event) => { if (event.matches) setMenuOpen(false) }
    window.addEventListener('keydown', onKeyDown)
    desktop.addEventListener('change', onResize)
    return () => {
      window.removeEventListener('keydown', onKeyDown)
      desktop.removeEventListener('change', onResize)
    }
  }, [menuOpen, closeMenu])

  function openAssistant() {
    window.location.hash = 'assistant'
    document.getElementById('assistant')?.scrollIntoView({ block: 'start' })
    document.getElementById('voice-input')?.focus({ preventScroll: true })
  }

  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">Skip to content</a>
      {menuOpen && <button className="nav-backdrop" tabIndex={-1} type="button" aria-label="Close navigation" onClick={closeMenu} />}
      <Sidebar open={menuOpen} section={section} onNavigate={() => setMenuOpen(false)} onClose={closeMenu} closeButton={closeButton} />
      <div className="app-body" inert={menuOpen || undefined}>
        <header className="topbar">
          <div className="topbar-inner">
            <div className="topbar-location">
              <button ref={menuButton} className="button secondary icon-button mobile-menu" type="button" onClick={() => setMenuOpen(true)} aria-expanded={menuOpen} aria-controls="workspace-navigation" aria-label="Open navigation"><Menu size={21} /></button>
              <span className="breadcrumb"><span>Workspace</span><i>/</i><strong>{navigation.find(({ id }) => section === id)?.label}</strong></span>
            </div>
            <div className="topbar-actions">
              <div className="topbar-health"><DataHealth summary={summary} /></div>
              <PeriodPicker period={period} onChange={(next) => { if (next.year !== period.year || next.month !== period.month) setPeriod(next) }} />
              <button className="button secondary icon-button" type="button" disabled={loading} onClick={onRefresh} aria-label="Refresh dashboard"><RefreshCw size={17} className={loading ? 'spin' : ''} /></button>
            </div>
          </div>
        </header>
        <main className="workspace" id="main-content" tabIndex={-1}>
          <OverviewHero period={period} onVoice={openAssistant} />
          {summary.error && <Notice>Cloud summary unavailable. {summary.error.message} <button className="text-button" type="button" onClick={onRefresh}>Retry</button></Notice>}
          <Metrics summary={summary} balance={balance} vaultAvailable={vaultAvailable} authorized={authorized} />
          <div className="insights-layout">
            <Spending departments={departments} costs={costs} onRefresh={onRefresh} />
            <Voice key={periodKey} period={period} />
          </div>
          <Optimization key={periodKey} period={period} departments={departments.data?.departments ?? []} recommendations={recommendations} onRefresh={onRefresh} />
          <Pricing />
          <Vault key={authorized ? 'authorized' : 'locked'} session={session} authorized={authorized} refreshSession={refreshSession}
            balance={balance} departments={departments.data?.departments ?? []} revision={revision} refreshBalance={refreshBalance} />
        </main>
      </div>
    </div>
  )
}
