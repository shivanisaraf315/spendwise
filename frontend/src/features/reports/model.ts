import { displayDate, inr } from '../ledger/model'
type Cell = string | number | null
export function toggle(items: string[], id: string) {
  return items.includes(id) ? items.filter((k) => k !== id) : [...items, id]
}
export function formatCell(v: Cell, key: string) {
  if (v == null) return 'Unavailable'
  const text = String(v)
  if (/^\d{4}-\d\d-\d\d$/.test(text)) return displayDate(text)
  if (/^-?\d+(\.\d+)?$/.test(text)) {
    if (key.endsWith('INR')) return inr(text)
    if (key.endsWith(' pp')) return text + ' pp'
    if (key.endsWith('%')) return text + '%'
  }
  return text
}
