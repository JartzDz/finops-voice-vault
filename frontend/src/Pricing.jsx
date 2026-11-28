import { useEffect, useRef, useState } from 'react'
import { ExternalLink, LoaderCircle, Search, Tags } from 'lucide-react'
import { api } from './api'
import { publicUrl, timestamp } from './format'
import { Badge, Notice, PanelHeading, SectionHeading } from './ui'

function priceText(value) {
  return typeof value === 'number' || typeof value === 'string' ? String(value) : '—'
}

export default function Pricing() {
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const request = useRef(null)
  useEffect(() => () => request.current?.abort(), [])

  async function search(event) {
    event.preventDefault()
    if (busy) return
    const fields = new FormData(event.currentTarget)
    const provider = fields.get('provider').trim()
    const service = fields.get('service').trim()
    const region = fields.get('region').trim()
    setResult(null)
    setError(null)
    if (provider.length < 2 || service.length < 2) {
      setError('Enter at least two characters for the provider and service.')
      return
    }
    const controller = new AbortController()
    request.current = controller
    setBusy(true)
    try {
      setResult(await api.pricing({ provider, service, region: region || null }, controller.signal))
    } catch (failure) {
      if (!controller.signal.aborted) setError(failure.message)
    } finally {
      if (!controller.signal.aborted) setBusy(false)
    }
  }

  const sources = [...new Set((result?.sources ?? []).map(publicUrl).filter(Boolean))]

  return (
    <section id="pricing" className="workspace-section">
      <SectionHeading title="Cloud pricing" description="Look up published rates by cloud provider, service, and region." />
      <article className="panel section-card">
        <PanelHeading icon={Tags} tone="teal" title="Pricing oracle" description="Public rates retrieved with Firecrawl" />
        <form onSubmit={search}>
          <fieldset className="pricing-form" disabled={busy}>
            <label>Cloud provider<input name="provider" required minLength={2} maxLength={80} placeholder="e.g. AWS" /></label>
            <label>Service<input name="service" required minLength={2} maxLength={120} placeholder="e.g. EC2" /></label>
            <label>Region <span className="optional">optional</span><input name="region" maxLength={80} placeholder="e.g. us-east-1" /></label>
            <button className="button primary" type="submit">{busy ? <LoaderCircle size={17} className="spin" /> : <Search size={17} />}{busy ? 'Searching…' : 'Find prices'}</button>
          </fieldset>
        </form>
        {busy && <p className="form-hint" role="status">Searching public pricing pages. This may take a few minutes.</p>}
        {error && <Notice>{error}</Notice>}
        {result && (
          <div className="pricing-result" aria-live="polite">
            <div className="result-heading">
              <h4>{result.provider} · {result.service}{result.region ? ` · ${result.region}` : ''}</h4>
              <Badge>Retrieved {timestamp(result.retrieved_at)}</Badge>
            </div>
            {result.prices.length > 0 ? (
              <div className="table-scroll" tabIndex={0} role="region" aria-label="Published cloud rates">
                <table><thead><tr><th scope="col">Item</th><th scope="col">Published price</th><th scope="col">Unit</th><th scope="col">Region</th><th scope="col">Notes</th></tr></thead>
                  <tbody>{result.prices.map((row, index) => <tr key={index}>
                    <td>{priceText(row.item)}</td><td>{priceText(row.price)}{row.currency ? ` ${priceText(row.currency)}` : ''}</td>
                    <td>{priceText(row.unit)}</td><td>{priceText(row.region)}</td><td>{priceText(row.notes)}</td>
                  </tr>)}</tbody>
                </table>
              </div>
            ) : <div className="empty-state">No published rates were extracted for this query.</div>}
            {sources.length > 0 && (
              <div className="source-list"><h4>Source pages</h4>
                {sources.map((url) => <a key={url} href={url} target="_blank" rel="noreferrer" title={url}>{new URL(url).hostname}{new URL(url).pathname}<ExternalLink size={14} /></a>)}
              </div>
            )}
          </div>
        )}
      </article>
    </section>
  )
}
