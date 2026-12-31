import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { ChevronLeft, ChevronRight } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Chart } from '../dashboard/Chart'
import { monthLabel, drill } from '../dashboard/model'
import { displayDate, inr, paise, validMoney } from '../ledger/model'
import { Severity } from './Severity'
import { Bills } from './Bills'
import {
  jump,
  money,
  useBudget,
  useWrite,
  type Data,
  type Row,
  type Write,
} from './model'
import '../dashboard/finance.css'
import './budget.css'

function Meter({ row }: { row: Row }) {
  return (
    <div className="grid gap-2" data-level={row.status}>
      <div className="spread">
        <b>{row.status}</b>
        <strong>{row.percent !== null && row.percent + '%'}</strong>
      </div>
      {row.amount && (
        <progress
          aria-label={row.name || 'Overall utilization'}
          value={Math.max(0, Math.min(100, Number(row.percent)))}
          max={100}
        />
      )}
    </div>
  )
}

function Editor({ d, w, close }: { d: Data; w: Write; close: () => void }) {
  const r = d.report
  const [amount, setAmount] = useState(r.amount || '')
  const [values, set] = useState<Record<string, string>>(
    Object.fromEntries(
      r.rows.filter((x) => x.amount).map((x) => [x.id, x.amount!]),
    ),
  )
  const previous = d.history.find((x) => x.month < r.month)
  const allocated = Object.values(values).reduce(
    (a, v) => (validMoney(v) ? a + paise(v) : a),
    0n,
  )
  const over = validMoney(amount) && allocated > paise(amount)
  return (
    <form
      className="surface grid gap-4"
      onSubmit={async (e) => {
        e.preventDefault()
        const limits = d.categories
          .filter((c) => values[c.id])
          .map((c) => ({ category: c.id, amount: values[c.id] }))
        if (
          await w.save(
            'months/' +
              (r.id || crypto.randomUUID()) +
              '?revision=' +
              r.revision,
            'PUT',
            { month: r.month, amount, limits },
            'Monthly budget saved',
          )
        )
          close()
      }}
    >
      <div className="spread">
        <h2>Plan {monthLabel(r.month)}</h2>
        {previous && (
          <button
            className="action"
            type="button"
            onClick={() => {
              setAmount(previous.amount)
              set(previous.limits)
            }}
          >
            Copy {monthLabel(previous.month)}
          </button>
        )}
      </div>
      <label>
        Monthly limit (₹)
        <input
          required
          type="number"
          step=".01"
          min=".01"
          value={amount}
          onChange={(e) => setAmount(e.target.value)}
        />
      </label>
      <p>
        Category limits share the monthly total. Leave blank to track without a
        limit.
      </p>
      <div className="bpGrid">
        {d.categories.map((c) => (
          <label key={c.id}>
            {c.name}
            <input
              type="number"
              step=".01"
              min=".01"
              value={values[c.id] || ''}
              onChange={(e) => set({ ...values, [c.id]: e.target.value })}
            />
          </label>
        ))}
      </div>
      {over && (
        <p className="bpRisk" role="alert">
          Category limits exceed the overall budget.
        </p>
      )}
      <div className="spread">
        <Button type="submit" disabled={w.busy}>
          Save budget
        </Button>
        <button type="button" onClick={close}>
          Cancel
        </button>
        {r.id && (
          <button
            type="button"
            disabled={w.busy}
            onClick={async () => {
              if (
                confirm(
                  'Archive this budget? Transactions will remain unchanged.',
                ) &&
                (await w.save(
                  'months/' + r.id + '?revision=' + r.revision,
                  'DELETE',
                  undefined,
                  'Budget archived',
                ))
              )
                close()
            }}
          >
            Archive budget
          </button>
        )}
      </div>
    </form>
  )
}

