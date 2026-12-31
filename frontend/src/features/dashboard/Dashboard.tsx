import { lazy, Suspense } from 'react'
import { PlanSummary } from '../planning/Summary'
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import {
  ArrowDownLeft,
  ArrowUpRight,
  ArrowLeftRight,
  Wallet,
  Upload,
  Plus,
  Landmark,
  Percent,
  CreditCard,
  PiggyBank,
  CalendarDays,
  Lightbulb,
} from 'lucide-react'
import { Button } from '@/components/ui/button'
import { useSession } from '../identity/Session'
import { authenticated } from '../identity/firebase'
import { displayDate, inr } from '../ledger/model'
import { Analysis } from './Analysis'
import { accountLabel, dateForZone } from '../identity/model'
import { Chart, type Line } from './Chart'
import {
  drill,
  format,
  monthLabel,
  periods,
  type Report,
  type Metric,
} from './model'
import './finance.css'

const BudgetStrip = lazy(() => import('../budgets/Centre').then(m => ({ default: m.BudgetStrip })))

const definitions = {
  net: 'Assets less card balances at period end. Loans are shown separately.',
  income: 'Recorded income excludes transfers and refunds.',
  expenses: 'Purchases less linked refunds in this period.',
  rate: 'Economic surplus divided by income. Requires positive income.',
  surplus: 'Income less net expenses, including card purchases.',
  assets: 'Combined balances across bank, cash and wallet accounts.',
  debt: 'Outstanding positive credit card debt.',
  cash_flow: 'Change from activity in bank, cash and wallet accounts.',
}
const metrics = [
  ['net', 'Net position', Wallet],
  ['income', 'Income', ArrowDownLeft],
  ['expenses', 'Net expenses', ArrowUpRight],
  ['rate', 'Savings rate', Percent],
  ['surplus', 'Economic surplus', PiggyBank],
  ['assets', 'Asset balances', Landmark],
  ['debt', 'Card debt', CreditCard],
  ['cash_flow', 'Net cash flow', ArrowLeftRight],
] as const

export function Metrics({
  report,
}: {
  report: Pick<Report, 'changes' | 'summary' | 'previous'>
}) {
  return (
    <div className="metrics">
      {metrics.map(([key, label, Icon]) => {
        const value = report.changes[key]
        return (
          <article key={key} className={'surface metric-' + key}>
            <div className="flex items-center gap-2">
              <Icon aria-hidden="true" />
              <button
                type="button"
                className="term"
                aria-describedby={key + '-tip'}
              >
                {label} ⓘ
                <span role="tooltip" id={key + '-tip'}>
                  {definitions[key]}
                </span>
              </button>
            </div>
            <strong>{format(report.summary[key], key === 'rate')}</strong>
            {report.previous && (
              <small>
                Prior {format(report.previous[key], key === 'rate')}
                {value != null && (
                  <>
                    {' '}
                    · {Number(value) > 0 ? '+' : ''}
                    {key === 'rate' ? value + ' pp' : inr(value)}
                  </>
                )}
              </small>
            )}
          </article>
        )
      })}
    </div>
  )
}

