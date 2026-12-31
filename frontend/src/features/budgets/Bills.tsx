import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { displayDate, inr } from '../ledger/model'
import { type Data, type Bill, type Write } from './model'

export function Bills({ d, w }: { d: Data; w: Write }) {
  const [edit, open] = useState<Partial<Bill> | null>(null)
  const { save, busy } = w
  const path = (b: Partial<Bill>) =>
    'bills/' + (b.id || crypto.randomUUID()) + '?revision=' + (b.revision || 0)
  const choices = (items: Data['accounts']) =>
    items.map((x) => (
      <option key={x.id} value={x.id}>
        {x.name}
      </option>
    ))
  if (edit)
    return (
      <form
        className="surface grid gap-4"
        onSubmit={async (e) => {
          e.preventDefault()
          const f = new FormData(e.currentTarget)
          if (
            await save(
              path(edit),
              'PUT',
              {
                ...Object.fromEntries(f),
                until: f.get('until') || null,
                paused: f.has('paused'),
                reminder: Number(f.get('reminder')),
              },
              'Recurring plan saved',
            )
          )
            open(null)
        }}
      >
        <h2>{edit.id ? 'Edit recurring expense' : 'New recurring expense'}</h2>
        <p>
          Planning only. Record a payment or link a purchase when paid. Keep
          loan payments in Loans & EMI.
        </p>
        <div className="bpGrid">
          <label>
            Expense name
            <input
              required
              name="name"
              maxLength={80}
              defaultValue={edit.name}
            />
          </label>
          <label>
            Expected amount (₹)
            <input
              required
              name="amount"
              type="number"
              step=".01"
              min=".01"
              defaultValue={edit.amount}
            />
          </label>
          <label>
            Account
            <select name="account" required defaultValue={edit.account || ''}>
              <option value="">Choose account</option>
              {choices(d.accounts)}
            </select>
          </label>
          <label>
            Expense category
            <select name="category" required defaultValue={edit.category || ''}>
              <option value="">Choose category</option>
              {choices(d.categories)}
            </select>
          </label>
          <label>
            Frequency
            <select name="frequency" defaultValue={edit.frequency || 'monthly'}>
              {['weekly', 'monthly', 'quarterly', 'yearly'].map((k) => (
                <option key={k}>{k}</option>
              ))}
            </select>
          </label>
          <label>
            Start date
            <input
              required
              type="date"
              name="start"
              defaultValue={edit.start || d.today}
            />
          </label>
          <label>
            {edit.id
              ? 'Schedule anchor (change to reset next due)'
              : 'Next due date'}
            <input
              required
              type="date"
              name="anchor"
              defaultValue={edit.anchor || d.today}
            />
          </label>
          <label>
            End date (optional)
            <input name="until" type="date" defaultValue={edit.until || ''} />
          </label>
          <label>
            Remind days before
            <input
              required
              type="number"
              name="reminder"
              min={0}
              max={90}
              defaultValue={edit.reminder ?? 3}
            />
          </label>
          <label>
            Notes
            <input name="notes" maxLength={300} defaultValue={edit.notes} />
          </label>
        </div>
        <label>
          <input type="checkbox" name="paused" defaultChecked={edit.paused} />{' '}
          Pause reminders and projections
        </label>
        <div className="spread">
          <Button type="submit" disabled={busy}>
            Save recurring expense
          </Button>
          <button type="button" onClick={() => open(null)}>
            Cancel
          </button>
        </div>
      </form>
    )
  return (
    <>
      <div className="spread">
        <h2>Recurring expenses · all dates</h2>
        <Button onClick={() => open({})}>Add recurring expense</Button>
      </div>
      {!d.accounts.length && <p>Create an account first.</p>}
      {d.suggestions.map((s) => (
        <article className="surface spread" key={s.id}>
          Possible {s.frequency} bill · {s.name} · {inr(s.amount)}
          <button
            className="action"
            onClick={() => open({ ...s, id: undefined })}
          >
            Review suggestion
          </button>
          <button
            onClick={() =>
              save(
                'notifications/ignore?key=' + s.id,
                'POST',
                undefined,
                'Suggestion dismissed',
              )
            }
          >
            Dismiss
          </button>
        </article>
      ))}
      {!d.bills.length && (
        <p className="surface">
          Plan subscriptions or bills. Nothing is deducted automatically.
        </p>
      )}
      {d.bills.map((b) => {
        const {
          name,
          account,
          category,
          amount,
          frequency,
          start,
          anchor,
          until,
          reminder,
          notes,
        } = b
        const eligible = d.eligible.filter(
          (x) =>
            x.account === account && x.category === category && x.date >= start,
        )
        return (
          <article className="surface grid gap-3" key={b.id}>
            <div className="spread">
              <strong>
                {name} · {inr(amount)}
              </strong>
              <span>
                {b.paused
                  ? 'Paused'
                  : b.due
                    ? (b.due < d.today ? 'Overdue ' : 'Due ') +
                      displayDate(b.due)
                    : 'Ended'}
              </span>
            </div>
            <p>
              {frequency} · {d.accounts.find((x) => x.id === account)?.name} ·{' '}
              {d.categories.find((x) => x.id === category)?.name} · {reminder}{' '}
              days’ notice
            </p>
            {notes && <p>{notes}</p>}
            <div className="flex flex-wrap gap-4">
              <button className="action" onClick={() => open(b)}>
                Edit bill
              </button>
              <button
                disabled={busy}
                onClick={() =>
                  save(
                    path(b),
                    'PUT',
                    {
                      name,
                      account,
                      category,
                      amount,
                      frequency,
                      start,
                      anchor,
                      until,
                      reminder,
                      notes,
                      paused: !b.paused,
                    },
                    b.paused ? 'Bill resumed' : 'Bill paused',
                  )
                }
              >
                {b.paused ? 'Resume' : 'Pause'}
              </button>
              <button
                disabled={busy}
                onClick={() =>
                  confirm('Archive this bill and retain past payments?') &&
                  save(path(b), 'DELETE', undefined, 'Bill archived')
                }
              >
                Archive bill
              </button>
            </div>
            {b.due && !b.paused && (
              <div className="spread">
                <Button
                  disabled={busy || start > d.today}
                  onClick={() =>
                    confirm(
                      'Record a new ' +
                        inr(amount) +
                        ' expense today for ' +
                        name +
                        '? If already paid, cancel and link the existing transaction.',
                    ) &&
                    save(
                      path(b),
                      'POST',
                      { action: 'record', confirmed: true, due: b.due },
                      'Payment recorded',
                    )
                  }
                >
                  Record payment
                </Button>
                <button
                  disabled={busy}
                  onClick={() =>
                    confirm(
                      'Skip this occurrence without recording an expense?',
                    ) &&
                    save(
                      path(b),
                      'POST',
                      { action: 'skip', due: b.due },
                      'Occurrence skipped',
                    )
                  }
                >
                  Skip occurrence
                </button>
                <form
                  className="spread"
                  onSubmit={(e) => {
                    e.preventDefault()
                    void save(
                      path(b),
                      'POST',
                      {
                        action: 'link',
                        due: b.due,
                        entry: new FormData(e.currentTarget).get('entry'),
                      },
                      'Payment linked',
                    )
                  }}
                >
                  <select
                    name="entry"
                    aria-label="Existing payment"
                    required
                    defaultValue=""
                  >
                    <option value="">
                      {eligible.length
                        ? 'Choose existing expense'
                        : 'No matching expense'}
                    </option>
                    {eligible.map((x) => (
                      <option value={x.id} key={x.id}>
                        {displayDate(x.date)} · {inr(x.amount)} ·{' '}
                        {x.description}
                      </option>
                    ))}
                  </select>
                  <button
                    className="action"
                    disabled={busy || !eligible.length}
                  >
                    Link payment
                  </button>
                </form>
              </div>
            )}
            {b.history.length > 0 && (
              <details>
                <summary>Payment history</summary>
                {b.history.map((x) => (
                  <p key={x.due}>
                    {displayDate(x.due)} ·{' '}
                    {x.amount ? 'Paid ' + inr(x.amount) : 'Skipped'}
                  </p>
                ))}
              </details>
            )}
          </article>
        )
      })}
    </>
  )
}
