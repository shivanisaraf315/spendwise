import { expect, it } from 'vitest'
import { makePurchase, validate, type Workspace } from './model'

const data = {
  today: '2026-01-31',
  accounts: [],
  goals: [],
  tracked: '500',
} as unknown as Workspace
const example = {
  ...makePurchase(data.today),
  name: 'Laptop',
  category: 'Study',
  price: '12000',
}
it('accepts cash without a quote and explicit zero interest', () => {
  expect(validate(example, data)).toBe('')
  expect(
    validate({ ...example, method: 'emi', rate: '0', term: 12 }, data),
  ).toBe('')
  expect(validate({ ...example, method: 'emi', term: 12 }, data)).toMatch(
    /rate/,
  )
})
it('requires a partial down payment for split financing', () => {
  for (const down of ['0', '12000'])
    expect(
      validate(
        { ...example, method: 'split', term: 12, rate: '10', down },
        data,
      ),
    ).toMatch(/Down/)
})
it('rejects stale references and estimates below tracked debt', () => {
  expect(validate({ ...example, goal: 'old' }, data)).toMatch(/archived/)
  expect(validate({ ...example, planned: '2025-01-01' }, data)).toMatch(/date/)
  expect(validate({ ...example, overrides: { debt: '499.99' } }, data)).toMatch(
    /loans/,
  )
})
