import { AlertCircle, LoaderCircle } from 'lucide-react'

export function PanelHeading({ icon: Icon, tone = 'violet', title, description, aside }) {
  return (
    <header className="panel-heading">
      {Icon && <span className={`icon-tile ${tone}`}><Icon size={18} aria-hidden="true" /></span>}
      <div className="panel-title"><h3>{title}</h3>{description && <p>{description}</p>}</div>
      {aside}
    </header>
  )
}

export function SectionHeading({ title, description, aside }) {
  return (
    <header className="section-heading">
      <div><h2>{title}</h2><p>{description}</p></div>
      {aside}
    </header>
  )
}

export function Notice({ children, tone = 'error' }) {
  return (
    <div className={`notice ${tone}`} role={tone === 'error' ? 'alert' : 'status'}>
      <AlertCircle size={17} aria-hidden="true" /><div>{children}</div>
    </div>
  )
}

export function ResourceState({ resource, retry, empty, children }) {
  if (resource.loading) return <div className="empty-state" role="status"><LoaderCircle className="spin" size={19} /> Loading data…</div>
  if (resource.error && !resource.data) return (
    <div className="state-stack">
      <Notice>{resource.error.message}</Notice>
      {retry && <button className="button secondary" type="button" onClick={retry}>Retry</button>}
    </div>
  )
  return (
    <>
      {resource.error && <Notice tone="warning">Refresh failed. Showing the last response. {resource.error.message}</Notice>}
      {empty ? <div className="empty-state">{empty}</div> : children}
    </>
  )
}

export function Badge({ children, tone = 'muted' }) {
  return <span className={`badge ${tone}`}>{children}</span>
}
