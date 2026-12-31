import { TriangleAlert, ShieldCheck } from 'lucide-react'
import { displayDate } from '../ledger/model'
import { format } from '../dashboard/model'
import { type Context, type Option, type Month, keys, labels } from './model'

export const tone = (x: string) => (Number(x) < 0 ? 'labLoss' : '')
export const verdictTone = (o: Option) =>
  Number(o.gap) > 0 || o.deficit_months
    ? 'labDanger'
    : o.verdict === 'Affordable'
      ? 'labPass'
      : 'labCaution'
export function MoneyRows({ items }: { items: Record<string, string> }) {
  return (
    <>
      {Object.entries(items).map(([name, v]) => (
        <div key={name} className="item">
          {name}
          <b className={tone(v)}>{format(v)}</b>
        </div>
      ))}
    </>
  )
}
export function Risk({ o }: { o: Option }) {
  const warn =
    Number(o.gap) > 0 || !!o.deficit_months || Number(o.after_goals) < 0
  return (
    <div className={'assessmentBox ' + verdictTone(o)}>
      <h2 className="verdict">
        {warn ? <TriangleAlert /> : <ShieldCheck />}
        {o.verdict}
      </h2>
      <b>{o.sustainability}</b>
      <p>
        Upfront check · {o.immediate ? 'Pass' : 'Shortfall'} <br />
        Protected balances through {displayDate(o.end)} ·{' '}
        {Number(o.gap) ? 'Funding gap ' + format(o.gap) : 'Covered'}
      </p>
      {!!o.deficit_months && (
        <>
          <strong className="labLoss">
            {format(o.deficit)} monthly deficit at purchase
          </strong>
          <p>
            Repayments and living costs rely on savings. Over {o.deficit_months}{' '}
            deficit months through {displayDate(o.last_deficit!)}, the projected
            draw is <b>{format(o.drawdown)}</b> before goals and{' '}
            <b>{format(o.committed_draw)}</b> including planned contributions
            across the outlook.
          </p>
          {o.runway != null && (
            <small>
              At the initial deficit alone, unrestricted funds cover {o.runway}{' '}
              full months. This simple ratio excludes future goal contributions
              and payment changes. Check the dated minimum below.
            </small>
          )}
          <p>
            Close the monthly gap by reducing the instalment or recurring
            spending by {format(o.deficit)} before goals.
          </p>
        </>
      )}
    </div>
  )
}
export function Breakdown({ c, o }: { c: Context; o: Option }) {
  return (
    <details>
      <summary>How we calculated your surplus</summary>
      {c.actual && (
        <>
          <h3>Dashboard · recorded month to date</h3>
          <p>
            {format(c.actual.income)} income − {format(c.actual.expenses)} net
            economic expenses = <b>{format(c.actual.surplus)}</b>. Refunds
            reduce spending. Loan interest is an expense. Principal repayments
            move cash and reduce debt.
          </p>
          <MoneyRows
            items={{
              'Income adjustment': c.bridge.income,
              'Replace actual expenses with recurring living costs':
                c.bridge.expenses,
              'Subtract monthly debt payments': '-' + c.values.debt,
              'Total change from dashboard': c.bridge.difference,
            }}
          />
        </>
      )}
      <h3>Monthly cash plan · before purchase</h3>
      <p>
        {format(c.values.income)} income − {format(c.values.essential)}{' '}
        essentials − {format(c.values.discretionary)} discretionary −{' '}
        {format(c.values.debt)} debt = <b>{format(c.disposable)}</b>.
      </p>
      <p>
        Debt includes {format(c.tracked)} tracked plus {format(c.estimated)}{' '}
        additional estimates. A total debt estimate includes tracked loans. At
        purchase, existing payments are {format(o.debt)} and the new payment is{' '}
        {format(o.emi)}.
      </p>
      {c.releases.map(([date, value], i) => (
        <p key={i}>
          {format(value)} monthly commitment ends after {displayDate(date)}.
        </p>
      ))}
      {keys.map((k) => (
        <div className="item" key={k}>
          {labels[k]} ·{' '}
          {c.sources[k] === 'Profile estimate'
            ? 'Onboarding profile'
            : c.sources[k] === 'Reserve estimate'
              ? 'Emergency fund override'
              : c.sources[k]}
          <b>
            {k === 'months'
              ? c.values[k]
              : k === 'reserve'
                ? format(c.target)
                : format(c.values[k])}
          </b>
        </div>
      ))}
      <p>
        The median uses the middle of the last three complete monthly totals.
        Missing or unclassified spending needs an estimate. Transfers and card
        repayments are excluded.
      </p>
      <p>
        Liquid funds less {format(c.cards)} cards, {format(c.allocated)} goal
        savings and {format(c.floor)} emergency protection leave{' '}
        {format(c.free)} unallocated.
      </p>
    </details>
  )
}
const columns: Partial<Record<keyof Month, string>> = {
  opening: 'Opening available',
  income: 'Income',
  expenses: 'Living expenses',
  loans: 'Loan payments',
  allocations: 'Goal allocations',
  net: 'Monthly available savings',
  balance: 'Closing liquid',
  reserve: 'Reserve',
  protected: 'All protected',
  linked: 'Linked savings',
  capacity: 'Purchase capacity',
  gap: 'Gap if bought then',
}
export function Projection({ c, o }: { c: Context; o: Option }) {
  const cols = Object.entries(columns) as [keyof Month, string][]
  return (
    <details className="wide surface projectionTable">
      <summary>Month-by-month projection · why the date changes</summary>
      <p>
        Before purchase, income less living costs, loan payments and goal
        allocations gives monthly available savings. Loan payments stop at
        payoff and goal contributions stop at target. Reserve changes also
        affect capacity.
      </p>
      <p>
        Closing liquid includes earmarks. Capacity subtracts protected funds and
        adds back only linked savings. The gap tests the full purchase,
        including subsequent instalments and the chosen account limit. A zero
        gap can still mean dependence on savings.
      </p>
      <div tabIndex={0} role="region" aria-label="Monthly cash projection">
        <table>
          <thead>
            <tr>
              <th>Month ending</th>
              {cols.map(([k, label]) => (
                <th key={k}>{label}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {c.projection.map((r) => (
              <tr key={r.date}>
                <th>
                  {displayDate(r.date)}
                  {r.date === o.earliest && ' · Liquid'}
                  {r.date === o.sustainable && ' · Sustainable'}
                </th>
                {cols.map(([k]) => (
                  <td
                    key={k}
                    className={
                      k === 'gap' && Number(r[k]) ? 'labLoss' : tone(r[k])
                    }
                  >
                    {format(r[k])}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <small>
        The first row starts after holding back outstanding cards and includes
        any loan payments already due. Monthly rows are anchored to today. An
        individually selected date can fall between rows.
      </small>
    </details>
  )
}
export function Protection({
  c,
  o,
  linked,
}: {
  c: Context
  o: Option
  linked: boolean
}) {
  return (
    <>
      <p>
        Designated reserve coverage ·{' '}
        <b>
          {c.coverage ?? '—'} → {o.designated_coverage ?? '—'} months
        </b>
      </p>
      <p>
        Only designated funds backed by accessible cash count here. Accessible
        coverage also counts unallocated funds. Both exclude goal savings and
        hold back card debt.
      </p>
      <MoneyRows
        items={{
          'Designated today': c.designated,
          'Required today': c.floor,
          'Additional reserve during EMI': o.extra,
          'Required at purchase': o.required,
          'Unprotected at purchase': o.unprotected,
          'After remaining monthly goals': o.after_goals,
        }}
      />
      {Number(o.designated_gap) > 0 && (
        <p className="assessmentBox labCaution">
          <TriangleAlert size={17} /> Designated reserve below target by{' '}
          <b>{format(o.designated_gap)}</b>.{' '}
          {Number(o.shortfall) > 0
            ? 'Even accessible funds fall short by ' + format(o.shortfall) + '.'
            : 'Other accessible cash can cover the difference.'}
        </p>
      )}
      {linked && (
        <details open>
          <summary>How linked savings are used</summary>
          <MoneyRows
            items={{
              'Available today': c.linked,
              'Available at purchase': o.linked_at_purchase,
              'Applied upfront including fees': o.linked_upfront,
              'Held for future instalments': o.linked_future,
              'Still reserved after repayment': o.linked_left,
              'Cost outside linked savings': o.funding,
              'Next monthly contribution released': o.released_goal,
            }}
          />
          <p>
            Linked money covers upfront costs first, then instalments as they
            fall due. Other goals stay protected.
          </p>
        </details>
      )}
    </>
  )
}
