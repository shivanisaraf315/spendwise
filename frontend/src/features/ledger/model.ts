export type Row = {
  id: string
  revision: number
  kind: string
  archived: boolean
  name?: string
  builtin?: boolean
  as_of?: string
  opening?: string
  balance?: string
  amount?: string
  description?: string
  external_id?: string
  date?: string
  account?: string
  category?: string
  destination?: string
  original?: string
  remaining?: string
}
export type Snapshot = {
  accounts: Row[]
  categories: Row[]
  transactions: Row[]
  summary: Record<string, string>
  count: number
}
export type Resource = 'accounts' | 'categories' | 'transactions'
export type Draft = { resource: Resource; row: Partial<Row>; remove?: boolean }
export const today = () =>
  new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Kolkata' }).format(
    new Date(),
  )
export const displayDate = (s: string) => s.split('-').reverse().join('/')
export function inr(value: string) {
  const [whole, fraction = ''] = value.replace(/^-/, '').split('.')
  return (
    (value.startsWith('-') ? '-' : '') +
    '₹' +
    BigInt(whole).toLocaleString('en-IN') +
    '.' +
    fraction.padEnd(2, '0')
  )
}
export function paise(text: string) {
  const [whole, fraction = ''] = text.split('.')
  return BigInt(whole + fraction.padEnd(2, '0'))
}

export function validMoney(text: string, opening = false) {
  return (
    /^-?\d{1,14}(\.\d{1,2})?$/.test(text) &&
    (opening || (!text.startsWith('-') && /[1-9]/.test(text)))
  )
}
