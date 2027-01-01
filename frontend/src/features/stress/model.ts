import type { Workspace, Context, Values } from '../purchases/model'
export const templates = {
  job: 'Job loss',
  salary: 'Salary reduction',
  medical: 'Medical emergency',
  rent: 'Living costs',
  family: 'Family support',
  emi: 'Additional EMI',
  custom: 'Custom shock',
}
export type Kind = keyof typeof templates
export type Field =
  | 'source'
  | 'percent'
  | 'fixed'
  | 'severance'
  | 'replacement'
  | 'resumed'
  | 'once'
  | 'recurring'
  | 'refund'
  | 'received'
  | 'current'
  | 'principal'
  | 'rate'
  | 'income'
  | 'debt'
export type Shock = {
  kind: Kind
  name: string
  start: string
  months: number | null
} & Partial<Record<Field, string | null>>
export type Adjustment = {
  cut: string
  saving: string
  bonus: string
  freelance: string
  months: number | null
  pause: string[]
  release: string[]
}
export type Scenario = {
  name: string
  horizon: number
  events: Shock[]
  alternative: Shock[] | null
  adjustment: Adjustment
  overrides: Partial<Values>
  designated: string | null
  buffer: string
}
export type Saved = {
  id: string
  inputs: Scenario
  assumptions: Context & { designated: string }
}
export type Data = Omit<Workspace, 'saved'> & { saved: Saved[] }
export const columns = {
  opening: 'Opening liquid',
  normal: 'Normal income',
  income: 'Scenario income',
  bonus: 'One-off income',
  essential: 'Essentials',
  discretionary: 'Optional spending',
  existing: 'Existing debt',
  additional: 'Added debt',
  interest: 'New EMI interest included',
  cards: 'Card settlement',
  once: 'One-time cost',
  refund: 'Insurance',
  obligations: 'Cash required',
  contribution: 'Goal saving',
  net: 'Net cash flow',
  deficit: 'Recurring deficit',
  burn: 'Cash burn',
  reserve_used: 'Reserve used',
  refill: 'Refill',
  reserve: 'Reserve left',
  closing: 'Closing liquid',
  protected: 'Protected',
  free: 'Unallocated',
  peak: 'Peak unpaid',
  unpaid: 'Closing unpaid',
  breach: 'Reserve gap',
}
export type Row = Record<keyof typeof columns, string> & {
  date: string
  begin: string
  markers: string[]
  coverage: string | null
}
export const steps = {
  income: 'Income restored',
  positive: 'Positive recurring cash flow',
  paid: 'All arrears cleared',
  emergency: 'Reserve restored',
  goals: 'Goals caught up',
  liquid: 'Opening liquidity restored',
  full: 'Full recovery',
}
export type Plan = {
  no_recovery: boolean
  status: string
  reasons: string[]
  actions: string[]
  rows: Row[]
  runway: string
  free_runway: string
  protected_runway?: string
  initial_reserve: string
  accessible: string
  unallocated: string
  used: string
  peak: string
  worst: string
  shock_cost: string
  pre: string
  ongoing: boolean
  milestones: Record<keyof typeof steps, string | null>
  goals: {
    name: string
    deadline?: string | null
    expected: string | null
    projected: string | null
    paused: boolean
    released: boolean
  }[]
} & Record<
  | 'first_pressure'
  | 'first_use'
  | 'first_gap'
  | 'depleted'
  | 'breach'
  | 'essential_gap'
  | 'debt_gap',
  string | null
>
export type Report = {
  context: Context
  normal: Plan
  stress: Plan
  adjusted: Plan
  impacts: ({ label: string } & Report['changes'])[]
  changes: {
    peak: string
    worst: string
    used: string
    runway: string
    faster: number | null
  }
}
export const shock = (kind: Kind, start: string): Shock => ({
  kind,
  name: templates[kind],
  start,
  months: 1,
  ...(kind === 'job' ? { percent: '100' } : {}),
})
export function initial(today: string): Scenario {
  return {
    name: 'Income interruption',
    events: [shock('job', today)],
    alternative: null,
    horizon: 12,
    overrides: {},
    designated: null,
    buffer: '0',
    adjustment: {
      cut: '0',
      freelance: '0',
      saving: '0',
      bonus: '0',
      months: null,
      pause: [],
      release: [],
    },
  }
}
export function validate(p: Scenario, today: string) {
  if (!p.name.trim() || !p.horizon || p.horizon > 120)
    return 'Enter a name and a projection of 1–120 months.'
  for (const e of [...p.events, ...(p.alternative ?? [])]) {
    if (!e.name.trim() || e.start < today)
      return 'Check the event name and update past dates to today or later.'
    if (e.kind === 'salary' || e.kind === 'rent') {
      if (!Number(e.fixed) && !Number(e.percent))
        return 'Enter a positive percentage or amount.'
    }
    if (e.kind === 'medical' && !!Number(e.refund) !== !!e.received)
      return 'Include both a reimbursement amount and payment date.'
    if (e.received && e.received < e.start)
      return 'Reimbursement must follow the medical cost.'
    if (e.kind === 'family' || e.kind === 'medical') {
      if (!Number(e.once) && !Number(e.recurring))
        return 'Enter an immediate or recurring expense.'
    }
    if (
      e.kind === 'emi' &&
      !Number(e.debt) &&
      (!Number(e.principal) || e.rate == null)
    )
      return 'Enter an added payment or provide principal and annual rate.'
  }
  return ''
}

export function runwayText(p: Pick<Plan, 'first_gap' | 'runway' | 'rows'>) {
  const n = p.rows.length
  return p.first_gap
    ? p.runway + ' mo'
    : n === 1
      ? 'Funded for 1 month'
      : 'Funded for all ' + n + ' months'
}
export function warningClass(key: string, value: string | number) {
  return Number(value) < 0 ||
    (['deficit', 'unpaid', 'peak', 'breach'].includes(key) && Number(value) > 0)
    ? 'labLoss'
    : ''
}
export const recoveryLabel = (
  p: Pick<Plan, 'no_recovery' | 'first_gap' | 'milestones'>,
  key: keyof typeof steps,
) => {
  if (key === 'paid' && !p.first_gap) return 'No arrears incurred'
  if (p.no_recovery) return 'No recovery needed'
  const value = p.milestones[key]
  return value ? value.split('-').reverse().join('/') : 'Not observed'
}
