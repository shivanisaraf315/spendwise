import { inr } from '../ledger/model'

export type Amount = string | null
export type Model = {
  months: number
  method: string | null
  folds: number
  pattern: string | null
  scores: Record<string, { mae: string; rmse: string; wape: Amount }>
}
export type Period = {
  month: string
  income: Amount
  expenses: Amount
  outflow: Amount
  flow: Amount
  opening: Amount
  unscheduled: Amount
  interest: Amount
  principal: Amount
  closing: Amount
  capacity: Amount
  goals: Amount
  reserve: Amount
  coverage: Amount
  bills: string
  emi: string
  budget: Amount
  change: Amount
  income_change: Amount
  outflow_change: Amount
}
export type Outlook = {
  today: string
  liquid: Amount
  opening: Amount
  bridge: string
  card: string
  overlap: string
  stable: Amount
  reserve_target: Amount
  history: { month: string; spent: Amount; income: Amount; variable: Amount }[]
  months: Period[]
  income: Model
  expense: Model
  categories: (Model & { name: string; total: string[] })[]
  scheduled: { date: string; amount: string; kind: string; name: string }[]
  goals: {
    name: string
    deadline: string
    planned: Amount
    eta: Amount
    gap: string
    delay: boolean
  }[]
  alerts: {
    month: string
    label: string
    gap: string
    value: string
    limit: string
  }[]
  review: {
    date: string
    label: string
    name: string
    actual: string | number
    typical: string
    samples: number
    unit: string
  }[]
}

export const money = (v: Amount) => (v === null ? 'Unavailable' : inr(v))
export function method(m: Model) {
  if (!m.method)
    return (
      'Need ' +
      (3 - m.months) +
      ' more consecutive closed month' +
      (m.months === 2 ? '' : 's') +
      ' with recorded activity.'
    )
  return (
    m.method +
    (m.folds
      ? ' · ' +
        m.folds +
        (m.folds === 1 ? ' one-month check' : ' one-month checks')
      : ' · Exploratory only')
  )
}
