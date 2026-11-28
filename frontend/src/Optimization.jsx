import { useEffect, useRef, useState } from 'react'
import { Calculator, CircleAlert, Cpu, HardDrive, Lightbulb, LoaderCircle } from 'lucide-react'
import { api } from './api'
import { money, readable } from './format'
import { Badge, Notice, PanelHeading, ResourceState, SectionHeading } from './ui'

const kinds = {
  underutilized_compute: { label: 'Rightsize compute', icon: Cpu, tone: 'violet' },
  orphan_resource: { label: 'Review unattached storage', icon: HardDrive, tone: 'teal' },
  cost_anomaly: { label: 'Investigate cost anomaly', icon: CircleAlert, tone: 'warning' },
  budget_exceeded: { label: 'Review budget overrun', icon: CircleAlert, tone: 'warning' },
}

const eligible = (item) => ['orphan_resource', 'underutilized_compute'].includes(item.recommendation_type)
  && ['pending', 'approved'].includes(item.status)
const severityTone = { high: 'danger', medium: 'warning', low: 'muted' }

function Recommendations({ resource, departments, onSelect, onRefresh }) {
  const [eligibleOnly, setEligibleOnly] = useState(false)
  const [showAll, setShowAll] = useState(false)
  const departmentNames = new Map(departments.map((department) => [department.id, department.name]))
  const items = (resource.data?.recommendations ?? []).filter((item) => !eligibleOnly || eligible(item))
    .sort((a, b) => Number(b.estimated_monthly_savings) - Number(a.estimated_monthly_savings))

  return (
    <article className="panel section-card">
      <PanelHeading icon={Lightbulb} tone="green" title="Recommendations" description="Prioritized by estimated monthly savings" />
      <div className="filter-row">
        <div className="segmented" aria-label="Recommendation filter">
          <button type="button" aria-pressed={!eligibleOnly} onClick={() => setEligibleOnly(false)}>All</button>
          <button type="button" aria-pressed={eligibleOnly} onClick={() => setEligibleOnly(true)}>Simulatable</button>
        </div>
        {resource.data && <span className="muted">{items.length} {items.length === 1 ? 'finding' : 'findings'}</span>}
      </div>
      <ResourceState resource={resource} retry={onRefresh} empty={!items.length && 'No matching recommendations for this period.'}>
        <ul className="recommendation-list">
          {items.slice(0, showAll ? undefined : 4).map((item) => {
            const { icon: Icon, label, tone } = kinds[item.recommendation_type] ?? { icon: Lightbulb, label: readable(item.recommendation_type) }
            return (
              <li className="recommendation" key={item.id}>
                <span className={`icon-tile ${tone ?? 'violet'}`}><Icon size={17} /></span>
                <div className="recommendation-main">
                  <div className="recommendation-title"><h4>{label}</h4><Badge tone={severityTone[item.severity]}>{readable(item.severity)}</Badge></div>
                  <p>{item.description}</p>
                  <div className="recommendation-meta">
                    {departmentNames.get(item.department_id) && <span>{departmentNames.get(item.department_id)}</span>}
                    <span>{readable(item.status)}</span>
                  </div>
                </div>
                <div className="recommendation-outcome">
                  {Number(item.estimated_monthly_savings) > 0 && <strong>{money(item.estimated_monthly_savings)}<small>/mo</small></strong>}
                  {eligible(item) && <button className="text-button" type="button" onClick={() => onSelect(item)}>Simulate</button>}
                </div>
              </li>
            )
          })}
        </ul>
        {items.length > 4 && <button type="button" className="button secondary list-toggle" onClick={() => setShowAll(!showAll)}>{showAll ? 'Show fewer' : `Show all ${items.length} findings`}</button>}
      </ResourceState>
    </article>
  )
}

