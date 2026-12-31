import { expect, it } from 'vitest'
import { inr, validMoney, displayDate, summaryHeading } from './model'
it('preserves paise and Indian grouping at the NUMERIC limit', () => {
  expect(inr('-99999999999999.99')).toBe('-₹9,99,99,99,99,99,999.99')
  expect(displayDate('2025-12-01')).toBe('01/12/2025')
})
it.each(['0', '0.00', '-1', '1.001', '1e3', '100000000000000', ''])(
  'rejects %s',
  (value) => expect(validMoney(value)).toBe(false),
)
it('allows signed openings and positive transactions', () => {
  expect(validMoney('-1', true)).toBe(true)
  expect(validMoney('0.01')).toBe(true)
})
it('describes only the applied filters and resolves owned names', () => {
  const row = { kind: 'expense', archived: false, revision: 1 }
  const data = {
    accounts: [{ ...row, id: 'bank', name: 'Demo Bank' }],
    categories: [{ ...row, id: 'food', name: 'Groceries' }],
  }
  const query = new URLSearchParams(
    'account=bank&category=food&kind=spending&start=2026-12-01&end=2026-12-30&q=market&sort=highest',
  )
  expect(summaryHeading(query, data)).toBe(
    'Demo Bank · Groceries · 01/12/2026 – 30/12/2026 · Expenses and refunds · Search “market”',
  )
  expect(summaryHeading(new URLSearchParams(), data)).toBe(
    'All accounts · All categories · All dates',
  )
  expect(
    summaryHeading(
      new URLSearchParams('uncategorized=true&end=2026-12-30'),
      data,
    ),
  ).toContain('Uncategorized spending · Beginning – 30/12/2026')
})
