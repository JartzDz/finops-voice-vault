import { lazy, Suspense } from 'react'
import { ChartColumnIncreasing, Cloud, DatabaseZap, Landmark, Layers3, LockKeyhole, PiggyBank, Sparkles, Wallet } from 'lucide-react'
import { money, periodName, tokenAmount } from './format'
import { Badge, PanelHeading, ResourceState, SectionHeading } from './ui'

const DepartmentChart = lazy(() => import('./Charts').then(({ DepartmentChart }) => ({ default: DepartmentChart })))
const ProviderChart = lazy(() => import('./Charts').then(({ ProviderChart }) => ({ default: ProviderChart })))

function ChartLoading() {
  return <div className="empty-state" role="status">Loading chart?</div>
}

export function OverviewHero({ period, onVoice }) {
  return (
    <section id="overview" className="hero" aria-labelledby="overview-title">
      <div className="hero-copy">
        <div className="eyebrow"><ChartColumnIncreasing size={15} /> FINOPS WORKSPACE</div>
        <h1 id="overview-title">Cloud cost overview<span>.</span></h1>
        <p>Track cloud spend, find savings opportunities, and manage your Solana vault from one workspace.</p>
        <button className="button primary hero-action" onClick={onVoice}><Sparkles size={17} /> Ask the assistant</button>
      </div>
      <div className="hero-art" aria-hidden="true">
        <div className="orbit orbit-large" /><div className="orbit orbit-medium" /><div className="orbit orbit-small" />
        <span className="orbit-star star-violet" /><span className="orbit-star star-teal" /><span className="orbit-star star-white" />
        <div className="hero-emblem"><Layers3 size={60} strokeWidth={1.25} /></div>
        <div className="hero-satellite satellite-cloud"><Cloud size={22} /></div>
        <div className="hero-satellite satellite-vault"><LockKeyhole size={19} /></div>
      </div>
      <div className="hero-period"><span /> {periodName(period)} reporting period</div>
    </section>
  )
}

function Metric({ icon: Icon, label, value, note, tone, loading }) {
  return (
    <article className={`panel metric metric-${tone}`} aria-busy={loading}>
      <div className="metric-heading"><span className={`icon-tile ${tone}`}><Icon size={18} /></span><h2>{label}</h2></div>
      {loading ? <div className="skeleton metric-skeleton" aria-label="Loading" /> : <div className="metric-value">{value}</div>}
      <p>{note}</p>
    </article>
  )
}

export function Metrics({ summary, balance, vaultAvailable, authorized }) {
  const data = summary.data
  const vault = balance.data
  const spendNote = data ? `${money(data.total_budget)} monthly budget` : summary.error ? 'Spending data unavailable' : 'Effective cloud costs'
  const savingsNote = data ? `Monthly estimate · ${money(data.estimated_annual_savings)}/yr` : summary.error ? 'Savings data unavailable' : 'Estimated monthly savings'
  const vaultNote = (wallet) => wallet
    ? `${wallet.frozen ? 'Frozen' : 'Active'} · ${vault.token_symbol} on Devnet`
    : vaultAvailable ? authorized ? balance.error ? 'Vault balance unavailable' : 'USDC-Test on Devnet' : 'Operator sign-in required' : 'Vault gateway required'

  return (
    <div className="metric-grid" aria-label="Key metrics">
      <Metric icon={Cloud} label="Cloud spend" tone="violet" value={money(data?.total_cost)} note={spendNote} loading={summary.loading} />
      <Metric icon={PiggyBank} label="Potential savings" tone="green" value={money(data?.estimated_monthly_savings)} note={savingsNote} loading={summary.loading} />
      <Metric icon={Wallet} label="Operating vault" tone="teal" value={tokenAmount(vault?.balance)} note={vaultNote(vault)} loading={balance.loading} />
      <Metric icon={Landmark} label="Savings vault" tone="blue" value={tokenAmount(vault?.savings.balance)} note={vaultNote(vault?.savings)} loading={balance.loading} />
    </div>
  )
}

export function Spending({ departments, costs, onRefresh }) {
  const rows = departments.data?.departments ?? []
  const records = costs.data?.records ?? []
  const hasSpend = rows.length > 0 && (records.length > 0 || rows.some((row) => Number(row.current_spending) !== 0))

  return (
    <section id="spending" className="workspace-section">
      <SectionHeading title="Spend analytics" description="How effective cloud costs are distributed." aside={
        records.length > 0 && records.every((row) => row.is_synthetic) ? <Badge><DatabaseZap size={14} /> Synthetic dataset</Badge> : null
      } />
      <div className="analytics-grid">
        <article className="panel chart-panel">
          <PanelHeading title="Spend by department" description="Effective costs in USD" />
          <ResourceState resource={departments} retry={onRefresh} empty={!hasSpend && 'No department spending for this period.'}>
            <Suspense fallback={<ChartLoading />}><DepartmentChart rows={rows} /></Suspense>
          </ResourceState>
        </article>
        <article className="panel chart-panel">
          <PanelHeading title="Spend by provider" description="Share of cloud spend" />
          <ResourceState resource={costs} retry={onRefresh} empty={!records.length && 'No cloud costs for this period.'}>
            <Suspense fallback={<ChartLoading />}><ProviderChart records={records} total={costs.data?.total_cost} /></Suspense>
          </ResourceState>
        </article>
      </div>
    </section>
  )
}

export function DataHealth({ summary }) {
  if (summary.loading) return <Badge><span className="status-dot" /> Connecting</Badge>
  if (summary.error) return <Badge tone="warning"><span className="status-dot" /> API unavailable</Badge>
  return <Badge tone="green"><span className="status-dot" /> API connected</Badge>
}
