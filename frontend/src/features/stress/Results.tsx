import { useState } from 'react'
import {
  TriangleAlert,
  ShieldCheck,
  CheckCircle2,
  CircleDashed,
} from 'lucide-react'
import { Chart } from '../dashboard/Chart'
import { format } from '../dashboard/model'
import { displayDate } from '../ledger/model'
import {
  recoveryLabel,
  runwayText,
  warningClass,
  columns,
  steps,
  type Plan,
  type Report,
  type Row,
} from './model'
const when = (d: string | null) => (d ? displayDate(d) : 'Not observed')
export function Comparison({
  plans,
  standard = false,
}: {
  standard?: boolean
  plans: [string, Plan][]
}) {
  return (
    <div className="stressCompare">
      {plans.map(([title, p], i) => (
        <div
          key={i}
          data-plan={standard ? ['normal', 'stress', 'adjusted'][i] : undefined}
        >
          <h3>{title}</h3>
          <strong>{runwayText(p)}</strong>
          <small>Runway</small>
          {Object.entries({
            'Peak unpaid': p.peak,
            'Gross reserve draws': p.used,
            'Worst recurring deficit': p.worst,
            'Closing liquid': p.rows.at(-1)!.closing,
          }).map(([k, v]) => (
            <p key={k}>
              {k}
              <b
                className={warningClass(
                  k === 'Peak unpaid'
                    ? 'peak'
                    : k === 'Worst recurring deficit'
                      ? 'deficit'
                      : '',
                  v,
                )}
              >
                {format(v)}
              </b>
            </p>
          ))}
          <p>
            Full recovery<b>{recoveryLabel(p, 'full')}</b>
          </p>
        </div>
      ))}
    </div>
  )
}
function Graph({ p, r }: { p: Plan; r: Report }) {
  const [view, set] = useState('Liquid balance')
  const line = (name: string, plan: Plan, key: keyof typeof columns) => ({
    name,
    values: plan.rows.map((row) => row[key]),
    links: [],
  })
  const charts: Record<string, ReturnType<typeof line>[]> = {
    'Liquid balance': [
      line('Liquid', p, 'closing'),
      line('Unallocated', p, 'free'),
    ],
    'Monthly cash flow': [
      line('Normal', r.normal, 'net'),
      line('Stress', r.stress, 'net'),
    ],
    'Reserve depletion': [
      line('Remaining', p, 'reserve'),
      line('Drawn', p, 'reserve_used'),
    ],
    'Income and obligations': [
      line('Income', p, 'income'),
      line('Required', p, 'obligations'),
    ],
    'Recovery timeline': [
      line('Liquid', p, 'closing'),
      line('Unpaid', p, 'unpaid'),
      { name: 'Before shock', values: p.rows.map(() => p.pre), links: [] },
    ],
    'Adjusted impact': [
      line('Adjusted', r.adjusted, 'closing'),
      line('Stress', r.stress, 'closing'),
    ],
  }
  const basis =
    view === 'Monthly cash flow'
      ? r.stress
      : view === 'Adjusted impact'
        ? r.adjusted
        : p
  return (
    <article className="surface">
      <label>
        Explore projections
        <select name="chart" value={view} onChange={(e) => set(e.target.value)}>
          {Object.keys(charts).map((k) => (
            <option key={k}>{k}</option>
          ))}
        </select>
      </label>
      <Chart
        title={view}
        type={basis.rows.length === 1 ? 'bar' : 'scatter'}
        simulation
        labels={basis.rows.map((x) => displayDate(x.date))}
        lines={charts[view]}
        timeline={{
          dates: basis.rows.map((x) => x.date),
          events: basis.rows.map((x) => x.markers),
        }}
      />
      <details>
        <summary>Event markers · cycle ending</summary>
        {basis.rows
          .filter((x) => x.markers.length)
          .map((x) => (
            <p key={x.date}>
              {displayDate(x.date)} · {x.markers.join(' · ')}
            </p>
          ))}
      </details>
    </article>
  )
}
function Breakdown({ rows }: { rows: Row[] }) {
  const keys = Object.keys(columns) as (keyof typeof columns)[]
  return (
    <details className="surface wide projectionTable">
      <summary>Monthly financial breakdown · {rows.length} months</summary>
      <p>
        Each cycle begins on today's monthly anniversary. Costs and repayments
        are cash requirements. Interest shown is part of the calculated new EMI.
        Allocating savings moves money within liquid funds. Unpaid amounts carry
        forward until covered.
      </p>
      <div tabIndex={0} role="region" aria-label="Monthly stress projection">
        <table>
          <thead>
            <tr>
              <th>Cycle ending</th>
              {keys.map((k) => (
                <th key={k}>{columns[k]}</th>
              ))}
              <th>Reserve cover (mo)</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((x, i) => (
              <tr key={x.date}>
                <th>
                  {i + 1} · {displayDate(x.date)}
                </th>
                {keys.map((k) => (
                  <td key={k} className={warningClass(k, x[k])}>
                    {format(x[k])}
                  </td>
                ))}
                <td>{x.coverage ?? 'N/A'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  )
}
export function Results({ r }: { r: Report }) {
  const [mode, choose] = useState<'stress' | 'adjusted' | 'normal'>('stress')
  const p = r[mode],
    last = p.rows.at(-1)!,
    danger = !!p.first_gap || p.status.startsWith('High'),
    stable = p.status.startsWith('Financially')
  const delta = r.changes
  return (
    <>
      <article className="surface">
        <div className="spread labActions">
          {(['normal', 'stress', 'adjusted'] as const).map((k) => (
            <button
              type="button"
              key={k}
              aria-pressed={mode === k}
              onClick={() => choose(k)}
            >
              {k === 'normal'
                ? 'Normal'
                : k === 'stress'
                  ? 'Stressed'
                  : 'Adjusted'}
            </button>
          ))}
        </div>
        <div
          className={
            'assessmentBox ' +
            (danger ? 'labDanger' : stable ? 'labPass' : 'labCaution')
          }
        >
          <h2 className="verdict">
            {stable ? <ShieldCheck /> : <TriangleAlert />}
            {p.status}
          </h2>
          {p.reasons.map((t) => (
            <p key={t}>{t}</p>
          ))}
        </div>
        <div className="labFields">
          {[
            ['Financial runway', runwayText(p)],
            ['Peak funding gap', format(p.peak)],
            ['Gross reserve draws', format(p.used)],
            ['Worst monthly deficit', format(p.worst)],
          ].map(([k, v]) => (
            <div key={k} className="labMetric">
              <small>{k}</small>
              <strong
                className={
                  k === 'Peak funding gap'
                    ? warningClass('peak', p.peak)
                    : k === 'Worst monthly deficit'
                      ? warningClass('deficit', p.worst)
                      : ''
                }
              >
                {v}
              </strong>
            </div>
          ))}
        </div>
        <div className="item">
          First cycle under pressure <b>{when(p.first_pressure)}</b>
        </div>
        <div className="item">
          First unpaid obligation{' '}
          <b className={p.first_gap ? 'labLoss' : ''}>
            {p.first_gap ? when(p.first_gap) : 'No arrears incurred'}
          </b>
        </div>
        <div className="item">
          Essential or emergency gap{' '}
          <b className={p.essential_gap ? 'labLoss' : ''}>
            {p.essential_gap ? when(p.essential_gap) : 'Covered'}
          </b>
        </div>
        <div className="item">
          Debt repayment gap{' '}
          <b className={p.debt_gap ? 'labLoss' : ''}>
            {p.debt_gap ? when(p.debt_gap) : 'Covered'}
          </b>
        </div>
        <details>
          <summary>Funding sequence and reserve protection</summary>
          <p>
            Use {format(p.unallocated)} unrestricted funds first (
            {p.free_runway} months within this outlook), then up to{' '}
            {format(p.initial_reserve)} designated reserve. Total accessible at
            opening is {format(p.accessible)}. Card debt settles once. Other
            goal money stays protected.
          </p>
          {p.protected_runway && (
            <p>
              With all goal allocations protected · {p.protected_runway} months.
            </p>
          )}
          <p>
            Gross draws count each withdrawal, even if later replenished.
            Refills use available surplus and do not add income.
          </p>
          <p>
            Reserve first used · {when(p.first_use)}
            <br />
            Below required target · {when(p.breach)}
            <br />
            Depleted · {when(p.depleted)}
          </p>
          <p>
            Remaining {format(last.reserve)} · {last.coverage ?? 'Unknown'}{' '}
            months of essential costs and debt. End target gap{' '}
            {format(last.breach)}.
          </p>
          <p>
            Event costs less reimbursements within this outlook ·{' '}
            {format(p.shock_cost)}. Peak unpaid is the minimum extra opening
            cash needed at the projected spending pace, holding goal allocations
            fixed.
          </p>
        </details>
        <ul>
          {p.actions.map((t) => (
            <li key={t}>{t}</li>
          ))}
        </ul>
      </article>
      <Graph r={r} p={p} />
      <article className="surface">
        <h2>Recovery milestones</h2>
        {p.no_recovery ? (
          <p>
            <CheckCircle2 size={16} /> No recovery needed
          </p>
        ) : (
          <>
            <p>
              After the last disruption, compare against {format(p.pre)} in
              pre-event liquid funds.
            </p>
            {(Object.keys(steps) as (keyof typeof steps)[]).map((k) => (
              <div key={k} className="item">
                <span>
                  {p.milestones[k] || (k === 'paid' && !p.first_gap) ? (
                    <CheckCircle2 size={16} />
                  ) : (
                    <CircleDashed size={16} />
                  )}{' '}
                  {steps[k]}
                </span>
                <b>{recoveryLabel(p, k)}</b>
              </div>
            ))}
            {!p.milestones.full && (
              <p>
                {p.ongoing
                  ? 'The disruption continues through this outlook. Extend the period or set an end date.'
                  : 'Recovery requires every condition in the same month. Review outstanding gaps, recurring income and goal funding.'}
              </p>
            )}
          </>
        )}
        <details open={!!p.goals.length}>
          <summary>Goals affected ({p.goals.length})</summary>
          {p.goals.map((g, i) => (
            <p key={i}>
              <b>{g.name}</b> {g.released ? ' · funds released' : ''}
              {g.paused ? ' · paused' : ''}
              <br />
              Target {when(g.deadline ?? null)} / At planned rate {when(g.expected)} · Projected {when(g.projected)}
            </p>
          ))}
          {!p.goals.length && <p>No projected delays.</p>}
        </details>
      </article>
      <Breakdown rows={p.rows} />
      <article className="surface wide">
        <h2>Compare responses</h2>
        <Comparison
          standard
          plans={[
            ['Normal', r.normal],
            ['Stressed', r.stress],
            ['Adjusted', r.adjusted],
          ]}
        />
        {!!r.impacts.length && (
          <details>
            <summary>Impact of each adjustment</summary>
            <p>
              Each change builds on the previous row. Positive changes improve
              the result.
            </p>
            {r.impacts.map((x) => (
              <p key={x.label}>
                <b>{x.label}</b> · Runway {x.runway} mo · Gap reduced{' '}
                {format(x.peak)} · Deficit reduced {format(x.worst)} · Reserve
                saved {format(x.used)} · Recovery{' '}
                {x.faster == null ? 'unavailable' : x.faster + ' mo faster'}
              </p>
            ))}
          </details>
        )}
        <h3>Change from stressed to adjusted</h3>
        <p>
          Positive values mean improvement. Runway is capped at the selected
          horizon.
        </p>
        {Object.entries({
          'Runway gained': delta.runway + ' mo',
          'Funding gap reduced': format(delta.peak),
          'Worst deficit reduced': format(delta.worst),
          'Reserve draws avoided': format(delta.used),
          'Recovery accelerated':
            delta.faster == null ? 'Dates unavailable' : delta.faster + ' mo',
        }).map(([name, v]) => (
          <div key={name} className="item">
            {name}
            <b className={v.includes('-') ? 'labLoss' : ''}>{v}</b>
          </div>
        ))}
      </article>
    </>
  )
}
