const dollars = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' })
const compact = new Intl.NumberFormat('en-US', { notation: 'compact', maximumFractionDigits: 1 })
const tokens = new Intl.NumberFormat('en-US', { maximumFractionDigits: 6 })
const sol = new Intl.NumberFormat('en-US', { maximumFractionDigits: 9 })
const periods = new Intl.DateTimeFormat('en-US', { month: 'long', year: 'numeric', timeZone: 'UTC' })
const dates = new Intl.DateTimeFormat('en-US', { dateStyle: 'medium', timeStyle: 'short' })

export const money = (value) => value == null ? '—' : dollars.format(value)
export const axisMoney = (value) => value < 0 ? `−$${compact.format(-value)}` : `$${compact.format(value)}`
export const tokenAmount = (value) => value == null ? '—' : tokens.format(value)
export const solAmount = (value) => value == null ? '—' : sol.format(value)
export const periodName = ({ year, month }) => periods.format(Date.UTC(year, month - 1, 1))
export const timestamp = (value) => value && Number.isFinite(Date.parse(value)) ? dates.format(new Date(value)) : '—'
export const readable = (value) => value ? value.replaceAll('_', ' ').replace(/^./, (letter) => letter.toUpperCase()) : '—'
export const shortAddress = (value) => value ? `${value.slice(0, 6)}…${value.slice(-5)}` : '—'

export function publicUrl(value) {
  try {
    const url = new URL(value)
    if (['https:', 'http:'].includes(url.protocol) && !url.username && !url.password) return url.href
  } catch {
    return null
  }
  return null
}

export function explorerUrl(transaction) {
  const signature = transaction.tx_signature || transaction.solana_tx
  try {
    const url = new URL(transaction.explorer_url)
    if (url.origin === 'https://explorer.solana.com' &&
      /^\/tx\/[1-9A-HJ-NP-Za-km-z]+$/.test(url.pathname) &&
      url.searchParams.get('cluster') === 'devnet') return url.href
  } catch {
    // Older transactions may only have a signature.
  }
  return /^[1-9A-HJ-NP-Za-km-z]+$/.test(signature ?? '')
    ? `https://explorer.solana.com/tx/${signature}?cluster=devnet` : null
}
