import { useState } from 'react'
import { Link } from 'react-router'
import { useQuery } from '@tanstack/react-query'
import { Plus, Calculator, ShieldCheck, Target, Landmark } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { useSession } from '../identity/Session'
import { authenticated } from '../identity/firebase'
import { inr, displayDate } from '../ledger/model'
import { format } from '../dashboard/model'
import { Chart } from '../dashboard/Chart'
import { PlanEditor } from './Editor'
import type { Plans, Draft, Loan, Goal } from './model'
import './planning.css'

type Open = (draft: Draft) => void
export function Progress({ value, label }: { value: string; label: string }) {
  return (
    <div className="meter">
      <progress max="100" aria-label={label} value={Number(value)} />
      <b>{value}%</b>
    </div>
  )
}
function Facts({ items }: { items: Record<string, string | number> }) {
  return (
    <dl className="facts">
      {Object.entries(items).map(([name, value]) => (
        <div key={name}>
          <dt>{name}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  )
}
function GoalCard({ g, open, today }: { g: Goal; open: Open; today: string }) {
  const done = g.status === 'Completed'
  return (
    <article className="surface planCard">
      <div className="spread">
        <div>
          <p className="eyebrow">{g.priority} priority</p>
          <h2>{g.name}</h2>
        </div>
        <span
          className={
            'pill ' + (g.status === 'Behind schedule' ? 'problem' : '')
          }
        >
          {g.status}
        </span>
      </div>
      <div>
        <strong>{inr(g.allocated)}</strong> of {inr(g.target)}
        <Progress value={g.progress} label={g.name + ' funding'} />
      </div>
      <Facts
        items={{
          Remaining: inr(g.gap),
          'Target date': displayDate(g.deadline),
          'Planned monthly': inr(g.monthly),
          'Required monthly': inr(g.required),
          'Estimated finish': done
            ? 'Funded'
            : g.eta
              ? displayDate(g.eta)
              : 'No estimate',
        }}
      />
      {g.deadline <= today && !done && (
        <p className="problem">
          Target {g.deadline === today ? 'due today' : 'overdue'}. The full gap
          is due now.
        </p>
      )}
      {!g.archived && (
        <div className="actions">
          {!done && (
            <Button onClick={() => open({ mode: 'contribute', goal: g })}>
              Contribute
            </Button>
          )}
          {Number(g.allocated) > 0 && (
            <button onClick={() => open({ mode: 'withdraw', goal: g })}>
              Withdraw
            </button>
          )}
          {!done && (
            <button onClick={() => open({ mode: 'complete', goal: g })}>
              Complete goal
            </button>
          )}
          <button onClick={() => open({ mode: 'goal', goal: g })}>
            Edit goal
          </button>
          <button onClick={() => open({ mode: 'archive', goal: g })}>
            Archive
          </button>
        </div>
      )}
      {g.archived && (
        <small>Historical amounts at archive. Funds released.</small>
      )}
      <details>
        <summary>Allocation history ({g.history.length})</summary>
        {!g.history.length && <small>No contributions yet.</small>}
        {g.history.map((p, i) => (
          <div key={i} className="item">
            {displayDate(p.date)} ·{' '}
            {Number(p.amount) > 0 ? 'Contribution' : 'Withdrawal'}
            <b>{inr(p.amount)}</b>
          </div>
        ))}
        {!g.archived && Number(g.allocated) > 0 && (
          <small>
            Archiving releases these earmarks. Withdrawing from a funded goal
            reopens it.
          </small>
        )}
      </details>
    </article>
  )
}
function Emergency({ d, open }: { d: Plans; open: Open }) {
  const r = d.reserve
  const source = d.profile_date
    ? 'profile · ' + displayDate(d.profile_date)
    : 'profile unavailable'
  return (
    <section id="reserve" className="surface planCard">
      <div className="spread">
        <h2 className="flex gap-2">
          <ShieldCheck />
          Emergency fund
        </h2>
        <button className="action" onClick={() => open({ mode: 'reserve' })}>
          {r ? 'Edit reserve' : 'Set up reserve'}
        </button>
      </div>
      {r ? (
        <>
          <strong>
            {r.coverage == null
              ? 'Coverage unavailable'
              : r.coverage + ' months covered'}
          </strong>
          <p>
            {inr(r.funded)} funded · {r.months} months planned{' '}
            {r.target && ' · Fixed target selected'}
          </p>
          {r.progress != null && (
            <Progress label="Emergency funding" value={r.progress} />
          )}
          <Facts
            items={{
              Designated: inr(r.designated),
              Target: format(r.required),
              Gap: format(r.gap),
              'Monthly obligations': format(r.outflows),
              'Saving plan': inr(r.monthly),
              'Time to target':
                r.eta == null
                  ? 'No estimate'
                  : r.eta
                    ? r.eta + ' months'
                    : 'Funded',
            }}
          />
          {r.coverage == null && (
            <small>
              Coverage needs known essentials and debt with a positive combined
              cost.
            </small>
          )}
        </>
      ) : (
        <p>
          Designate liquid funds separately from goals. Choose a coverage period
          and review your monthly costs.
        </p>
      )}
      <div className="item">
        Monthly essentials<b>{format(r?.essential ?? d.essential)}</b>
        <small>
          {r?.essential != null
            ? 'Your override'
            : d.actual != null
              ? 'Recorded · last month’s classified essentials'
              : 'Estimate · ' + source}
        </small>
      </div>
      <div className="item">
        Mandatory debt<b>{format(r?.debt ?? d.debt)}</b>
        <small>
          {r?.debt != null
            ? 'Your override'
            : d.loans.length
              ? 'Tracked monthly instalments'
              : 'Estimate · ' + source}
        </small>
      </div>
      <details>
        <summary>How coverage works</summary>Funded reserve divided by
        essentials and required debt. Review incomplete classifications and
        include other commitments in the override. Estimates replace automatic
        values.
      </details>
    </section>
  )
}
function LoanCard({ l, open, d }: { l: Loan; open: Open; d: Plans }) {
  const due = l.due
  const id = 'schedule-' + l.id
  const link = '/loans#' + id
  return (
    <article className="surface planCard loanCard">
      <div className="spread">
        <div>
          <p className="eyebrow">
            {l.rate == null ? 'Rate unknown' : Number(l.rate) + '% per year'} ·{' '}
            {l.tenure} months
          </p>
          <h2>{l.name}</h2>
        </div>
        <span className="pill">
          {!due
            ? 'Paid off'
            : due < d.today
              ? 'Overdue'
              : due === d.today
                ? 'Due today'
                : 'Active'}
        </span>
      </div>
      <div>
        <strong>{inr(l.outstanding)}</strong> outstanding of {inr(l.principal)}
        <Progress value={l.progress} label={l.name + ' repaid'} />
      </div>
      <div className="loanBody">
        <div className="planStack">
          <Facts
            items={{
              'Monthly EMI': inr(l.emi),
              'Remaining EMIs': l.count,
              'Next due': due ? displayDate(due) : 'None',
              'Due amount': inr(l.due_amount),
              'Total interest': format(l.interest),
              'Total repayment': format(l.total),
              'Interest paid': inr(l.paid_interest),
              'First repayment': displayDate(l.start),
            }}
          />
          <small>
            Totals include payments and projections from the initial outstanding
            balance of {inr(l.opening)}.{' '}
            {l.rate == null
              ? 'A known rate is needed to project interest.'
              : 'Final instalment adjusts for rounding.'}
          </small>
          {!l.archived && (
            <div className="actions">
              {due &&
                d.accounts.length > 0 &&
                (due <= d.today ? (
                  <Button onClick={() => open({ mode: 'repay', loan: l })}>
                    Record repayment
                  </Button>
                ) : (
                  <Button onClick={() => open({ mode: 'prepay', loan: l })}>
                    Prepay principal
                  </Button>
                ))}
              {due && !d.accounts.length && (
                <Link to="/accounts">Add a liquid account to pay</Link>
              )}
              <button onClick={() => open({ mode: 'loan', loan: l })}>
                Edit loan
              </button>
              {(!due || !l.history.length) && (
                <button onClick={() => open({ mode: 'archive', loan: l })}>
                  Archive
                </button>
              )}
            </div>
          )}
        </div>
        {l.total && Number(l.total) > 0 && (
          <Chart
            type="pie"
            title="Principal vs interest"
            center="Total"
            total={l.total}
            labels={['Principal', 'Interest']}
            lines={[
              {
                name: 'Repayment',
                values: [l.opening, l.interest],
                links: [link, link],
              },
            ]}
          />
        )}
      </div>
      <div id={id}>
        <details>
          <summary>Projected amortization ({l.schedule.length})</summary>
          {!l.schedule.length ? (
            <small>
              {due ? 'Rate required for projection.' : 'No instalments left.'}
            </small>
          ) : (
            <div className="schedule" tabIndex={0}>
              <table>
                <thead>
                  <tr>
                    {['Due', 'Payment', 'Principal', 'Interest', 'Balance'].map(
                      (k) => (
                        <th key={k}>{k}</th>
                      ),
                    )}
                  </tr>
                </thead>
                <tbody>
                  {l.schedule.map((p) => (
                    <tr key={p.date}>
                      <td>{displayDate(p.date)}</td>
                      {[p.amount, p.principal, p.interest, p.balance].map(
                        (v, i) => (
                          <td
                            key={i}
                            data-heading={
                              ['Payment', 'Principal', 'Interest', 'Balance'][i]
                            }
                          >
                            {inr(v)}
                          </td>
                        ),
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </details>
        <details>
          <summary>Recorded payments ({l.history.length})</summary>
          {!l.history.length && <small>No actual payments yet.</small>}
          {l.history.map((p, i) => (
            <div className="item" key={i}>
              {displayDate(p.date)} · {p.prepay ? 'Prepayment' : 'Instalment'}
              <b>{inr(p.amount)}</b>
              <small>
                Principal {inr(p.principal)} · Interest {inr(p.interest)}
              </small>
            </div>
          ))}
        </details>
      </div>
    </article>
  )
}

export default function Planning({ loans }: { loans: boolean }) {
  const { user } = useSession()
  const {
    data: d,
    isError,
    refetch,
    isFetching,
  } = useQuery({
    queryKey: ['planning', user!.uid],
    queryFn: () => authenticated<Plans>(user!, '/planning', 'GET'),
    retry: 1,
    gcTime: 0,
    refetchOnWindowFocus: false,
  })
  const [draft, open] = useState<Draft>()
  const [notice, notify] = useState('')
  const [archive, toggle] = useState(false)
  if (isError)
    return (
      <div role="alert">
        Unable to load plans. <Button onClick={() => refetch()}>Retry</Button>
      </div>
    )
  if (!d) return <p role="status">Loading your plans…</p>
  const goals = d.goals.filter((g) => g.archived === archive)
  const debts = d.loans
    .filter((l) => l.archived === archive)
    .sort((a, b) => (a.due ?? 'z').localeCompare(b.due ?? 'z'))
  const next = d.loans
    .filter((l) => !l.archived && l.due)
    .map((l) => l.due!)
    .sort()[0]
  const metrics = loans
    ? [
        [
          'Outstanding',
          inr(d.outstanding),
          'Unpaid principal on tracked loans.',
        ],
        [
          'Monthly EMI',
          inr(d.commitment),
          'Monthly commitments exclude paid-off loans.',
        ],
        [
          'Next due',
          next ? displayDate(next) : 'None',
          'Earliest unsettled payment.',
        ],
        [
          'Active loans',
          String(d.loans.filter((l) => l.due && !l.archived).length),
          'Loans with outstanding principal.',
        ],
      ]
    : [
        [
          'Free to allocate',
          inr(d.available),
          'Liquid balances less goals and designated reserves.',
        ],
        [
          'Eligible liquid',
          inr(d.liquid),
          'Active bank, cash and wallet balances including negatives.',
        ],
        ['Goal savings', inr(d.allocated), 'Earmarks across all goals.'],
        [
          'Monthly surplus',
          inr(d.surplus),
          'This month’s income less net expenses.',
        ],
      ]
  const Icon = loans ? Landmark : Target
  return (
    <div className="finance planning">
      <div className="spread">
        <div>
          <p className="eyebrow">As of {displayDate(d.today)}</p>
          <h1>{loans ? 'Loans & EMI' : 'Savings & Goals'}</h1>
        </div>
        <div className="actions">
          {loans && (
            <button onClick={() => open({ mode: 'calculator' })}>
              <Calculator /> EMI calculator
            </button>
          )}
          <Button onClick={() => open({ mode: loans ? 'loan' : 'goal' })}>
            <Plus />
            {loans ? 'Add loan' : 'Add goal'}
          </Button>
        </div>
      </div>
      {isFetching ? (
        <p role="status">Refreshing balances…</p>
      ) : (
        notice && (
          <p className="callout" role="status">
            {notice}
          </p>
        )
      )}
      <div className="metrics">
        {metrics.map(([name, value, tip], i) => (
          <article className="surface" key={name}>
            <button className="term" aria-describedby={'meaning' + i}>
              {name} ⓘ
              <span role="tooltip" id={'meaning' + i}>
                {tip}
              </span>
            </button>
            <strong>{value}</strong>
          </article>
        ))}
      </div>
      {!loans && Number(d.available) < 0 && (
        <p role="alert" className="problem callout">
          Funding shortfall {inr(d.available.slice(1))}. Review your cash
          balances and release earmarks.
        </p>
      )}
      <div className="spread">
        <h2 className="flex gap-2">
          <Icon />
          {archive ? 'Archived' : loans ? 'Repayment plans' : 'Your goals'}
        </h2>
        <button className="action" onClick={() => toggle(!archive)}>
          {archive ? 'Show current' : 'View archive'}
        </button>
      </div>
      {loans ? (
        <>
          <p className="muted">
            Fixed monthly estimates · Pay scheduled instalments from their due
            date. Earlier payments reduce principal directly.
          </p>
          <div className="planGrid">
            {debts.map((l) => (
              <LoanCard key={l.id} l={l} open={open} d={d} />
            ))}
          </div>
          {!debts.length && (
            <p className="surface">
              {archive
                ? 'No archived loans.'
                : 'No loans tracked. Try the calculator without saving or add an existing loan.'}
            </p>
          )}
        </>
      ) : (
        <div className="pair">
          <div className="planStack">
            {goals.map((g) => (
              <GoalCard key={g.id} g={g} open={open} today={d.today} />
            ))}
            {!goals.length && (
              <p className="surface">
                {archive
                  ? 'No archived goals.'
                  : 'Create a goal and set aside money from your existing balances. No expense is posted.'}
              </p>
            )}
            {!archive && Number(d.liquid) > 0 && Number(d.available) >= 0 && (
              <Chart
                type="pie"
                title="Liquid savings"
                center="Eligible"
                total={d.liquid}
                labels={['Free', 'Goals', 'Reserve']}
                lines={[
                  {
                    name: 'Savings',
                    values: [
                      d.available,
                      d.allocated,
                      d.reserve?.designated ?? '0.00',
                    ],
                    links: ['/accounts', '/savings', '/savings#reserve'],
                  },
                ]}
              />
            )}
          </div>
          <Emergency d={d} open={open} />
        </div>
      )}
      {draft && (
        <PlanEditor
          data={d}
          draft={draft}
          close={() => open(undefined)}
          saved={(msg) => {
            open(undefined)
            notify(msg)
            void refetch()
          }}
        />
      )}
    </div>
  )
}