function SavingsResults({ result }) {
  return (
    <div className="simulation-result" aria-live="polite">
      <div className="saving-highlight"><span>Projected savings over {result.projection_months} {result.projection_months === 1 ? 'month' : 'months'}</span><strong>{money(result.projected_total_savings)}</strong></div>
      <dl className="key-values">
        <div><dt>Current monthly spend</dt><dd>{money(result.current_total_cost)}</dd></div>
        <div><dt>Projected monthly spend</dt><dd>{money(result.projected_total_cost)}</dd></div>
        <div><dt>Monthly savings</dt><dd className="green-text">{money(result.estimated_monthly_savings)}</dd></div>
        <div><dt>Recommendations included</dt><dd>{result.selected_recommendations}</dd></div>
      </dl>
      {result.departments.length > 0 && (
        <details className="data-details">
          <summary>Projected spend by department</summary>
          <ul className="chart-values">{result.departments.map((department) => (
            <li key={department.department_id}><span>{department.department_name}</span><strong>{money(department.projected_spending)}</strong></li>
          ))}</ul>
        </details>
      )}
      <p className="form-hint">{result.disclaimer}</p>
    </div>
  )
}

export default function Optimization({ period, departments, recommendations, onRefresh }) {
  const [selection, setSelection] = useState(null)
  const [department, setDepartment] = useState('')
  const [horizon, setHorizon] = useState(12)
  const [strategy, setStrategy] = useState('')
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const request = useRef(null)
  const simulatePanel = useRef(null)

  useEffect(() => () => request.current?.abort(), [])

  function clearResult() {
    setResult(null)
    setError(null)
  }

  function selectRecommendation(item) {
    if (busy) return
    setSelection(item)
    setDepartment(item.department_id)
    setStrategy(item.recommendation_type)
    clearResult()
    simulatePanel.current?.focus({ preventScroll: true })
    simulatePanel.current?.scrollIntoView({ block: 'nearest' })
  }

  async function handleSubmit(event) {
    event.preventDefault()
    if (busy) return
    const controller = new AbortController()
    request.current = controller
    setBusy(true)
    clearResult()
    try {
      setResult(await api.simulate({
        ...period,
        projection_months: Number(horizon),
        ...(department ? { department_id: department } : {}),
        ...(strategy ? { recommendation_types: [strategy] } : {}),
        ...(selection ? { recommendation_ids: [selection.id] } : {}),
      }, controller.signal))
    } catch (failure) {
      if (!controller.signal.aborted) setError(failure.message)
    } finally {
      if (!controller.signal.aborted) setBusy(false)
    }
  }

  return (
    <section id="optimization" className="workspace-section">
      <SectionHeading title="Optimization" description="Review cost findings and model their impact before making changes." />
      <div className="detail-grid">
        <Recommendations resource={recommendations} departments={departments} onSelect={selectRecommendation} onRefresh={onRefresh} />
        <article ref={simulatePanel} tabIndex={-1} id="simulation" className="panel section-card simulator">
          <PanelHeading icon={Calculator} title="Savings simulator" description="Estimate future spend for a scenario" />
          <form onSubmit={handleSubmit}>
            <fieldset className="form-stack" disabled={busy}>
              {selection && <div className="selection-box"><span>{kinds[selection.recommendation_type].label} · selected finding</span><button className="text-button" type="button" onClick={() => { setSelection(null); clearResult() }}>Clear</button></div>}
              <label>Department
                <select value={department} onChange={(event) => { setDepartment(event.target.value); setSelection(null); clearResult() }}>
                  <option value="">All departments</option>
                  {departments.map((row) => <option key={row.id} value={row.id}>{row.name}</option>)}
                  {department && !departments.some((row) => row.id === department) && <option value={department}>Selected finding’s department</option>}
                </select>
              </label>
              <label>Optimization strategy
                <select value={strategy} onChange={(event) => { setStrategy(event.target.value); setSelection(null); clearResult() }}>
                  <option value="">All eligible findings</option>
                  <option value="underutilized_compute">Underutilized compute</option>
                  <option value="orphan_resource">Unattached storage</option>
                </select>
              </label>
              <label>Projection (months)
                <input type="number" min="1" max="36" required value={horizon} onChange={(event) => { setHorizon(event.target.value); clearResult() }} />
              </label>
              <button className="button primary full-width" type="submit">{busy ? <LoaderCircle size={17} className="spin" /> : <Calculator size={17} />}{busy ? 'Simulating…' : 'Run simulation'}</button>
            </fieldset>
          </form>
          {error && <Notice>{error}</Notice>}
          {result && <SavingsResults result={result} />}
        </article>
      </div>
    </section>
  )
}
