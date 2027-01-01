import { expect, it, vi } from 'vitest'
import { MemoryRouter } from 'react-router'
import { renderToStaticMarkup } from 'react-dom/server'
import { ResponseCard, type Reply } from './Assistant'
vi.mock('../identity/firebase', () => ({ authenticated: vi.fn() }))
vi.mock('../identity/Session', () => ({ useSession: () => ({}) }))
const sample: Reply = {
  text: '<script>bad()</script>',
  source: 'Ledger',
  kind: 'Calculated',
  path: '/transactions',
  context: null,
  tool: 'compare',
  follow: [],
  items: ['123456.78', null, '0.00'].map((value) => ({
    label: '<img>',
    value,
    unit: 'INR',
    detail: '',
  })),
}
function render(answer: Reply) {
  return renderToStaticMarkup(
    <MemoryRouter>
      <ResponseCard answer={answer} />
    </MemoryRouter>,
  )
}
it('keeps long-horizon arrears and assumptions behind the disclosure', () => {
  const html = render({
    ...sample,
    tool: 'stress',
    assumptions: ['Monthly cycles'],
    items: [
      ...sample.items,
      ...sample.items,
      { ...sample.items[0], label: 'Peak arrears' },
    ],
  })
  const [lead, details] = html.split('<details>')
  expect(lead).not.toContain('Peak arrears')
  expect(details).toContain('Peak arrears')
  expect(details).toContain('Monthly cycles')
})
it('escapes untrusted content and links to the source', () => {
  const html = render(sample)
  expect(html).not.toMatch(/<script>|<img>/)
  expect(html).toContain('href="/transactions"')
  expect(html).toContain('<table')
})
it('keeps INR precision and missing values distinct from zero', () => {
  const html = render({ ...sample, tool: 'summary' })
  for (const value of ['₹1,23,456.78', 'Unavailable', '₹0.00'])
    expect(html).toContain(value)
})
it('leads with a conclusion and groups financing methods in columns', () => {
  const html = render({
    ...sample,
    text: 'Lowest total cost',
    tool: 'finance',
    items: ['Full cash', 'Full EMI'].map((name) => ({
      ...sample.items[0],
      label: name + ' \u00b7 Total cost',
      detail: 'Review reserve',
    })),
  })
  expect(html.indexOf('Lowest total cost')).toBeLessThan(html.indexOf('<table'))
  expect(html).toContain('scope="col">Full EMI')
  expect(html).toContain('Calculations and assumptions')
})
it('keeps zero and unavailable figures accessible in details', () => {
  const html = render({
    ...sample,
    tool: 'stress',
    items: [...sample.items, ...sample.items],
  })
  expect(html.split('<details>')[0]).not.toContain('Unavailable')
  expect(html.split('<details>')[1]).toContain('Unavailable')
})
