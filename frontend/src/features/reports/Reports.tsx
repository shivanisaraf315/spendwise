import { useState, useRef, useEffect } from 'react'
import { useQuery } from '@tanstack/react-query'
import { FileText, FileSpreadsheet, Printer, Files } from 'lucide-react'
import { useSession } from '../identity/Session'
import { authenticated } from '../identity/firebase'
import { PublicError } from '../identity/model'
import { toggle, formatCell } from './model'
import { displayDate } from '../ledger/model'
import { Chart } from '../dashboard/Chart'
import '../dashboard/finance.css'
import './reports.css'

const types = {
  summary: 'Financial summary',
  activity: 'Income and expenses',
  statement: 'Transaction statement',
  budget: 'Budget performance',
  goals: 'Savings and goals',
  loans: 'Loans and EMI',
  position: 'Financial position',
  forecast: 'Forecast and financial risk',
  custom: 'Custom report',
}
const periods = {
  month: 'This month',
  last: 'Last month',
  three: 'Last 3 months',
  six: 'Last 6 months',
  twelve: 'Last 12 months',
  year: 'Current calendar year',
  previous: 'Previous calendar year',
  fy: 'Current Indian financial year',
  prevfy: 'Previous Indian financial year',
  custom: 'Custom dates',
}
type Choice = { id: string; name: string; kind: string }
type Options = { today: string; accounts: Choice[]; categories: Choice[] }
type Cell = string | number | null
type Block = {
  title: string
  note: string
  columns: string[]
  rows: Cell[][]
  chart: boolean
  page: number
  total: number
}
type Result = {
  title: string
  start: string
  end: string
  scope: string
  coverage: string
  generated: string
  cards: Record<string, Cell>
  tables: Block[]
  version: string
}
const initial = {
  type: 'summary',
  period: 'month',
  sections: ['summary'],
  accounts: [] as string[],
  categories: [] as string[],
  kind: 'all',
  status: 'all',
  horizon: '3',
  compare: false,
  start: '',
  end: '',
  compare_start: '',
  compare_end: '',
}
function Section({ b }: { b: Block }) {
  return (
    <details open className="surface">
      <summary>
        {b.title}{' '}
        <small>
          {' '}
          · {b.total} rows{b.total > 50 ? ' · Page ' + b.page : ''}
        </small>
      </summary>
      <p>{b.note}</p>
      {b.chart && b.rows.length > 0 && (
        <Chart
          title={b.columns[1] + ' by ' + b.columns[0]}
          labels={b.rows.map((r) => String(r[0]))}
          simulation
          forecastAxis={b.columns[0]}
          type="bar"
          lines={[
            {
              name: b.columns[1],
              values: b.rows.map((r) => (r[1] == null ? null : String(r[1]))),
              links: [],
            },
          ]}
        />
      )}
      {!b.total ? (
        <p>No records in this scope.</p>
      ) : (
        <div
          className="report-scroll"
          tabIndex={0}
          role="region"
          aria-label={b.title}
        >
          <table aria-label={b.title}>
            <thead>
              <tr>
                {b.columns.map((c) => (
                  <th key={c} scope="col">
                    {c}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {b.rows.map((r, i) => (
                <tr key={i}>
                  {r.map((v, j) => {
                    const key =
                      b.columns[j] === 'Change INR / pp'
                        ? r[0] === 'Savings rate %'
                          ? 'Difference pp'
                          : 'Amount INR'
                        : ['Selected', 'Comparison', 'Result'].includes(
                              b.columns[j],
                            )
                          ? String(r[0])
                          : b.columns[j]
                    return (
                      <td
                        key={j}
                        className={/INR|%| pp/.test(key) ? 'amount' : ''}
                      >
                        {formatCell(v, key)}
                      </td>
                    )
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </details>
  )
}
export default function Reports() {
  const { user } = useSession()
  return user ? <Workspace key={user.uid} /> : null
}
function Workspace() {
  const { user } = useSession()
  const options = useQuery({
    queryKey: ['report-options', user!.uid],
    queryFn: ({ signal }) =>
      authenticated<Options>(
        user!,
        '/reports/options',
        'GET',
        undefined,
        signal,
      ),
    gcTime: 0,
  })
  const [f, set] = useState(initial)
  const [doc, show] = useState<Result>()
  const [page, go] = useState(1)
  const [busy, working] = useState('')
  const [error, warn] = useState('')
  const request = useRef<AbortController | null>(null)
  useEffect(() => {
    const clear = () => {
      request.current?.abort()
      working('')
      show(undefined)
    }
    window.addEventListener('ledger-changed', clear)
    return () => {
      request.current?.abort()
      window.removeEventListener('ledger-changed', clear)
    }
  }, [])
  function update(change: Partial<typeof initial>) {
    set({ ...f, ...change })
    show(undefined)
    warn('')
    go(1)
  }
  const sections = f.type === 'custom' ? f.sections : [f.type]
  const ledger = sections.some((k) =>
    ['summary', 'activity', 'statement'].includes(k),
  )
  const period = ledger || sections.includes('budget')
  const plans = sections.includes('goals') || sections.includes('loans')
  const pages = Math.max(
    1,
    ...(doc?.tables ?? []).map((t) => Math.ceil(t.total / 50)),
  )
  async function run(action = 'preview', target = 1) {
    const format =
      action === 'print' ? 'pdf' : action === 'page' ? 'preview' : action
    const controller = new AbortController()
    request.current = controller
    const reader =
      action === 'print' ? window.open('about:blank', '_blank') : null
    if (reader) reader.opener = null
    working(action)
    warn('')
    try {
      const body = {
        sections,
        ...(period && {
          period: f.period,
          ...(f.period === 'custom' && { start: f.start, end: f.end }),
        }),
        ...(ledger && {
          accounts: f.accounts,
          categories: f.categories,
          kind: f.kind,
        }),
        ...(sections.includes('summary') &&
          f.compare && {
            compare_start: f.compare_start,
            compare_end: f.compare_end,
          }),
        ...(plans && { status: f.status }),
        horizon: Number(f.horizon),
        page: target,
        version: action === 'preview' ? undefined : doc?.version,
      }
      const data = await authenticated<Result | Blob>(
        user!,
        '/reports/' + format,
        'POST',
        body,
        controller.signal,
      )
      if (controller.signal.aborted) {
        reader?.close()
        return
      }
      if (data instanceof Blob && doc) {
        const url = URL.createObjectURL(data)
        if (reader) reader.location.replace(url)
        else {
          const link = document.createElement('a')
          link.href = url
          link.download =
            [
              'SpendWise',
              doc.title.replaceAll(' ', '_'),
              doc.start,
              doc.end,
            ].join('_') +
            '.' +
            format
          link.click()
        }
        setTimeout(() => URL.revokeObjectURL(url), 60000)
      } else if (!(data instanceof Blob)) {
        show(data)
        go(target)
      }
    } catch (e) {
      reader?.close()
      if (!controller.signal.aborted) {
        show(undefined)
        warn(
          e instanceof PublicError
            ? e.message
            : 'Could not prepare your report. Please try again.',
        )
      }
    } finally {
      if (!controller.signal.aborted) working('')
    }
  }
  if (!options.data)
    return options.isError ? (
      <button onClick={() => options.refetch()}>
        Retry loading report filters
      </button>
    ) : (
      <p role="status">Loading reports…</p>
    )
  function field(
    key: 'period' | 'kind' | 'status' | 'horizon',
    label: string,
    values: Record<string, string>,
  ) {
    return (
      <label>
        {label}
        <select
          aria-label={label}
          name={key}
          value={f[key]}
          onChange={(e) => update({ [key]: e.target.value })}
        >
          {Object.entries(values).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </select>
      </label>
    )
  }
  function dates(compare = false) {
    return (
      compare
        ? (['compare_start', 'compare_end'] as const)
        : (['start', 'end'] as const)
    ).map((k, i) => (
      <label key={k}>
        {compare ? 'Compare ' : ''}
        {i ? 'Through' : 'From'}
        <input
          type="date"
          required
          min={i ? f[compare ? 'compare_start' : 'start'] : '1901-01-01'}
          max={options.data?.today}
          value={f[k]}
          onChange={(e) => update({ [k]: e.target.value })}
        />
      </label>
    ))
  }
  const entries = Object.entries(types)
  return (
    <div className="finance reports">
      <header>
        <div className="eyebrow">Financial records</div>
        <h1>Reports</h1>
        <p>Review your figures, then save a PDF or export a spreadsheet.</p>
      </header>
      <form
        className="surface"
        onSubmit={(e) => {
          e.preventDefault()
          void run()
        }}
      >
        <fieldset disabled={!!busy}>
          <div className="report-fields">
            <label>
              Report type
              <select
                aria-label="Report type"
                name="type"
                value={f.type}
                onChange={(e) => update({ type: e.target.value })}
              >
                {['Activity', 'Planning and balances', 'Build your own'].map(
                  (g, i) => (
                    <optgroup key={g} label={g}>
                      {entries
                        .slice([0, 4, 8][i], [4, 8, 9][i])
                        .map(([k, v]) => (
                          <option key={k} value={k}>
                            {v}
                          </option>
                        ))}
                    </optgroup>
                  ),
                )}
              </select>
            </label>
            {period && field('period', 'Date range', periods)}
            {period && f.period === 'custom' && dates()}
            {ledger &&
              field('kind', 'Transaction type', {
                all: 'All types',
                income: 'Income',
                expense: 'Expense',
                refund: 'Refund',
                transfer: 'Transfer',
                spending: 'Expenses and refunds',
              })}
            {plans &&
              field('status', 'Goals and loans', {
                all: 'All statuses',
                active: 'Active',
                complete: 'Completed',
              })}
            {sections.includes('forecast') &&
              field('horizon', 'Forecast horizon', {
                '1': '1 month',
                '3': '3 months',
                '6': '6 months',
              })}
          </div>
          {f.type === 'custom' && (
            <fieldset>
              <legend>Include sections</legend>
              <div className="report-fields">
                {entries.slice(0, -1).map(([k, v]) => (
                  <label key={k}>
                    <input
                      type="checkbox"
                      checked={sections.includes(k)}
                      onChange={() => update({ sections: toggle(sections, k) })}
                    />
                    {v}
                  </label>
                ))}
              </div>
            </fieldset>
          )}
          {ledger && (
            <div className="report-fields">
              {(['accounts', 'categories'] as const).map((k) => (
                <details key={k}>
                  <summary>
                    {f[k].length || 'All'} {k}
                  </summary>
                  <div className="choices">
                    <button type="button" onClick={() => update({ [k]: [] })}>
                      Use all {k}
                    </button>
                    {options.data[k].map((x) => (
                      <label key={x.id}>
                        <input
                          type="checkbox"
                          checked={f[k].includes(x.id)}
                          disabled={f[k].length >= 30 && !f[k].includes(x.id)}
                          onChange={() => update({ [k]: toggle(f[k], x.id) })}
                        />
                        {x.name} · {x.kind}
                      </label>
                    ))}
                  </div>
                </details>
              ))}
              {sections.includes('summary') && (
                <label>
                  <input
                    type="checkbox"
                    checked={f.compare}
                    onChange={() => update({ compare: !f.compare })}
                  />
                  Choose comparison dates
                </label>
              )}
              {sections.includes('summary') && f.compare && dates(true)}
            </div>
          )}
          <p>
            {period
              ? 'Filters apply to recorded activity. Budgets use whole months. '
              : ''}
            Balances and plans in the position, goals and loan sections are
            current. Forecasts look ahead.
          </p>
          <div className="spread">
            <button type="button" onClick={() => update(initial)}>
              Reset filters
            </button>
            <button className="generate" disabled={!sections.length}>
              <Files size={17} />
              Generate report
            </button>
          </div>
        </fieldset>
      </form>
      {error && <p role="alert">{error}</p>}
      <div role="status">
        {busy
          ? 'Preparing ' + busy + '…'
          : doc
            ? 'Preview ready · ' + doc.generated
            : ''}
      </div>
      {!doc && !busy && !error && (
        <div className="surface report-empty">
          <FileText size={32} />
          <h2>Report preview</h2>Generate a report to review totals, tables and
          download options.
        </div>
      )}
      {doc && (
        <>
          <section className="surface">
            <div className="spread">
              <h2>{doc.title}</h2>
              <fieldset disabled={!!busy} className="item">
                <button onClick={() => run('pdf')}>
                  <FileText size={16} />
                  Download PDF
                </button>
                <button onClick={() => run('csv')}>
                  <FileSpreadsheet size={16} />
                  Export CSV
                </button>
                <button onClick={() => run('print')}>
                  <Printer size={16} />
                  Print PDF
                </button>
              </fieldset>
            </div>
            <strong>
              {displayDate(doc.start)} – {displayDate(doc.end)} · {doc.coverage}
            </strong>
            <p>{doc.scope}</p>
            <div className="report-fields">
              {Object.entries(doc.cards).map(([k, v]) => (
                <article key={k}>
                  {k.replace(/ INR$| %$/, '')}
                  <strong>{formatCell(v, k)}</strong>
                </article>
              ))}
            </div>
          </section>
          {pages > 1 && (
            <fieldset className="spread" disabled={!!busy}>
              <button
                disabled={page === 1}
                onClick={() => run('page', page - 1)}
              >
                Previous
              </button>
              Page {page} of {pages} · Downloads include all pages
              <button
                disabled={page === pages}
                onClick={() => run('page', page + 1)}
              >
                Next
              </button>
            </fieldset>
          )}
          {doc.tables.map((b, i) => (
            <Section key={b.title + i} b={b} />
          ))}
        </>
      )}
    </div>
  )
}
