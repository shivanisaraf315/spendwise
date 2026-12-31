import { useState } from 'react'
import { Link } from 'react-router'
import { useQuery } from '@tanstack/react-query'
import { ArrowLeft, CalendarDays, TriangleAlert } from 'lucide-react'
import { useSession } from '../identity/Session'
import { authenticated } from '../identity/firebase'
import { Chart } from '../dashboard/Chart'
import { monthLabel } from '../dashboard/model'
import { displayDate, inr } from '../ledger/model'
import {
  method,
  money,
  type Amount,
  type Model,
  type Outlook,
  type Period,
} from './model'
import '../dashboard/finance.css'
import './forecast.css'

function Plot({
  title,
  labels,
  series,
  axis = 'Month',
  bars = false,
}: {
  title: string
  labels: string[]
  series: Record<string, Amount[]>
  axis?: string
  bars?: boolean
}) {
  return (
    <Chart
      title={title}
      type={bars || labels.length === 1 ? 'bar' : 'scatter'}
      simulation
      forecastAxis={axis}
      labels={labels}
      lines={Object.entries(series).map(([name, values]) => ({
        name,
        values,
        links: [],
      }))}
    />
  )
}
const explanations: Record<string, string> = {
  Median:
    'The median repeats the middle value of past months (the average of the middle two for an even count). It assumes no trend.',
  'Last month':
    'The naive method repeats the last closed month because it assumes that level continues.',
  Mean: 'Each month uses the same average of the eligible history.',
  'Three-month mean':
    'Each month uses the same average of the three latest closed months.',
  'Last year': 'Each estimate uses the corresponding month last year.',
  'Linear trend':
    'A line fitted to earlier months extends the estimated monthly change forward.',
}

export function Breakdown({ p }: { p: Period }) {
  return (
    <details className="mt-3">
      <summary>Calculation breakdown</summary>
      <p className="muted my-2">
        Cash outflow combines unscheduled spending, recurring bills and the full
        EMI. Principal repays debt. Only interest counts toward expenses.
      </p>
      {Object.entries({
        'Opening liquid balance': p.opening,
        'Projected income': p.income,
        'Unscheduled spending': p.unscheduled,
        'Scheduled recurring bills': p.bills,
        'Total EMI': p.emi,
        'EMI principal': p.principal,
        'EMI interest': p.interest,
        'Forecast expenses': p.expenses,
        'Total cash outflow': p.outflow,
        'Savings capacity': p.capacity,
        'Closing liquid balance': p.closing,
      }).map(([name, value]) => (
        <div key={name} className="item">
          <span>{name}</span>
          <b>{money(value)}</b>
        </div>
      ))}
      {p.interest === null && (
        <p>
          The interest split is unknown. Cash outflow still includes the full
          payment.
        </p>
      )}
      <p className="muted mt-2">
        Closing balance equals opening balance plus income minus cash outflow.
        Savings capacity is the positive part of net cash flow and stays in the
        balance.
      </p>
    </details>
  )
}

