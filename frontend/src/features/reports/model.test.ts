import { expect, it } from 'vitest'
import { formatCell, toggle } from './model'

it('keeps money exact and separates missing values from zero', () => {
  expect(formatCell('-12345678912345.67', 'Net INR')).toBe(
    '-₹1,23,45,67,89,12,345.67',
  )
  expect(formatCell('-2.91', 'Difference pp')).toBe('-2.91 pp')
  expect(formatCell(null, 'Rate %')).toBe('Unavailable')
  expect(formatCell('0.00', 'Rate %')).toBe('0.00%')
  expect(formatCell('2024-02-29', 'Date')).toBe('29/02/2024')
})
it('removes a selection without dropping other filters', () => {
  expect(toggle(toggle(['a'], 'b'), 'a')).toEqual(['b'])
})
