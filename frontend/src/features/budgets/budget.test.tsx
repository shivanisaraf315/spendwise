import { describe, expect, it, vi } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { Severity } from './Severity'
import { Bills } from './Bills'
import { jump, money, type Data } from './model'

vi.mock('../identity/firebase', () => ({ authenticated: vi.fn() }))
vi.mock('../identity/Session', () => ({ useSession: () => ({}) }))

describe('budget review', () => {
  it.each([
    ['month:category:Overspent', 'Urgent'],
    ['EMI:loan:date:overdue', 'Urgent'],
    ['Bill:bill:date:due', 'Reminder'],
    ['month:category:Near limit', 'Warning'],
  ])('labels severity independently of colour for %s', (event, label) => {
    const html = renderToStaticMarkup(<Severity event={event} />)
    expect(html).toContain('aria-hidden="true"')
    expect(html).toContain('>' + label + '<')
  })
  it('navigates across years without timezone shifts', () => {
    expect(jump('2026-12-01', 1)).toBe('2027-01-01')
    expect(jump('2024-03-01', -1)).toBe('2024-02-01')
  })
  it('keeps missing, refunded and zero amounts distinct', () => {
    expect(money(null)).toBe('—')
    expect(money('-123456.78')).toBe('-₹1,23,456.78')
    expect(money('0')).toBe('₹0.00')
  })
  it('does not offer payment for paused plans', () => {
    const data = {
      accounts: [],
      suggestions: [],
      categories: [],
      eligible: [],
      bills: [
        {
          id: 'bill',
          name: 'Sample',
          amount: '500',
          paused: true,
          history: [],
          due: '2026-12-01',
        },
      ],
    } as unknown as Data
    const html = renderToStaticMarkup(
      <Bills d={data} w={{ busy: false, message: '', save: vi.fn() }} />,
    )
    expect(html).toContain('Resume')
    expect(html).not.toContain('Record payment')
  })
})