function Overview({ d }: { d: Data }) {
  const r = d.report
  const highest = r.rows.find((x) => x.amount)
  const increase = r.rows
    .filter((x) => Number(x.increase) > 0)
    .sort((a, b) => Number(b.increase) - Number(a.increase))[0]
  const links = r.daily.map((x) => drill(r.month, x.day, '', '', 'spending'))
  const upcoming = d.bills.filter((b) => !b.paused && b.due)
  const alerts = d.alerts.filter((n) => n.path === '/budgets')
  return (
    <>
      {!r.amount && (
        <p className="surface">
          Set a monthly limit to see remaining funds and category warnings. You
          can still track actual spending and plan bills.
        </p>
      )}
      <div className="bpGrid">
        {[
          ['Monthly budget', money(r.amount)],
          ['Actual net spending', inr(r.spent)],
          ['Remaining', money(r.remaining)],
          ['Daily allowance', money(r.allowance)],
          ['Month-end estimate', money(r.projection)],
          ['Overspent', money(r.over)],
          ['Categories to review', r.attention],
          ['Unpaid bills this month', inr(r.planned)],
        ].map(([k, v]) => (
          <article className="surface" key={k}>
            <span className="muted">{k}</span>
            <strong className="block text-lg">{v}</strong>
          </article>
        ))}
      </div>
      <article className="surface">
        <Meter row={r} />
        <p className="muted mt-2">
          Unbudgeted spending {inr(r.unbudgeted)} ·{' '}
          {Number(r.unallocated) < 0 ? 'Overallocated' : 'Unallocated'}{' '}
          {money(r.unallocated?.replace('-', '') ?? null)}
        </p>
        {Number(r.unallocated) < 0 && (
          <p className="bpRisk">Category limits exceed the monthly budget.</p>
        )}
      </article>
      <div className="bpPair">
        {r.daily.length > 1 ? (
          <Chart
            title="Cumulative spending vs plan"
            labels={r.daily.map((x) => displayDate(x.day).slice(0, 5))}
            type="scatter"
            lines={[
              { name: 'Actual', values: r.daily.map((x) => x.actual), links },
              ...(r.amount
                ? [{ name: 'Plan', values: r.daily.map((x) => x.plan), links }]
                : []),
            ]}
          />
        ) : (
          <article className="surface">
            <h2>Spending trend</h2>Daily comparisons appear after two days.
          </article>
        )}
        <article className="surface grid content-start gap-3">
          <h2>Spending insights</h2>
          <p>
            Net pace {money(r.pace)} / day · Allowance includes today for open
            months.
          </p>
          {highest && (
            <p>
              Highest utilization · {highest.name} {highest.percent}%
            </p>
          )}
          <p>
            {r.previous
              ? 'Previous period through ' +
                displayDate(r.comparison_end) +
                ' · ' +
                inr(r.previous)
              : 'No comparable activity last month.'}
          </p>
          {increase && (
            <p>
              Largest increase · {increase.name} +{money(increase.increase)}
            </p>
          )}
          {r.expected && (
            <p>
              Estimated remaining {money(r.expected)} · Projected excess{' '}
              {money(r.estimated_over)}
            </p>
          )}
          <details open>
            <summary>How estimates work</summary>
            <p>
              {r.reason} {r.coverage} spending{' '}
              {r.coverage === 1 ? 'day' : 'days'} in {r.elapsed} elapsed days.
              Link recorded bills to avoid counting them as unpaid. Missing
              entries can distort pace.
            </p>
          </details>
        </article>
      </div>
      {r.month === d.today.slice(0, 8) + '01' && (
        <div className="bpPair">
          <article className="surface">
            <h2>Active budget alerts</h2>
            {alerts.length
              ? alerts.map((n) => (
                  <p key={n.id}>
                    <Severity event={n.event} />
                    {n.message}
                  </p>
                ))
              : 'No visible warnings.'}
          </article>
          <article className="surface">
            <h2>Next payments</h2>
            {upcoming.length
              ? upcoming.slice(0, 4).map((b) => (
                  <p key={b.id}>
                    {b.name} · {inr(b.amount)} · {displayDate(b.due!)}
                  </p>
                ))
              : 'No scheduled payments.'}
          </article>
        </div>
      )}
    </>
  )
}

