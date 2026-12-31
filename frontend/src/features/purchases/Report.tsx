import { useState, useSyncExternalStore } from 'react'
import { Button } from '@/components/ui/button'
import { Chart } from '../dashboard/Chart'
import { format } from '../dashboard/model'
import { displayDate } from '../ledger/model'
import { methods, type Option, type Result, type Purchase } from './model'

import {
  Breakdown,
  Projection,
  Protection,
  Risk,
  tone,
  verdictTone,
} from './Insights'
const months = (n: string | null) => (n == null ? 'N/A' : n + ' mo')
const desktop = window.matchMedia('(min-width: 650px)')
function subscribe(change: () => void) {
  desktop.addEventListener('change', change)
  return () => desktop.removeEventListener('change', change)
}
export function Compare({
  rows,
  ranked = false,
}: {
  ranked?: boolean
  rows: { name: string; o: Option }[]
}) {
  const expanded = useSyncExternalStore(subscribe, () => desktop.matches)
  return (
    <div className="labCompare">
      {rows.map(({ name, o }, i) => (
        <div key={i}>
          <h3>{name}</h3>
          <small>{methods[o.method]}</small>
          <strong>{format(o.cost)}</strong>
          <b className={'optionStatus ' + verdictTone(o)}>
            {o.verdict} · {o.sustainability}
          </b>
          {ranked &&
            o.highlights.map((label) => (
              <span key={label} className="labBadge">
                {label}
              </span>
            ))}
          <details open={expanded}>
            <summary>Cost and protection</summary>
            {Object.entries({
              Upfront: o.upfront,
              'Monthly EMI': o.emi,
              Interest: o.interest,
              Processing: o.fee,
              'Financing cost': o.financing,
              'Liquid left': o.post,
              Surplus: o.surplus,
              'Extra reserve': o.extra,
              'Funding gap': o.gap,
            }).map(([k, v]) => (
              <p key={k}>
                {k} <b className={tone(v)}>{format(v)}</b>
              </p>
            ))}
            <p>
              Coverage <b>{months(o.coverage)}</b>
            </p>
            <p>
              Goal risk{' '}
              <b>
                {o.delays.join(', ') ||
                  (o.goal_risk ? 'Yes' : 'None identified')}
              </b>
            </p>
          </details>
          <details>
            <summary>Why this decision?</summary>
            {o.reasons.map((r) => (
              <p key={r}>{r}</p>
            ))}
            {o.risks.map((r) => (
              <p key={r}>{r}</p>
            ))}
          </details>
        </div>
      ))}
    </div>
  )
}

