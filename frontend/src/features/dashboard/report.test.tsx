import { describe, it, expect, vi } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router'
import { Analysis } from './Analysis'
import type { Report } from './model'
import { Metrics } from './Dashboard'
import { Chart } from './Chart'
import { drill, format, monthLabel } from './model'
import { cleanSelection } from '../imports/ImportPage'

vi.mock('../identity/firebase', () => ({ authenticated: vi.fn() }))
vi.mock('../identity/Session', () => ({ useSession: () => ({ dark: false }) }))

describe('financial reporting', () => {
  it('shows undefined rates separately from zero', () => {
    const summary = {
      income: '0.00',
      expenses: '123456.78',
      cash_flow: '-123456.78',
      net: null,
      assets: null,
      debt: null,
      surplus: '-123456.78',
      rate: null,
    }
    const view = renderToStaticMarkup(
      <Metrics report={{ summary, previous: null, changes: {} }} />,
    )
    expect(view).toContain('₹0.00')
    expect(view).toContain('-₹1,23,456.78')
    expect(view).toContain('N/A')
    expect(view).not.toContain('NaN')
  })
  it('preserves exact drill-down filters', () => {
    const url = new URL(
      drill('2025-01-02', '2025-01-31', 'abc', 'food', 'expense'),
      'https://example.test',
    )
    expect(Object.fromEntries(url.searchParams)).toEqual({
      start: '2025-01-02',
      end: '2025-01-31',
      account: 'abc',
      category: 'food',
      kind: 'expense',
    })
    expect(monthLabel('2025-03-01')).toContain('2025')
    expect(format('-25.01', true)).toBe('-25.01%')
  })
  it('renders a keyboard accessible chart table with exact paise', () => {
    const view = renderToStaticMarkup(
      <MemoryRouter>
        <Chart
          title="Activity"
          type="bar"
          labels={['March']}
          lines={[
            {
              name: 'Income',
              values: ['99999999999999.99'],
              links: ['/transactions?kind=income'],
            },
          ]}
        />
      </MemoryRouter>,
    )
    expect(view).toContain('₹9,99,99,99,99,99,999.99')
    expect(view).toContain('/transactions?kind=income')
    expect(view).toContain('<table>')
  })
  it('distinguishes a recorded zero, missing day, and refund in the calendar', () => {
    const r = {
      series: [{ start: '2025-01-01', end: '2025-01-03' }],
      summary: { expenses: '-25.00' },
      average: '-12.50',
      daily: { '2025-01-01': '0.00', '2025-01-03': '-25.00' },
      classified: { essential: '-25.00' },
    } as unknown as Report
    const view = renderToStaticMarkup(
      <MemoryRouter>
        <Analysis r={r} account="bank" category="food" />
      </MemoryRouter>,
    )
    expect(view).toContain('01/01/2025 · ₹0.00')
    expect(view).toContain('02/01/2025 · No records')
    expect(view).toContain('03/01/2025 · -₹25.00')
    expect(view).toContain('account=bank&amp;category=food')
    expect(view).toContain('essential')
    expect(view).toContain('Needs activity in both months')
  })
  it('summarizes a single observation without drawing a trend', () => {
    const view = renderToStaticMarkup(
      <MemoryRouter>
        <Chart
          title="Spending"
          labels={['March', 'April']}
          type="scatter"
          lines={[
            {
              name: 'Net expenses',
              values: [null, '123456.78'],
              links: ['/march', '/april'],
            },
          ]}
        />
      </MemoryRouter>,
    )
    expect(view).toContain('One month with data')
    expect(view).toContain('₹1,23,456.78')
    expect(view).not.toContain('role="img"')
  })
  it('renders an empty chart message', () => {
    expect(
      renderToStaticMarkup(
        <MemoryRouter>
          <Chart title="Activity" type="pie" labels={[]} lines={[]} />
        </MemoryRouter>,
      ),
    ).toContain('No data')
  })
  it('does not preselect invalid or flagged CSV rows', () => {
    const entry = { date: '2025-01-01', kind: 'expense', amount: '1.00' }
    expect([
      ...cleanSelection([
        { number: 2, fields: {}, flags: [], entry },
        { number: 3, fields: {}, flags: ['Possible duplicate'], entry },
        { number: 4, fields: {}, flags: [], error: 'Invalid amount' },
      ]),
    ]).toEqual([2])
  })
})
