import { expect, it, vi } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { Progress } from './Planning'
import { PlanEditor } from './Editor'
import type { Plans, Draft } from './model'
vi.mock('../identity/firebase', () => ({ authenticated: vi.fn() }))
vi.mock('../identity/Session', () => ({
  useSession: () => ({ user: { uid: 'synthetic' } }),
}))
const draw = (draft: Draft) =>
  renderToStaticMarkup(
    <PlanEditor
      draft={draft}
      data={
        {
          today: '2026-03-01',
          essential: '1000.00',
          debt: null,
          loans: [],
          debits: [],
          accounts: [],
        } as unknown as Plans
      }
      close={() => {}}
      saved={() => {}}
    />,
  )
it('exposes a labelled native progress value', () => {
  const html = renderToStaticMarkup(
    <Progress value="12.34" label="Study savings" />,
  )
  expect(html).toContain('aria-label="Study savings"')
  expect(html).toContain('value="12.34"')
})
it('shows the source of estimates and leaves missing debt unknown', () => {
  const html = draw({ mode: 'reserve' })
  expect(html).toContain('₹1,000.00')
  expect(html).toContain('N/A')
  expect(html).toContain('override')
})
it('keeps calculation and saving distinct', () => {
  expect(draw({ mode: 'calculator' })).toContain('Calculate EMI')
  expect(draw({ mode: 'loan' })).toContain('Interest rate unknown')
  expect(draw({ mode: 'loan' })).not.toContain('Calculate EMI')
})
it('keeps goal editing separate from money movement', () => {
  const html = draw({ mode: 'goal' })
  expect(html).toContain('Target date')
  expect(html).toContain('without moving')
  expect(html).not.toContain('Pay from')
})