export default function Budgets() {
  const [params, set] = useSearchParams()
  const month = params.get('month') || ''
  const tab = params.get('tab') || 'Overview'
  const { data: d, isError, refetch } = useBudget(month)
  const w = useWrite()
  const [editing, edit] = useState(false)
  if (isError)
    return (
      <p role="alert">
        Could not load budgets. <button onClick={() => refetch()}>Retry</button>{' '}
        <Link to="/budgets">Current month</Link>
      </p>
    )
  if (!d) return <p role="status">Checking budgets…</p>
  const r = d.report
  const go = (m: string, t = 'Overview') => {
    edit(false)
    set(m === r.month && !month ? { tab: t } : { month: m, tab: t })
  }
  return (
    <section className="finance bp">
      <div className="spread">
        <div>
          <span className="eyebrow">Spending plan</span>
          <h1>Budgets</h1>
        </div>
        {tab !== 'Bills' && (
          <div className="spread">
            <button
              aria-label="Previous month"
              onClick={() => go(jump(r.month, -1))}
            >
              <ChevronLeft />
            </button>
            <input
              aria-label="Budget month"
              type="month"
              value={r.month.slice(0, 7)}
              onChange={(e) => e.target.value && go(e.target.value + '-01')}
            />
            <button
              aria-label="Next month"
              onClick={() => go(jump(r.month, 1))}
            >
              <ChevronRight />
            </button>
            {!editing && (
              <Button onClick={() => edit(true)}>
                {r.amount ? 'Edit budget' : 'Create budget'}
              </Button>
            )}
          </div>
        )}
      </div>
      <div className="flex gap-2 flex-wrap">
        {['Overview', 'Categories', 'Bills', 'History'].map((t) => (
          <button
            className="bpTab"
            key={t}
            aria-pressed={!editing && tab === t}
            onClick={() => go(r.month, t)}
          >
            {t}
          </button>
        ))}
      </div>
      {w.message && <p role="status">{w.message}</p>}
      {editing ? (
        <Editor d={d} w={w} close={() => edit(false)} />
      ) : tab === 'Bills' ? (
        <Bills d={d} w={w} />
      ) : tab === 'Categories' ? (
        <>
          <p>
            Unbudgeted {inr(r.unbudgeted)} · Negative net spending means refunds
            exceeded purchases this month.
          </p>
          {!r.rows.length && <p>No spending or limits for this month.</p>}
          <div className="bpPair">
            {r.rows.map((x) => (
              <article className="surface grid gap-2" key={x.id || 'none'}>
                <h2>{x.name}</h2>
                <Meter row={x} />
                <p>
                  {inr(x.spent)} spent · {money(x.amount)} allocated
                </p>
                {x.amount && (
                  <p>
                    {money(x.remaining)} left · {money(x.over)} overspent
                  </p>
                )}
                {x.count > 0 && (
                  <Link
                    className="action"
                    to={drill(
                      r.month,
                      r.end < d.today ? r.end : d.today,
                      '',
                      x.id || '',
                      'spending',
                      !x.id,
                    )}
                  >
                    View transactions ({x.count}) ↗
                  </Link>
                )}
              </article>
            ))}
          </div>
        </>
      ) : tab === 'History' ? (
        <article className="surface">
          <h2>Budget history & plans</h2>
          {!d.history.length && 'No saved months.'}
          {d.history.map((h) => (
            <button
              className="item w-full"
              key={h.month}
              onClick={() => go(h.month)}
            >
              <strong>{monthLabel(h.month)}</strong>
              {h.month > d.today ? 'Planned' : inr(h.spent) + ' spent'} ·{' '}
              {inr(h.amount)} budget ↗
            </button>
          ))}
        </article>
      ) : (
        <Overview d={d} />
      )}
    </section>
  )
}