export function Evidence({ name, m }: { name: string; m: Model }) {
  return (
    <article className="surface">
      <h2>{name}</h2>
      <p>
        {m.months} consecutive months · {method(m)}
      </p>
      {m.method && <p className="mt-2">{explanations[m.method]}</p>}
      {m.folds > 0 && m.folds <= 3 && (
        <p className="mt-2 font-semibold">
          Limited validation. Only {m.folds} historical{' '}
          {m.folds === 1 ? 'month was' : 'months were'} tested. One unusual
          month can change the selection.
        </p>
      )}
      {m.pattern && <p className="mt-2">{m.pattern}</p>}
      {m.folds > 0 && (
        <>
          <p className="muted my-2">
            Average historical miss (MAE) {inr(m.scores[m.method!].mae)}
          </p>
          <details>
            <summary>Compare methods</summary>
            <div className="overflow-auto">
              <table>
                <thead>
                  <tr>
                    <th>Method</th>
                    <th>MAE</th>
                    <th>RMSE</th>
                    <th>WAPE</th>
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(m.scores).map(([k, s]) => (
                    <tr key={k}>
                      <th>
                        {k}
                        {m.method === k ? ' ✓' : ''}
                      </th>
                      <td>{inr(s.mae)}</td>
                      <td>{inr(s.rmse)}</td>
                      <td>{s.wape === null ? 'N/A' : s.wape + '%'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
        </>
      )}
    </article>
  )
}

function Highlights({ d }: { d: Outlook }) {
  const [all, show] = useState(false)
  if (!d.alerts.length) return null
  return (
    <article className="surface">
      <h2 className="flex items-center gap-2">
        <TriangleAlert size={18} />
        Projected risks · {d.alerts.length}
      </h2>
      {(all ? d.alerts : d.alerts.slice(0, 3)).map((a, i) => (
        <div className="item" key={i}>
          <span>
            {displayDate(a.month)} · {a.label}
          </span>
          <strong className="fcLoss">{money(a.gap)} gap</strong>
        </div>
      ))}
      {d.alerts.length > 3 && (
        <button className="action" onClick={() => show(!all)}>
          {all ? 'Show fewer' : 'View all risks'}
        </button>
      )}
      <small>
        Estimates ranked by gap. Related warnings can describe the same
        shortfall.
      </small>
    </article>
  )
}

function Review({ d }: { d: Outlook }) {
  const [hidden, dismiss] = useState<number[]>([])
  const visible = d.review
    .map((f, id) => ({ ...f, id }))
    .filter((f) => !hidden.includes(f.id))
  const points = visible.filter((f) => f.unit === 'INR').slice(0, 10)
  return (
    <>
      <article className="surface">
        <h2>Activity worth checking</h2>
        <p>
          Review suggestions only. Amounts are compared with the category median
          after ten comparable records. A possible duplicate shares a date,
          account, category, type, description and amount. Nothing changes in
          your ledger.
        </p>
        {!visible.length && (
          <p className="muted mt-3">
            No visible suggestions. Sparse categories are excluded.
          </p>
        )}
        {hidden.length > 0 && (
          <button className="action" onClick={() => dismiss([])}>
            Restore dismissed suggestions
          </button>
        )}
      </article>
      {points.length > 0 && (
        <Plot
          bars
          axis="Observation"
          title="Flagged amounts vs typical"
          labels={points.map((f) => displayDate(f.date) + ' · ' + (f.id + 1))}
          series={{
            Observed: points.map((f) => String(f.actual)),
            Typical: points.map((f) => f.typical),
          }}
        />
      )}
      {visible.map((f) => (
        <article key={f.id} className="surface">
          <div className="spread">
            <strong>
              {f.label} · {f.name}
            </strong>
            <button
              className="action"
              onClick={() => dismiss([...hidden, f.id])}
            >
              Dismiss
            </button>
          </div>
          <p>
            {displayDate(f.date)} ·{' '}
            {f.unit === 'INR' ? money(String(f.actual)) : f.actual} vs median{' '}
            {f.unit === 'INR' ? money(f.typical) : Number(f.typical)} across{' '}
            {f.samples} prior{' '}
            {f.label.startsWith('Monthly') ||
            f.label.startsWith('Category') ||
            f.unit === 'count'
              ? 'months'
              : 'entries'}
            .
          </p>
        </article>
      ))}
      <Link to="/transactions" className="action">
        Review transactions
      </Link>
    </>
  )
}

function Results({ d }: { d: Outlook }) {
  const [tab, change] = useState('Outlook')
  const [category, pick] = useState(0)
  const periods = d.months
  const labels = periods.map((p) => monthLabel(p.month))
  const first = periods[0],
    last = periods[periods.length - 1]
  const past = d.history.slice(-6)
  const c = d.categories[category] ?? d.categories[0]
  const metrics = [
    ['Income · ' + labels[0], first.income],
    ['Net expenses · ' + labels[0], first.expenses],
    ['Savings capacity · ' + labels[0], first.capacity],
    ['Closing cash · ' + labels.at(-1), last.closing],
  ] as const
  return (
    <>
      <div className="fcNav">
        {['Outlook', 'Cash flow', 'Savings', 'Review', 'Methods'].map((t) => (
          <button key={t} aria-pressed={tab === t} onClick={() => change(t)}>
            {t}
            {t === 'Review' ? ' (' + d.review.length + ')' : ''}
          </button>
        ))}
      </div>
      {tab === 'Outlook' && (
        <>
          <div className="fcSummary">
            {metrics.map(([k, v]) => (
              <article key={k} className="surface">
                <p className="muted">{k}</p>
                <strong className={Number(v) < 0 ? 'fcLoss' : ''}>
                  {money(v)}
                </strong>
              </article>
            ))}
          </div>
          <div className="surface fcContext">
            <strong>History through {monthLabel(past.at(-1)!.month)}</strong>
            <p>
              Spending · {method(d.expense)} Income · {method(d.income)}
            </p>
            <p>
              Estimates assume recorded months are complete. Gaps restart
              coverage. Check Methods before relying on projections.
            </p>
          </div>
          <Highlights d={d} />
          <div className="fcPair">
            <Plot
              title="Expense history and outlook"
              labels={[
                ...past.map((x) => monthLabel(x.month)),
                monthLabel(d.today),
                ...labels,
              ]}
              series={{
                Recorded: [
                  ...past.map((x) => x.spent),
                  null,
                  ...periods.map(() => null),
                ],
                Forecast: [
                  ...past.map(() => null),
                  null,
                  ...periods.map((x) => x.expenses),
                ],
              }}
            />
            <Plot
              title="Projected income and expenses"
              bars
              labels={labels}
              series={{
                Income: periods.map((x) => x.income),
                Expenses: periods.map((x) => x.expenses),
              }}
            />
          </div>
          <article className="surface">
            <div className="spread">
              <h2>Category outlook</h2>
              {c && (
                <select
                  aria-label="Forecast category"
                  value={category}
                  onChange={(e) => pick(Number(e.target.value))}
                >
                  {d.categories.map((v, i) => (
                    <option value={i} key={i}>
                      {v.name}
                    </option>
                  ))}
                </select>
              )}
            </div>
            {c ? (
              <>
                <p>
                  {method(c)} · Category estimates are independent. They may not
                  sum to the monthly model.
                </p>
                <Plot
                  labels={labels}
                  title={c.name}
                  series={{ Forecast: c.total }}
                />
                <Evidence name="Category evidence" m={c} />
              </>
            ) : (
              <p>
                Record spending in the same category for three consecutive
                closed months to see a category forecast.
              </p>
            )}
          </article>
          <article className="surface">
            <h2>Recorded months</h2>
            {past.map((p) => (
              <div key={p.month} className="item">
                <strong>{monthLabel(p.month)}</strong>
                <span>Income {money(p.income)}</span>
                <span>Expenses {money(p.spent)}</span>
              </div>
            ))}
          </article>
        </>
      )}
      {tab === 'Cash flow' && (
        <>
          <article className="surface">
            <h2>Opening estimate · {labels[0]}</h2>
            <p>
              Liquid funds {money(d.liquid)} less {money(d.bridge)} for
              outstanding cards ({money(d.card)}) and unpaid obligations through
              this month = {money(d.opening)}.
            </p>
            <p className="muted">
              No additional unscheduled activity assumed before next month.
              Future card purchases are settled in their purchase month. Check
              actual payment dates.
            </p>
            <p>
              Stable income component {money(d.stable)} · Already included in
              total income. Other income may vary.
            </p>
          </article>
          <Plot
            title="Closing liquid balance"
            labels={labels}
            series={{ Balance: periods.map((x) => x.closing) }}
          />
          <div className="fcPair">
            {periods.map((p) => (
              <article className="surface" key={p.month}>
                <h2>{monthLabel(p.month)}</h2>
                {Object.entries({
                  'Estimated income': p.income,
                  'Cash outflow': p.outflow,
                  'Net cash flow': p.flow,
                  'Closing cash': p.closing,
                  'Expense budget': p.budget,
                }).map(([name, v]) => (
                  <div key={name} className="item">
                    <span>{name}</span>
                    <b className={Number(v) < 0 ? 'fcLoss' : ''}>{money(v)}</b>
                  </div>
                ))}
                <Breakdown p={p} />
              </article>
            ))}
          </div>
          <article className="surface">
            <h2>Scheduled and overdue</h2>
            {!d.scheduled.length && 'No unpaid commitments in this window.'}
            {d.scheduled.map((x, i) => (
              <div className="item" key={i}>
                <span>
                  {displayDate(x.date)} · {x.kind} · {x.name}
                </span>
                <b>{money(x.amount)}</b>
              </div>
            ))}
            <Link className="action" to="/budgets?tab=Bills">
              Manage bills
            </Link>
          </article>
        </>
      )}
      {tab === 'Savings' && (
        <>
          <Plot
            title="Monthly savings capacity"
            labels={labels}
            series={{
              Capacity: periods.map((x) => x.capacity),
              'Goal funding': periods.map((x) => x.goals),
            }}
          />
          <article className="surface">
            <h2>Emergency reserve · target {money(d.reserve_target)}</h2>
            <p>
              Positive monthly cash flow sets capacity. After protecting
              existing allocations, reserve contributions come first, then goals
              by priority and deadline. Earmarks stay in liquid cash.
            </p>
            {periods.map((p) => (
              <div key={p.month} className="py-3 border-b">
                <b>
                  {monthLabel(p.month)} · {money(p.reserve)} reserved
                </b>
                <p>
                  {p.coverage === null
                    ? 'Coverage unavailable'
                    : p.coverage + ' months of essential costs and debt'}
                </p>
                {p.change !== null && (
                  <p>
                    Capacity change {money(p.change)} · Income change{' '}
                    {money(p.income_change)} · Outflow change{' '}
                    {money(p.outflow_change)}
                  </p>
                )}
              </div>
            ))}
          </article>
          <article className="surface">
            <h2>Goal timing</h2>
            {!d.goals.length && 'No open goals.'}
            {d.goals.map((g, i) => (
              <div key={i} className="py-2">
                <strong>
                  {g.name} ·{' '}
                  {g.delay
                    ? 'Possible delay'
                    : g.eta
                      ? 'Projected completion'
                      : 'Completion unresolved'}
                </strong>
                <p>
                  Target {displayDate(g.deadline)} · At planned rate{' '}
                  {g.planned ? displayDate(g.planned) : 'unavailable'} · With
                  projected cash{' '}
                  {g.eta ? displayDate(g.eta) : 'unavailable in this window'}
                </p>
                {last.closing !== null && (
                  <p>{money(g.gap)} still needed at horizon end</p>
                )}
              </div>
            ))}
            <Link className="action" to="/savings">
              Manage savings
            </Link>
          </article>
        </>
      )}
      {tab === 'Review' && <Review d={d} />}
      {tab === 'Methods' && (
        <>
          <div className="fcPair">
            <Evidence name="Unscheduled spending" m={d.expense} />
            <Evidence name="Income" m={d.income} />
          </div>
          <article className="surface grid gap-3">
            <h2>How to read this forecast</h2>
            <p>
              This month is still in progress. Training on a partial month could
              make income or spending look unusually low. Missing activity
              restarts the count for that series.
            </p>
            <p>
              Three consecutive closed months allow an exploratory median. Model
              comparisons start at four months. Five months give two historical
              checks. Six months allow comparison of the latest three-month
              average with the previous three. Linear trend enters at nine
              months and seasonal comparison at 36.
            </p>
            <p>
              Each check estimates a past month using only earlier records. MAE
              (mean absolute error) is the average miss in rupees, ignoring
              direction. We choose the lowest MAE. Ties use RMSE (root mean
              square error), which gives larger misses more weight. WAPE
              (weighted absolute percentage error) shows total absolute misses
              as a percentage of total absolute activity. It is unavailable when
              that activity is zero.
            </p>
            <p>
              These errors describe historical one-month checks before future
              commitments. They cannot tell you how accurate future predictions
              will be. Longer projections are more uncertain. A flat estimate
              can still produce different totals when bills or instalments
              change.
            </p>
            <p>
              Linked payments are excluded from estimated unscheduled spending.{' '}
              {Number(d.overlap) > 0 && (
                <>
                  Matching recurring purchases reduce that estimate by up to{' '}
                  {money(d.overlap)} before scheduled bills are added.{' '}
                </>
              )}
              Check renamed or unlinked bills for overlap. Outflows include full
              instalments. Expenses include only their interest and are
              unavailable when the split is unknown.
            </p>
            <p>
              Stable income uses the median of recurring descriptions over three
              months with at most 10% spread. It is part of the total model.
              Amount reviews use the larger of half the median magnitude or
              4.4478 median absolute deviations. Dismissals last for this view.
            </p>
          </article>
        </>
      )}
    </>
  )
}

export default function Forecast() {
  const { user } = useSession()
  const [horizon, set] = useState(3)
  const q = useQuery({
    queryKey: ['forecast', user!.uid, horizon],
    queryFn: () =>
      authenticated<Outlook>(user!, '/forecast?horizon=' + horizon, 'GET'),
    gcTime: 0,
    retry: 1,
    refetchOnWindowFocus: false,
  })
  return (
    <section className="finance fc">
      <div className="spread">
        <div>
          <Link
            className="action inline-flex gap-2 items-center"
            to="/analytics"
          >
            <ArrowLeft size={16} /> Analytics
          </Link>
          <h1>Financial outlook</h1>
          <p className="muted">
            Estimates for the next full months · All accounts
          </p>
        </div>
        <label className="period">
          <CalendarDays />
          <select
            aria-label="Forecast horizon"
            value={horizon}
            onChange={(e) => set(Number(e.target.value))}
          >
            {[1, 3, 6].map((n) => (
              <option key={n} value={n}>
                {n} {n === 1 ? 'month' : 'months'}
              </option>
            ))}
          </select>
        </label>
      </div>
      {q.isError ? (
        <p role="alert">
          Could not load forecasts.{' '}
          <button className="action" onClick={() => q.refetch()}>
            Retry
          </button>
        </p>
      ) : q.data ? (
        <Results d={q.data} />
      ) : (
        <p role="status">Checking coverage and comparing models…</p>
      )}
    </section>
  )
}