export function Report({
  notice,
  result,
  o,
  p,
  busy,
  calculate,
  save,
}: {
  notice: string
  result: Result
  o: Option
  p: Purchase
  busy: boolean
  calculate: (p: Purchase) => void
  save: () => void
}) {
  const [chart, select] = useState('Monthly surplus')
  const c = result.context
  const chartNames = [
    'Monthly surplus',
    ...(result.options.length > 1 ? ['Total cost'] : []),
    ...(o.schedule.length ? ['Financing'] : []),
    'Projected savings',
  ]
  const samples = o.path.filter(
    (_, i, a) => i % Math.ceil(a.length / 30) === 0 || i === a.length - 1,
  )
  const cost = chart === 'Total cost',
    pie = chart === 'Financing',
    trend = chart === 'Projected savings'
  const values = cost
    ? result.options.map((x) => x.cost)
    : pie
      ? [o.principal, o.interest]
      : trend
        ? samples.map((x) => x.headroom)
        : [c.disposable, o.surplus]
  const names = cost
    ? result.options.map((x) => methods[x.method])
    : pie
      ? ['Principal', 'Interest']
      : trend
        ? samples.map((x) => displayDate(x.date))
        : ['Before', 'After']
  return (
    <>
      <div className="labStack" id="assessment" tabIndex={-1}>
        <article className="surface">
          <div className="spread">
            <p className="eyebrow">
              {methods[o.method]} · {displayDate(p.planned)}
            </p>
            <Button disabled={busy} onClick={save}>
              Save scenario
            </Button>
          </div>
          {notice && <p role="status">{notice}</p>}
          <Risk o={o} />
          {o.reasons.map((r) => (
            <p key={r}>{r}</p>
          ))}
          <div className="labFields">
            {[
              [
                'Liquid balance',
                format(c.values.liquid),
                format(o.post),
                'After holding card debt and making the upfront payment',
              ],
              [
                'Monthly surplus',
                format(c.disposable),
                format(o.surplus),
                'Income less expenses and debt payments, before goal contributions',
              ],
              [
                'Accessible liquidity coverage',
                months(c.potential),
                months(o.coverage),
                'Months of essential costs and debt covered by liquidity outside goals',
              ],
              [
                'Debt to income',
                format(c.dti, true),
                format(o.dti, true),
                'Monthly debt payments divided by income, including the proposed EMI',
              ],
            ].map(([k, b, a, t]) => (
              <div className="labMetric" key={k}>
                <button className="term">
                  {k} ⓘ<span role="tooltip">{t}</span>
                </button>
                <strong
                  className={k === 'Monthly surplus' ? tone(o.surplus) : ''}
                >
                  {a}
                </strong>
                <small>Before {b}</small>
              </div>
            ))}
          </div>
          <p>
            Through {displayDate(o.end)}, the smallest projected cushion above
            protected funds is{' '}
            <b className={tone(o.minimum)}>{format(o.minimum)}</b>.
          </p>
          <ul>
            {o.risks.map((r) => (
              <li key={r}>{r}</li>
            ))}
          </ul>
          <Breakdown c={c} o={o} />
        </article>
        <article className="surface">
          <h2>Wait and save</h2>
          <div className="item">
            Additional funds needed{' '}
            <b className={Number(o.gap) ? 'labLoss text-lg' : ''}>
              {format(o.gap)}
            </b>
          </div>
          <div className="item">
            Monthly capacity after goals <b>{format(c.capacity)}</b>
          </div>
          <div className="item">
            Cash price limit on selected date <b>{format(c.cash_limit)}</b>
          </div>
          <div className="item">
            Earliest liquidity-feasible date{' '}
            <b>{o.earliest ? displayDate(o.earliest) : 'Unconfirmed'}</b>
          </div>
          <div className="item">
            Earliest sustainable date{' '}
            <b>
              {o.sustainable
                ? displayDate(o.sustainable)
                : 'None within outlook'}
            </b>
          </div>
          <p>
            Liquidity checks every dated balance. Sustainability also requires
            recurring income to cover instalments and remaining goals.
          </p>
          {o.later && (
            <p>
              Waiting {o.wait} months from today passes the liquidity check. The
              full schedule shifts with the purchase date, including which
              payments overlap existing loans and goals.
            </p>
          )}
          {Number(c.capacity) <= 0 && (
            <p>
              No current saving capacity. Any improvement depends on scheduled
              changes.
            </p>
          )}
          <ul>
            {o.actions.map((r) => (
              <li key={r}>{r}</li>
            ))}
          </ul>
          <div className="spread labActions">
            <button
              disabled={busy}
              onClick={() => calculate({ ...p, planned: c.today })}
            >
              Try today
            </button>
            {o.later && o.later !== p.planned && (
              <button
                disabled={busy}
                onClick={() => calculate({ ...p, planned: o.later! })}
              >
                Try suggested date · {displayDate(o.later)}
              </button>
            )}
            {o.sustainable &&
              o.sustainable > p.planned &&
              o.sustainable !== o.later && (
                <button
                  disabled={busy}
                  onClick={() => calculate({ ...p, planned: o.sustainable! })}
                >
                  Try sustainable date · {displayDate(o.sustainable)}
                </button>
              )}
            {Number(c.cash_limit) > 0 &&
              Number(c.cash_limit) < Number(p.price) && (
                <button
                  disabled={busy}
                  onClick={() =>
                    calculate({
                      ...p,
                      method: 'cash',
                      down: '0',
                      price: c.cash_limit,
                    })
                  }
                >
                  Try cash limit
                </button>
              )}
            <button
              onClick={() =>
                document
                  .querySelector<HTMLInputElement>(
                    '#purchase input[name=price]',
                  )
                  ?.focus()
              }
            >
              Adjust price or terms
            </button>
          </div>
        </article>
      </div>
      <Projection c={c} o={o} />
      {result.options.length > 1 ? (
        <article className="surface wide">
          <h2>Compare payment options</h2>
          <p>
            Less upfront preserves cash today. Compare fees and interest with
            the monthly burden. Highlights rank each measure independently.
          </p>
          <Compare
            ranked
            rows={result.options.map((x) => ({
              o: x,
              name:
                x.method === 'cash'
                  ? 'Cash'
                  : x.method === 'emi'
                    ? 'EMI'
                    : 'Split',
            }))}
          />
          <small>
            Total cost includes other upfront charges of {format(p.charges)}.
            Compare interest as well as instalments.
          </small>
        </article>
      ) : (
        <p className="callout wide">
          Add a rate and term under Compare with EMI to see financing costs.
        </p>
      )}
      <div className="wide labAnalysis">
        <article className="surface">
          <label>
            Explore projections
            <select value={chart} onChange={(e) => select(e.target.value)}>
              {chartNames.map((n) => (
                <option key={n}>{n}</option>
              ))}
            </select>
          </label>
          <Chart
            simulation
            title={trend ? 'Savings above protected balances' : chart}
            type={trend ? 'scatter' : pie ? 'pie' : 'bar'}
            labels={names}
            lines={[{ name: chart, values, links: [] }]}
          />
          {trend && (
            <small>
              Sampled balances after commitments. Negative values indicate
              shortfalls.
            </small>
          )}
        </article>
        <article className="surface">
          <h2>Protection and goals</h2>
          <Protection c={c} o={o} linked={!!p.goal} />
          <p>
            Possible delays ·{' '}
            {o.delays.join(', ') ||
              (o.goal_risk ? 'Reserved funds at risk' : 'None identified')}
          </p>
          {!!o.schedule.length && (
            <details>
              <summary>Repayment schedule · {o.schedule.length} months</summary>
              <div className="labSchedule">
                {o.schedule.map((r) => (
                  <div key={r.date} className="item">
                    {displayDate(r.date)}
                    <b>{format(r.amount)}</b>
                    <small>
                      Principal {format(r.principal)} · Interest{' '}
                      {format(r.interest)} · Remaining {format(r.balance)}
                    </small>
                  </div>
                ))}
              </div>
            </details>
          )}
        </article>
      </div>
    </>
  )
}
