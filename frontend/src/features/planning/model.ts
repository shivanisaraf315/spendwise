export type RecordBase = {
  id: string
  revision: number
  name: string
  archived: boolean
  progress: string
}
export type Goal = RecordBase & {
  target: string
  deadline: string
  priority: string
  monthly: string
  allocated: string
  gap: string
  required: string
  eta: string | null
  status: string
  history: { amount: string; date: string }[]
}
export type Split = {
  date: string
  amount: string
  principal: string
  interest: string
}
export type Projection = {
  outstanding: string
  emi: string
  interest: string | null
  total: string | null
  paid_interest: string
  count: number
  due: string | null
  due_amount: string
  due_interest: string | null
  partial: boolean
  schedule: (Split & { balance: string })[]
}
export type Loan = RecordBase &
  Projection & {
    principal: string
    opening: string
    rate: string | null
    payment: string | null
    start: string
    tenure: number
    remaining: number
    history: (Split & { prepay: boolean })[]
  }
export type Reserve = {
  revision: number
  designated: string
  months: number
  monthly: string
  essential: string | null
  debt: string | null
  target: string | null
  funded: string
  coverage: string | null
  required: string | null
  gap: string | null
  eta: number | null
  progress: string | null
  outflows: string | null
}
export type Plans = {
  today: string
  goals: Goal[]
  loans: Loan[]
  liquid: string
  surplus: string
  allocated: string
  available: string
  debt: string | null
  essential: string | null
  actual: string | null
  profile_date: string | null
  profile_target: string | null
  outstanding: string
  commitment: string
  reserve: Reserve | null
  accounts: { id: string; name: string; as_of: string }[]
  debits: {
    id: string
    description: string
    amount: string
    date: string
    account: string
  }[]
}
export type Draft = {
  mode:
    | 'goal'
    | 'loan'
    | 'calculator'
    | 'reserve'
    | 'contribute'
    | 'withdraw'
    | 'complete'
    | 'repay'
    | 'prepay'
    | 'archive'
  goal?: Goal
  loan?: Loan
}
