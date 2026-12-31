import { expect, it, vi } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { Evidence } from './Forecast'
import { method, money, type Model } from './model'

vi.mock('../identity/firebase', () => ({ authenticated: vi.fn() }))
vi.mock('../identity/Session', () => ({ useSession: () => ({}) }))

const sample: Model = {
  months: 2,
  method: null,
  folds: 0,
  scores: {},
  pattern: null,
}
it('explains sparse history and separates unknowns from zero', () => {
  expect(method(sample)).toContain('1 more consecutive closed month')
  expect(money(null)).toBe('Unavailable')
  expect(money('0.00')).toBe('₹0.00')
  expect(money('-123456.78')).toBe('-₹1,23,456.78')
})
it('never presents three months as validated', () => {
  const html = renderToStaticMarkup(
    <Evidence name="Income" m={{ ...sample, months: 3, method: 'Median' }} />,
  )
  expect(html).toContain('Exploratory only')
  expect(html).not.toContain('Average historical miss')
})
it('explains error and undefined WAPE', () => {
  const html = renderToStaticMarkup(
    <Evidence
      name="Income"
      m={{
        ...sample,
        months: 4,
        folds: 1,
        method: 'Mean',
        scores: { Mean: { mae: '4.20', rmse: '4.20', wape: null } },
      }}
    />,
  )
  expect(html).toContain('₹4.20')
  expect(html).toContain('N/A')
  expect(html).toContain('Limited validation')
  expect(html).toContain('one-month check')
})
it.each([
  ['Median', 'middle value'],
  ['Last month', 'last closed month'],
])('explains the flat %s forecast', (name, reason) => {
  const html = renderToStaticMarkup(
    <Evidence
      name="Expense"
      m={{
        ...sample,
        months: 7,
        folds: 4,
        method: name,
        scores: { [name]: { mae: '1.00', rmse: '1.00', wape: '5.00' } },
      }}
    />,
  )
  expect(html).toContain(reason)
  expect(html).not.toContain('Limited validation')
})