export function Dashboard({ analytics = false }: { analytics?: boolean }) {
  const { user, profile } = useSession()
  const today = dateForZone(profile!.timezone)
  const [period, setPeriod] = useState(analytics ? 'six' : 'month')
  const [range, setRange] = useState({
    start: today.slice(0, 8) + '01',
    end: today,
  })
  const [account, setAccount] = useState('')
  const [category, setCategory] = useState('')
  const [invalid, setInvalid] = useState(false)
  const query = new URLSearchParams({
    period,
    ...(period === 'custom' ? range : {}),
    ...(account ? { account } : {}),
    ...(category ? { category } : {}),
  }).toString()
  const {
    data: r,
    isError,
    refetch,
    isFetching,
  } = useQuery({
    queryKey: ['analytics', user!.uid, query],
    queryFn: () => authenticated<Report>(user!, '/analytics?' + query, 'GET'),
    gcTime: 0,
    retry: 1,
    refetchOnWindowFocus: false,
  })
  const active = r?.accounts.some((a) => !a.archived)
  const name = accountLabel(
    profile?.display_name,
    user?.displayName,
    user?.email,
  ).name
  const greeting = r
    ? r.hour < 12
      ? 'Good morning'
      : r.hour < 17
        ? 'Good afternoon'
        : 'Good evening'
    : 'Welcome'
  return (
    <div className="finance">
      <div className="spread">
        <div>
          <p className="eyebrow">
            {analytics ? 'Financial activity' : 'Personal finance overview'}
          </p>
          <h1>
            {analytics ? 'Analytics' : greeting + (name ? ', ' + name : '')}
          </h1>
          {r && (
            <p className="muted">
              {displayDate(r.start)} – {displayDate(r.end)}
              {r.partial ? ' · Partial month included' : ''}
            </p>
          )}
        </div>
        {analytics && <Link to="/analytics/forecast" className="action">Forecasts & risks</Link>}
        <label className="period">
          <CalendarDays />
          <select
            aria-label="Period"
            value={period}
            onChange={(e) => {
              setInvalid(false)
              setPeriod(e.target.value)
            }}
          >
            {Object.entries(periods).map(([id, label]) => (
              <option value={id} key={id}>
                {label}
              </option>
            ))}
          </select>
        </label>
      </div>
      {period === 'custom' && (
        <form
          className="flex items-end gap-3 flex-wrap"
          onSubmit={(e) => {
            e.preventDefault()
            const form = new FormData(e.currentTarget)
            const start = String(form.get('start')),
              end = String(form.get('end'))
            setInvalid(start > end)
            if (start <= end) setRange({ start, end })
          }}
        >
          <label>
            From
            <input
              defaultValue={range.start}
              type="date"
              name="start"
              max={today}
              required
            />
          </label>
          <label>
            Through
            <input
              type="date"
              name="end"
              defaultValue={range.end}
              max={today}
              required
            />
          </label>
          <Button type="submit">Apply dates</Button>
          {invalid && (
            <p role="alert">Choose an end date on or after the start.</p>
          )}
        </form>
      )}
      {isError ? (
        <div role="alert">
          Could not load your activity.{' '}
          <button className="action" onClick={() => refetch()}>
            Retry
          </button>{' '}
          <button
            className="action"
            onClick={() => {
              setCategory('')
              setAccount('')
              setPeriod('month')
            }}
          >
            Reset filters
          </button>
        </div>
      ) : !r ? (
        <p role="status">Loading financial records…</p>
      ) : (
        <>
          {analytics && (
            <div className="flex flex-wrap gap-3 items-end">
              <label>
                Account
                <select
                  value={account}
                  onChange={(e) => setAccount(e.target.value)}
                >
                  <option value="">All accounts</option>
                  {r.accounts.map((a) => (
                    <option key={a.id} value={a.id}>
                      {a.name}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Category
                <select
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                >
                  <option value="">All categories</option>
                  {r.categories.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name} · {c.kind}
                    </option>
                  ))}
                </select>
              </label>
              {category && (
                <small>
                  Category applies to flows. Balances include all activity.
                </small>
              )}
            </div>
          )}
          {!r.count && (
            <p className="callout">
              {r.accounts.length
                ? 'No transactions for these dates and filters.'
                : 'Add your first account to start tracking balances and activity.'}
            </p>
          )}
          {!analytics && (
            <div>
              <h2 className="sr-only">Quick actions</h2>
              <div className="quick">
                {active && (
                  <>
                    <Link to="/transactions?add=expense">
                      <Plus />
                      Add expense
                    </Link>
                    <Link to="/transactions?add=income">
                      <ArrowDownLeft />
                      Add income
                    </Link>
                  </>
                )}
                <Link to="/accounts?add=account">
                  <Wallet />
                  Add account
                </Link>
                <Link to="/imports">
                  <Upload />
                  Import CSV
                </Link>
              </div>
            </div>
          )}
          {analytics ? (
            <Analysis key={query} r={r} account={account} category={category} />
          ) : (
            <Metrics report={r} />
          )}
          <div className="spread muted">
            <span>
              {r.count} records
              {r.first && r.last
                ? ' · ' + displayDate(r.first) + ' to ' + displayDate(r.last)
                : ''}
              {isFetching ? ' · Updating…' : ''}
            </span>
            {r.previous_start && r.previous_end ? (
              <span>
                Prior period · {displayDate(r.previous_start)} –{' '}
                {displayDate(r.previous_end)}
              </span>
            ) : (
              <span>No comparable prior period</span>
            )}
          </div>
          {!account && period==='month' && <Suspense fallback={null}><BudgetStrip analytics={analytics} category={category}/></Suspense>}
          {!analytics && <PlanSummary />}
          <Visuals
            r={r}
            account={account}
            category={category}
            analytics={analytics}
          />
          {!analytics && (
            <div className="pair">
              <section className="surface">
                <div className="spread">
                  <h2>Recent transactions</h2>
                  <Link
                    className="action"
                    to={drill(r.start, r.end, account, category)}
                  >
                    View all →
                  </Link>
                </div>
                {!r.recent.length && (
                  <p className="muted">No entries in this period.</p>
                )}
                {r.recent.map((t) => (
                  <div key={t.id} className="item">
                    <div>
                      <strong>
                        {t.description ||
                          r.categories.find((c) => c.id === t.category)?.name ||
                          (t.kind === 'transfer'
                            ? 'Transfer to ' +
                              r.accounts.find((a) => a.id === t.destination)
                                ?.name
                            : t.kind)}
                      </strong>
                      <small>
                        {displayDate(t.date)} ·{' '}
                        {r.accounts.find((a) => a.id === t.account)?.name} ·{' '}
                        {t.kind === 'transfer'
                          ? '→ ' +
                            r.accounts.find((a) => a.id === t.destination)?.name
                          : (r.categories.find((c) => c.id === t.category)
                              ?.name ?? 'Uncategorized')}{' '}
                        ·{' '}
                        {t.interest != null
                          ? 'loan payment · interest ' + inr(t.interest)
                          : t.kind}
                      </small>
                    </div>
                    <b className={'flow-' + t.kind}>
                      {t.kind === 'expense'
                        ? '−'
                        : t.kind === 'transfer'
                          ? '↔ '
                          : '+'}
                      {inr(t.amount)}
                    </b>
                  </div>
                ))}
              </section>
              <section className="surface">
                <div className="spread">
                  <h2>Account balances</h2>
                  <Link to="/accounts" className="action">
                    Accounts →
                  </Link>
                </div>
                <small>
                  At close of {displayDate(r.end)} · cards show debt
                </small>
                {r.accounts
                  .filter((a) => !account || a.id === account)
                  .map((a) => (
                    <Link
                      to={drill(r.start, r.end, a.id)}
                      className="item"
                      key={a.id}
                    >
                      <span>
                        {a.name}
                        <small>
                          {a.kind}
                          {a.archived ? ' · Archived' : ''}
                        </small>
                      </span>
                      <b>{format(a.balance)}</b>
                    </Link>
                  ))}
              </section>
            </div>
          )}
          <Link
            className="action justify-self-start"
            to={analytics ? '/dashboard' : '/analytics'}
          >
            {analytics ? 'Back to dashboard' : 'Explore analytics →'}
          </Link>
        </>
      )}
    </div>
  )
}

