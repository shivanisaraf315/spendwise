import { inr } from '../ledger/model'
export type Metric =
  | 'income'
  | 'expenses'
  | 'cash_flow'
  | 'surplus'
  | 'net'
  | 'assets'
  | 'debt'
  | 'rate'
export type Totals = Record<Metric, string | null>
export type Point = Totals & {
  start: string
  end: string
  count: number
  balances: Record<string, string>
}
export type Report = {
  daily: Record<string, string>
  highest: string | null
  average: string | null
  monthly_change: {
    start: string
    end: string
    prior_start: string
    prior_end: string
    amount: string
    percent: string | null
  } | null
  classified: Record<string, string>
  start: string
  end: string
  today: string
  hour: number
  count: number
  partial: boolean
  first: string | null
  last: string | null
  previous_start: string | null
  previous_end: string | null
  summary: Totals
  previous: Totals | null
  changes: Partial<Totals>
  series: Point[]
  accounts: {
    id: string
    name: string
    kind: string
    balance: string | null
    archived: boolean
    as_of: string
  }[]
  categories: { id: string; name: string; kind: string }[]
  spending: {
    id: string | null
    name: string
    amount: string
    share: string | null
  }[]
  higher_purchase: {
    amount: string
    prior: string
    observations: number
  } | null
  recent: {
    id: string
    account: string
    destination: string | null
    kind: string
    interest?: string | null
    description: string
    amount: string
    date: string
    category: string | null
  }[]
}
export function format(value: string | null | undefined, rate = false) {
  return value == null ? 'N/A' : rate ? value + '%' : inr(value)
}
export function drill(
  start: string,
  end: string,
  account = '',
  category = '',
  kind = '',
  uncategorized = false,
) {
  const params = new URLSearchParams({ start, end })
  if (account) params.set('account', account)
  if (category) params.set('category', category)
  if (kind) params.set('kind', kind)
  if (uncategorized) params.set('uncategorized', 'true')
  return '/transactions?' + params
}
export const periods = {
  month: 'This month',
  last: 'Last month',
  three: 'Last 3 months',
  six: 'Last 6 months',
  year: 'This year',
  all: 'All time',
  custom: 'Custom dates',
}
export function monthLabel(day: string) {
  return new Date(day + 'T00:00:00Z').toLocaleDateString('en-IN', {
    month: 'short',
    year: 'numeric',
    timeZone: 'UTC',
  })
}
