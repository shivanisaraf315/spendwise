import { useState } from 'react'
import { Link } from 'react-router'
import { displayDate } from '../ledger/model'
import { type Report, drill, format, monthLabel } from './model'

export function Analysis({
  r,
  account,
  category,
}: {
  r: Report
  account: string
  category: string
}) {
  const [index, choose] = useState(r.series.length - 1)
  const point = r.series[index]
  const prefix = point.start.slice(0, 8)
  const days = Array.from(
    { length: Number(point.end.slice(-2)) - Number(point.start.slice(-2)) + 1 },
    (_, i) =>
      prefix + String(i + Number(point.start.slice(-2))).padStart(2, '0'),
  )
  const max = Math.max(0, ...days.map((day) => Number(r.daily[day] ?? 0)))
  const change = r.monthly_change
  const count = Object.keys(r.daily).length
  return (
    <>
      <div className="metrics">
        <article className="surface">
          Net expenses
          <strong>{format(count ? r.summary.expenses : null)}</strong>
          <small>After linked refunds</small>
        </article>
        <article className="surface">
          Average daily expenditure<strong>{format(r.average)}</strong>
          <small>Across {count} days with activity</small>
        </article>
        <article className="surface">
          Highest spending day
          <strong>{r.highest ? format(r.daily[r.highest]) : 'N/A'}</strong>
          <small>
            {r.highest ? displayDate(r.highest) : 'No positive daily spend'}
          </small>
        </article>
        <article className="surface">
          Month over month
          <strong>
            {change && Number(change.amount) > 0 ? '+' : ''}
            {format(change?.amount)}
          </strong>
          <small>
            {change
              ? (change.percent != null ? change.percent + '% · ' : '') +
                displayDate(change.start) +
                ' – ' +
                displayDate(change.end) +
                ' vs ' +
                displayDate(change.prior_start) +
                ' – ' +
                displayDate(change.prior_end)
              : 'Needs activity in both months'}
          </small>
        </article>
      </div>
      <div className="pair">
        <section className="surface">
          <div className="spread">
            <h2>Daily spending</h2>
            <label>
              <select
                aria-label="Calendar month"
                value={index}
                onChange={(e) => choose(Number(e.target.value))}
              >
                {r.series.map((m, i) => (
                  <option key={m.start} value={i}>
                    {monthLabel(m.start)}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <div className="calendar">
            {['Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa', 'Su'].map((d) => (
              <b key={d}>{d}</b>
            ))}
            {days.map((day, i) => {
              const value = r.daily[day],
                amount = Number(value)
              const label =
                displayDate(day) +
                ' · ' +
                (value == null ? 'No records' : format(value))
              return (
                <Link
                  key={day}
                  to={drill(day, day, account, category)}
                  style={
                    i === 0
                      ? {
                          gridColumnStart:
                            ((new Date(day).getUTCDay() + 6) % 7) + 1,
                        }
                      : undefined
                  }
                  className={
                    value == null
                      ? ''
                      : amount === 0
                        ? 'zero'
                        : amount < 0
                          ? 'refund'
                          : 'level' + Math.ceil((amount / max) * 4)
                  }
                  title={label}
                  aria-label={label}
                >
                  {Number(day.slice(-2))}
                </Link>
              )
            })}
          </div>
          <small>
            Blank · no records • Outline · ₹0 • Blue · net refund • Light to
            deep green · increasing spend
          </small>
        </section>
        <section className="surface insights">
          <h2>Essential vs discretionary</h2>
          {r.classified.essential != null ||
          r.classified.discretionary != null ? (
            Object.entries(r.classified).map(([key, val]) => (
              <div className="item capitalize" key={key}>
                {key}
                <b>{format(val)}</b>
              </div>
            ))
          ) : (
            <p>No spending has been classified for this selection.</p>
          )}
          <p>
            Choose a spending class when creating or editing a custom expense
            category. Unlabelled spending stays unclassified.
          </p>
          <Link className="action" to="/transactions#categories">
            Manage categories →
          </Link>
        </section>
      </div>
    </>
  )
}