function Visuals({
  r,
  account,
  category,
  analytics,
}: {
  r: Report
  account: string
  category: string
  analytics: boolean
}) {
  const series = r.count ? r.series : []
  const labels = series.map((m) => monthLabel(m.start))
  const line = (name: string, key: Metric): Line => ({
    name,
    values: series.map((m) => m[key]),
    links: series.map((m) =>
      drill(
        m.start,
        m.end,
        account,
        category,
        key === 'income' ? 'income' : key === 'expenses' ? 'spending' : '',
      ),
    ),
  })
  const positive = r.spending.filter((s) => Number(s.amount) > 0)
  const top = positive[0]
  const spendLink = (id: string | null) =>
    drill(r.start, r.end, account, id ?? '', 'spending', !id)
  const accountLines = r.accounts
    .filter((a) => !account || account === a.id)
    .map((a) => ({
      name: a.name,
      values: r.series.map((m) =>
        m.count ? (m.balances[a.id] ?? null) : null,
      ),
      links: r.series.map((m) => drill(m.start, m.end, a.id)),
    }))
  return (
    <>
      <div className="pair">
        <Chart
          title="Income vs net expenses"
          labels={labels}
          type="bar"
          lines={[line('Income', 'income'), line('Net expenses', 'expenses')]}
        />
        <Chart
          title="Spending breakdown"
          labels={positive.map((s) => s.name)}
          type="pie"
          total={r.summary.expenses}
          lines={[
            {
              name: 'Net spending',
              values: positive.map((s) => s.amount),
              links: positive.map((s) => spendLink(s.id)),
            },
          ]}
        />
      </div>
      {analytics && (
        <div className="pair trends">
          <Chart
            title="Monthly spending"
            labels={labels}
            type="scatter"
            lines={[line('Net expenses', 'expenses')]}
          />
          <Chart
            title="Cash flow trend"
            labels={labels}
            type="scatter"
            lines={[line('Net cash flow', 'cash_flow')]}
          />
          <Chart
            title="Closing balances"
            labels={r.series.map((m) => monthLabel(m.start))}
            type="scatter"
            lines={accountLines}
          />
          <Chart
            title="Savings rate"
            rate
            labels={labels}
            type="scatter"
            lines={[line('Savings rate', 'rate')]}
          />
        </div>
      )}
      <div className="pair">
        <section className="surface">
          <h2>Top spending categories</h2>
          {!r.spending.length && <p className="muted">No spending recorded.</p>}
          {r.spending.some((s) => Number(s.amount) < 0) && (
            <small>
              The donut shows positive categories only. Net refunds are listed
              below.
            </small>
          )}
          {r.spending.map((s) => (
            <Link className="item" key={s.id ?? 'none'} to={spendLink(s.id)}>
              <span>
                {s.name}{' '}
                {s.share != null && <small>{s.share}% of net expenses</small>}
              </span>
              <b>{inr(s.amount)}</b>
            </Link>
          ))}
        </section>
        <section className="surface insights">
          <h2 className="flex items-center gap-2">
            <Lightbulb />
            Spending insights
          </h2>
          {top ? (
            <p>
              {top.name} led spending at {inr(top.amount)}
              {top.share && Number(top.share) <= 100
                ? ' (' + top.share + '% of net expenses)'
                : ''}
              .
            </p>
          ) : (
            <p>No positive spending categories in this period.</p>
          )}
          {(['expenses', 'surplus'] as const).map((key) => {
            const value = r.changes[key]
            return (
              value != null && (
                <p key={key}>
                  {key === 'expenses' ? 'Net expenses' : 'Economic surplus'}{' '}
                  {Number(value) === 0
                    ? 'matched the prior period.'
                    : (Number(value) > 0 ? 'rose' : 'fell') +
                      ' by ' +
                      inr(value.replace('-', '')) +
                      ' versus the prior period.'}
                </p>
              )
            )
          })}
          {r.higher_purchase && (
            <p>
              The largest expense ({inr(r.higher_purchase.amount)}) exceeded the
              largest of {r.higher_purchase.observations} prior expenses (
              {inr(r.higher_purchase.prior)}).
            </p>
          )}
          {!r.previous && <p>Comparisons need records in both periods.</p>}
        </section>
      </div>
    </>
  )
}
