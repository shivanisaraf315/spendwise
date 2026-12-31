import { expect, it } from 'vitest'
import {
  warningClass,
  runwayText,
  recoveryLabel,
  initial,
  shock,
  templates,
  validate,
  type Kind,
} from './model'
const date = '2026-01-31'
it('constructs independent scenarios and dated templates', () => {
  const a = initial(date),
    b = initial(date)
  a.adjustment.cut = '100'
  expect(b.adjustment.cut).toBe('0')
  for (const k of Object.keys(templates) as Kind[])
    expect(shock(k, date).start).toBe(date)
  expect(validate(a, date)).toBe('')
})
it('requires matching medical payment and reimbursement dates', () => {
  const p = initial(date)
  p.events = [{ ...shock('medical', date), once: '60000', refund: '30000' }]
  expect(validate(p, date)).toMatch(/reimbursement/)
  p.events[0].received = '2026-02-28'
  expect(validate(p, date)).toBe('')
})
it('rejects stale saved variants and invalid assumptions', () => {
  const p = initial(date)
  p.alternative = [shock('job', '2025-01-31')]
  expect(validate(p, date)).toMatch(/past dates/)
  p.alternative = [shock('emi', date)]
  expect(validate(p, date)).toMatch(/principal/)
  p.alternative = [{ ...shock('emi', date), principal: '50000', rate: '0' }]
  expect(validate(p, date)).toBe('')
  p.horizon = 121
  expect(validate(p, date)).toMatch(/120/)
})
it('limits funded runway to the selected outlook and reports fractional gaps', () => {
  const p = { first_gap: null, runway: '6.00', rows: Array(6) }
  expect(runwayText(p)).toBe('Funded for all 6 months')
  expect(runwayText({ ...p, first_gap: date, runway: '4.80' })).toBe('4.80 mo')
})
it('distinguishes no disruption, absence of arrears and unresolved recovery', () => {
  const p = {
    first_gap: null,
    no_recovery: true,
    milestones: {
      income: null,
      positive: null,
      paid: null,
      emergency: null,
      goals: null,
      liquid: null,
      full: null,
    },
  }
  expect(recoveryLabel(p, 'full')).toBe('No recovery needed')
  expect(recoveryLabel({ ...p, no_recovery: false }, 'paid')).toBe(
    'No arrears incurred',
  )
  expect(
    recoveryLabel({ ...p, no_recovery: false, first_gap: date }, 'paid'),
  ).toBe('Not observed')
})
it('warns on signed cash losses and positive deficit magnitudes', () => {
  expect(warningClass('net', '-5.00')).toBe('labLoss')
  for (const k of ['deficit', 'unpaid', 'peak', 'breach']) {
    expect(warningClass(k, '5.00')).toBe('labLoss')
    expect(warningClass(k, '0.00')).toBe('')
  }
  expect(warningClass('income', '5')).toBe('')
})
