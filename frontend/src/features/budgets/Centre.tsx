import { Severity } from './Severity'
import { Bell, X } from 'lucide-react'
import { useState, useRef, useEffect } from 'react'
import { Link, useLocation } from 'react-router'
import { Button } from '@/components/ui/button'
import { useBudget, useWrite, money } from './model'
import { displayDate } from '../ledger/model'
import '../dashboard/finance.css'
import './budget.css'

export function Centre() {
  const box = useRef<HTMLDialogElement>(null)
  const loc = useLocation()
  const q = useBudget(
    loc.pathname === '/budgets'
      ? new URLSearchParams(loc.search).get('month') || ''
      : 'compact',
  )
  const { data: d, refetch } = q
  useEffect(() => {
    const refresh = () => void refetch()
    window.addEventListener('ledger-changed', refresh)
    return () => window.removeEventListener('ledger-changed', refresh)
  }, [refetch])
  useEffect(() => {
    box.current?.close()
  }, [loc])
  const [all, expand] = useState(false)
  const { save, busy, message } = useWrite()
  const count = d?.alerts.filter((x) => !x.seen).length || 0
  return (
    <>
      <Button
        variant="icon"
        className="relative"
        aria-label={'Notifications, ' + count + ' unread'}
        onClick={() => {
          box.current?.showModal()
          void refetch()
        }}
      >
        <Bell />
        {count > 0 && <span className="budgetBadge">{count}</span>}
      </Button>
      <dialog
        ref={box}
        className="noticeBox"
        onClick={(e) => {
          if (e.target === e.currentTarget) box.current?.close()
        }}
        aria-label="Notifications"
      >
        <div className="finance bp">
          <div className="spread">
            <h2>Notifications</h2>
            <Button
              variant="icon"
              aria-label="Close notifications"
              onClick={() => box.current?.close()}
            >
              <X />
            </Button>
          </div>
          {q.isError ? (
            <button onClick={() => refetch()}>Retry notifications</button>
          ) : !d ? (
            'Checking alerts…'
          ) : (
            <>
              <div className="spread">
                <span>{count} unread</span>
                <button
                  className="action"
                  disabled={!count || busy}
                  onClick={() =>
                    save(
                      'notifications/all',
                      'POST',
                      undefined,
                      'All marked read',
                    )
                  }
                >
                  Mark all as read
                </button>
              </div>
              {!d.alerts.length && <p>No active alerts.</p>}
              {(all ? d.alerts : d.alerts.slice(0, 4)).map((n) => (
                <article key={n.id} className="surface">
                  <Severity event={n.event} />
                  <Link
                    className={n.seen ? '' : 'font-bold'}
                    onClick={() => box.current?.close()}
                    to={n.path}
                  >
                    {n.message} ↗
                  </Link>
                  <p className="muted">
                    {new Date(n.timestamp).toLocaleString('en-GB')}
                  </p>
                  <div className="spread">
                    {!n.seen && (
                      <button
                        className="action"
                        disabled={busy}
                        onClick={() =>
                          save(
                            'notifications/read?key=' + n.id,
                            'POST',
                            undefined,
                            'Marked read',
                          )
                        }
                      >
                        Mark read
                      </button>
                    )}
                    <button
                      disabled={busy}
                      onClick={() =>
                        save(
                          'notifications/dismiss?key=' + n.id,
                          'POST',
                          undefined,
                          'Notification dismissed',
                        )
                      }
                    >
                      Dismiss
                    </button>
                  </div>
                </article>
              ))}
              {d.alerts.length > 4 && (
                <button className="action" onClick={() => expand(!all)}>
                  {all ? 'Recent' : 'View all'}
                </button>
              )}
              <details>
                <summary>Notification preferences</summary>
                <form
                  className="grid gap-3 pt-3"
                  onSubmit={(e) => {
                    e.preventDefault()
                    const f = new FormData(e.currentTarget)
                    void save(
                      'preferences',
                      'PUT',
                      {
                        early: Number(f.get('early')),
                        near: Number(f.get('near')),
                        budget: f.has('budget'),
                        payments: f.has('payments'),
                        planning: f.has('planning'),
                      },
                      'Preferences saved',
                    )
                  }}
                >
                  {(['budget', 'payments', 'planning'] as const).map((k) => (
                    <label key={k}>
                      <input
                        type="checkbox"
                        defaultChecked={d.preferences[k]}
                        name={k}
                      />{' '}
                      {
                        {
                          budget: 'Budget alerts',
                          payments: 'Bills and EMI',
                          planning: 'Goals and emergency reserve',
                        }[k]
                      }
                    </label>
                  ))}
                  <p>Approaching must be below near limit.</p>
                  {(['early', 'near'] as const).map((k) => (
                    <label key={k}>
                      {k === 'early' ? 'Approaching' : 'Near limit'} %
                      <input
                        required
                        type="number"
                        min={1}
                        max={99}
                        name={k}
                        defaultValue={d.preferences[k]}
                      />
                    </label>
                  ))}
                  <Button type="submit" disabled={busy}>
                    Save preferences
                  </Button>
                </form>
              </details>
            </>
          )}
          <small>
            Checked when you use SpendWise. Dismissal hides an alert without
            changing your finances.
          </small>
          <p role="status">{message}</p>
        </div>
      </dialog>
    </>
  )
}

export function BudgetStrip({
  category = '',
  analytics = false,
}: {
  category?: string
  analytics?: boolean
}) {
  const { data: d, isError } = useBudget()
  if (isError || !d) return null
  const r = d.report
  const row = category ? r.rows.find((x) => x.id === category) : r
  const next = d.bills.find((b) => b.due && !b.paused)
  if (!row?.amount && analytics) return null
  return (
    <Link to="/budgets" className="surface spread">
      <strong>{category ? row?.name : 'Monthly'} budget ↗</strong>
      {row?.amount ? (
        <>
          <span>
            {money(row.spent)} of {money(row.amount)} · {row.percent}%
          </span>
          <span>{money(row.remaining)} left</span>
          {!category && <span>{r.attention} need attention</span>}
        </>
      ) : (
        <span>Plan this month</span>
      )}
      {!analytics && next?.due && (
        <span>
          {next.name} due {displayDate(next.due)}
        </span>
      )}
    </Link>
  )
}
