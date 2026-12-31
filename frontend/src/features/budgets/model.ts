import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useSession } from '../identity/Session'
import { authenticated } from '../identity/firebase'
import { inr } from '../ledger/model'

type Item = { id: string; name: string }
export type Row = Item & {
  amount: string | null
  spent: string
  remaining: string | null
  percent: string | null
  over: string | null
  status: string
  count: number
  increase: string | null
}
export type Bill = Item & {
  revision: number
  paused: boolean
  category: string
  account: string
  frequency: string
  start: string
  anchor: string
  due: string | null
  until: string | null
  amount: string
  notes: string
  reminder: number
  history: { due: string; entry: string | null; amount: string | null }[]
}
export type Data = {
  today: string
  accounts: Item[]
  categories: Item[]
  bills: Bill[]
  suggestions: Bill[]
  eligible: {
    id: string
    date: string
    description: string
    account: string
    category: string
    amount: string
  }[]
  preferences: {
    early: number
    near: number
    budget: boolean
    payments: boolean
    planning: boolean
  }
  alerts: {
    event: string
    id: string
    message: string
    timestamp: string
    seen: boolean
    path: string
  }[]
  history: {
    month: string
    amount: string
    spent: string
    limits: Record<string, string>
  }[]
  report: Row & {
    revision: number
    month: string
    end: string
    rows: Row[]
    attention: number
    allowance: string | null
    planned: string
    projection: string | null
    reason: string
    coverage: number
    elapsed: number
    expected: string | null
    estimated_over: string | null
    pace: string | null
    previous: string | null
    comparison_end: string
    unbudgeted: string
    unallocated: string | null
    daily: { day: string; actual: string; plan: string | null }[]
  }
}
export const money = (x: string | null) => (x === null ? '—' : inr(x))
export const jump = (m: string, n: number) =>
  new Date(Date.UTC(+m.slice(0, 4), +m.slice(5, 7) - 1 + n, 1))
    .toISOString()
    .slice(0, 10)
export function useBudget(month = 'compact') {
  const { user } = useSession()
  return useQuery({
    queryKey: ['budgets', user!.uid, month],
    queryFn: () =>
      authenticated<Data>(
        user!,
        '/budgets' +
          (month === 'compact'
            ? '?compact=true'
            : month
              ? '?month=' + month
              : ''),
        'GET',
      ),
    retry: 1,
    gcTime: 0,
    staleTime: 10000,
  })
}
export function useWrite() {
  const { user } = useSession()
  const client = useQueryClient()
  const [message, set] = useState('')
  const [busy, wait] = useState(false)
  async function save(
    path: string,
    method: 'POST' | 'PUT' | 'DELETE',
    body: unknown,
    success: string,
  ) {
    wait(true)
    set('')
    try {
      await authenticated(user!, '/budgets/' + path, method, body)
      await client.invalidateQueries({ queryKey: ['budgets'] })
      set(success)
      return true
    } catch (e) {
      set(e instanceof Error ? e.message : 'Unable to save. Try again.')
      return false
    } finally {
      wait(false)
    }
  }
  return { save, busy, message }
}
export type Write = ReturnType<typeof useWrite>
