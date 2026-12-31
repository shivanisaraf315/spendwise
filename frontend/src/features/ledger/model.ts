export type Row = {
  id: string
  revision: number
  kind: string
  archived: boolean
  name?: string
  classification?: 'essential' | 'discretionary' | null
  builtin?: boolean
  as_of?: string
  opening?: string
  balance?: string
  principal?: string | null
  interest?: string | null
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

export function summaryHeading(
  params: URLSearchParams,
  data: Pick<Snapshot, 'accounts' | 'categories'>,
) {
  const account = params.get('account'),
    category = params.get('category')
  const start = params.get('start'),
    end = params.get('end')
  const kind = params.get('kind'),
    q = params.get('q')
  const labels = [
    account
      ? (data.accounts.find((a) => a.id === account)?.name ??
        'Unavailable account')
      : 'All accounts',
    params.get('uncategorized') === 'true'
      ? 'Uncategorized spending'
      : category
        ? (data.categories.find((c) => c.id === category)?.name ??
          'Unavailable category')
        : 'All categories',
    start || end
      ? (start ? displayDate(start) : 'Beginning') +
        ' – ' +
        (end ? displayDate(end) : 'Today')
      : 'All dates',
  ]
  if (kind)
    labels.push(
      kind === 'spending'
        ? 'Expenses and refunds'
        : kind[0].toUpperCase() + kind.slice(1),
    )
  if (q) labels.push('Search “' + q + '”')
  return labels.join(' · ')
}
