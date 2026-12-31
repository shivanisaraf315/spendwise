export const methods = {
  cash: 'Full cash',
  emi: 'Full EMI',
  split: 'Down payment + EMI',
}
export type Method = keyof typeof methods
export const labels = {
  liquid: 'Liquid funds',
  income: 'Monthly income',
  essential: 'Essential expenses',
  discretionary: 'Discretionary expenses',
  debt: 'Monthly debt payments',
  reserve: 'Reserve target',
  months: 'Reserve months',
}
export type Key = keyof typeof labels
export const keys = Object.keys(labels) as Key[]
export type Values = Record<Key, string | null>
export type Purchase = {
  name: string
  category: string
  priority: string
  method: Method
  price: string
  planned: string
  account: string | null
  goal: string | null
  rate: string | null
  term: number | null
  down: string
  fee: string
  charges: string
  horizon: number
  buffer: string
  dti_limit: string | null
  overrides: Partial<Values>
}
export type Month = {
  date: string
  opening: string
  income: string
  expenses: string
  loans: string
  allocations: string
  net: string
  balance: string
  protected: string
  capacity: string
  reserve: string
  linked: string
  gap: string
}
export type Context = {
  projection: Month[]
  actual: { income: string; expenses: string; surplus: string } | null
  bridge: { income: string; expenses: string; difference: string }
  tracked: string
  estimated: string
  designated: string
  cards: string
  allocated: string
  target: string
  variable: boolean
  releases: [string, string][]
  today: string
  values: Values
  sources: Record<Key, string>
  missing: Key[]
  warnings: string[]
  free: string
  available: string
  linked: string
  cash_limit: string
  obligations: string
  capacity: string
  disposable: string
  dti: string | null
  goal_rate: string
  floor: string
  coverage: string | null
  potential: string | null
}
export type Option = {
  immediate: boolean
  sustainable: string | null
  sustainability: string
  deficit: string
  deficit_months: number
  last_deficit: string | null
  drawdown: string
  committed_draw: string
  runway: number | null
  debt: string
  highlights: string[]
  financing: string
  required: string
  unprotected: string
  shortfall: string
  designated_gap: string
  designated_coverage: string | null
  linked_at_purchase: string
  linked_upfront: string
  linked_future: string
  linked_left: string
  released_goal: string
  method: Method
  gap: string
  minimum: string
  post: string
  principal: string
  interest: string
  cost: string
  fee: string
  emi: string
  down: string
  upfront: string
  coverage: string | null
  surplus: string
  after_goals: string
  dti: string | null
  extra: string
  funding: string
  linked_used: string
  delays: string[]
  goal_risk: boolean
  wait: number | null
  earliest: string | null
  later: string | null
  end: string
  verdict: string
  reasons: string[]
  risks: string[]
  actions: string[]
  path: { date: string; balance: string; headroom: string }[]
  schedule: {
    date: string
    amount: string
    interest: string
    principal: string
    balance: string
  }[]
}
export type Result = {
  context: Context
  options: Option[]
  verdict?: string
  reasons?: string[]
  actions?: string[]
  risks?: string[]
}
export type Saved = {
  id: string
  inputs: Purchase
  assumptions: Context
  created_at: string
}
export type Workspace = {
  today: string
  start: string
  profile_date: string | null
  values: Values
  sources: Record<Key, string>
  accounts: { id: string; name: string; balance: string }[]
  goals: {
    id: string
    name: string
    allocated: string
    progress: string
    monthly: string
    gap: string
    status: string
  }[]
  cards: string
  designated: string
  allocated: string
  tracked: string
  saved: Saved[]
  warnings: string[]
}
export const makePurchase = (today: string): Purchase => ({
  name: '',
  category: '',
  priority: 'planned',
  price: '',
  planned: today,
  account: null,
  goal: null,
  method: 'cash',
  rate: null,
  term: null,
  down: '0',
  fee: '0',
  charges: '0',
  horizon: 24,
  buffer: '0',
  dti_limit: null,
  overrides: {},
})
export function validate(p: Purchase, d: Workspace) {
  if (!p.name.trim() || !p.category.trim() || !(Number(p.price) > 0))
    return 'Enter the purchase name, category and positive price.'
  if (p.planned < d.today) return 'Select today or a future date.'
  if (
    (p.account && !d.accounts.some((a) => a.id === p.account)) ||
    (p.goal && !d.goals.some((g) => g.id === p.goal))
  )
    return 'Update the archived account or goal selection.'
  if (
    (p.method !== 'cash' ||
      p.rate != null ||
      p.term != null ||
      Number(p.fee) ||
      Number(p.down)) &&
    (!p.term || p.rate == null)
  )
    return 'Enter a financing term and annual rate. Enter 0 for interest-free financing.'
  if (
    (p.method === 'split' && !(Number(p.down) > 0)) ||
    Number(p.down) >= Number(p.price)
  )
    return 'Down payment must be positive for split payments and below the price.'
  if (p.overrides.debt != null && Number(p.overrides.debt) < Number(d.tracked))
    return 'Include at least the payments due on your tracked loans.'
  return ''
}
