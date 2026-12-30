import { useEffect, useRef, useState } from 'react'
import { Button } from '@/components/ui/button'
import { authenticated } from '../identity/firebase'
import { useSession } from '../identity/Session'
import { displayDate, inr } from '../ledger/model'
import { format } from '../dashboard/model'
import type { Plans, Draft, Projection } from './model'

const titles = {
  goal: 'goal',
  loan: 'loan',
  calculator: 'EMI calculator',
  reserve: 'Emergency fund',
  contribute: 'Contribute',
  withdraw: 'Withdraw',
  complete: 'Complete goal',
  repay: 'Record repayment',
  prepay: 'Record prepayment',
  archive: 'Archive',
}
export function PlanEditor({
  data,
  draft,
  close,
  saved,
}: {
  data: Plans
  draft: Draft
  close: () => void
  saved: (notice: string) => void
}) {
  const { user } = useSession()
  const { mode, goal, loan } = draft
  const item = goal ?? loan
  const r = data.reserve
  const loanForm = mode === 'loan' || mode === 'calculator'
  const payment = mode === 'repay' || mode === 'prepay'
  const allocation =
    mode === 'contribute' || mode === 'complete' || mode === 'withdraw'
  const title =
    (mode === 'loan' || mode === 'goal' ? (item ? 'Edit ' : 'Add ') : '') +
    titles[mode]
  const [key] = useState(() => crypto.randomUUID())
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    ref.current?.showModal()
  }, [])
  const [busy, lock] = useState(false)
  const [error, fail] = useState('')
  const [estimate, setEstimate] = useState<Projection>()
  const [entry, choose] = useState('')
  const [unknown, setUnknown] = useState(loan?.rate === null)
  const linked = data.debits.find((t) => t.id === entry)
  const locked = !!loan?.history.length
  const money = (
    name: string,
    label: string,
    value?: string | null,
    optional = false,
    positive = false,
    readOnly = false,
  ) => (
    <label>
      {label} (₹)
      <input
        type="number"
        inputMode="decimal"
        name={name}
        min={positive ? '0.01' : '0'}
        step="0.01"
        required={!optional}
        defaultValue={value ?? ''}
        readOnly={readOnly}
        placeholder={optional ? 'Automatic' : undefined}
      />
    </label>
  )
  const number = (name: string, label: string, value?: number, max = 600) => (
    <label>
      {label}
      <input
        type="number"
        name={name}
        min="1"
        max={max}
        required
        defaultValue={value}
        readOnly={locked}
      />
    </label>
  )
  const date = (
    name: string,
    label: string,
    value?: string,
    max?: string,
    min?: string,
  ) => (
    <label>
      {label}
      <input
        type="date"
        name={name}
        required
        defaultValue={value}
        max={max}
        min={min}
        readOnly={loanForm && locked}
      />
    </label>
  )
  return (
    <dialog
      ref={ref}
      className="planDialog"
      aria-label={title}
      onCancel={(e) => {
        if (busy) e.preventDefault()
        else close()
      }}
    >
      <h2>
        {title}
        {item ? ' · ' + item.name : ''}
      </h2>
      <form
        onChange={() => setEstimate(undefined)}
        onSubmit={async (e) => {
          e.preventDefault()
          if (busy) return
          const values = Object.fromEntries(
            new FormData(e.currentTarget),
          ) as Record<string, string>
          const body: Record<string, unknown> = Object.fromEntries(
            Object.entries(values).map(([k, v]) => [k, v.trim() || null]),
          )
          let path =
            (loan || loanForm ? 'loans/' : 'goals/') + (item?.id ?? key)
          let message =
            (loanForm ? 'Loan' : 'Goal') + (item ? ' updated.' : ' created.')
          if (allocation) {
            path += '/allocations/' + key
            body.action = mode === 'withdraw' ? 'withdraw' : 'contribute'
            message =
              mode === 'complete'
                ? 'Goal completed.'
                : mode === 'withdraw'
                  ? 'Funds released.'
                  : 'Contribution recorded.'
          }
          if (mode === 'reserve') {
            path = 'reserve'
            message = 'Emergency fund updated.'
          }
          if (mode === 'archive')
            message = (loan ? 'Loan' : 'Goal') + ' archived.'
          if (payment) {
            path += '/payments/' + key
            body.prepay = mode === 'prepay'
            if (linked)
              Object.assign(body, {
                entry,
                account: linked.account,
                amount: linked.amount,
                date: linked.date,
              })
            message = linked
              ? 'Payment linked to the existing debit.'
              : 'Loan payment recorded.'
          }
          if (loanForm) {
            if (
              Number(values.opening) > Number(values.principal) ||
              Number(values.remaining) > Number(values.tenure)
            )
              return fail(
                'Outstanding principal and remaining months cannot exceed the original terms.',
              )
            if (!values.name && mode === 'calculator') body.name = 'Calculator'
          }
          lock(true)
          fail('')
          try {
            if (mode === 'calculator') {
              setEstimate(
                await authenticated<Projection>(
                  user!,
                  '/planning/calculator',
                  'POST',
                  body,
                ),
              )
              return
            }
            const rev = mode === 'reserve' ? r?.revision : item?.revision
            await authenticated(
              user!,
              '/planning/' + path + '?revision=' + (rev ?? 0),
              mode === 'archive' ? 'DELETE' : 'PUT',
              mode === 'archive' ? undefined : body,
            )
            saved(message)
          } catch (err) {
            fail(
              err instanceof Error
                ? err.message
                : 'Unable to save. Refresh to check your data.',
            )
          } finally {
            lock(false)
          }
        }}
      >
        <fieldset disabled={busy} className="grid gap-3 min-w-0">
          {(mode === 'goal' || mode === 'loan') && (
            <label>
              Name
              <input
                required
                maxLength={80}
                name="name"
                defaultValue={item?.name}
              />
            </label>
          )}
          {mode === 'goal' && (
            <>
              {money('target', 'Target', goal?.target, false, true)}
              {date('deadline', 'Target date', goal?.deadline)}
              <label>
                Priority
                <select
                  name="priority"
                  defaultValue={goal?.priority ?? 'medium'}
                >
                  <option value="high">High</option>
                  <option value="medium">Medium</option>
                  <option value="low">Low</option>
                </select>
              </label>
              {money(
                'monthly',
                'Planned monthly contribution',
                goal?.monthly ?? '0',
              )}
              <small>
                Monthly amounts are estimates. Contributions reserve existing
                money without moving it.
              </small>
            </>
          )}
          {allocation && goal && (
            <>
              <p>
                Available {inr(data.available)} · Allocated{' '}
                {inr(goal.allocated)} · Remaining {inr(goal.gap)}
              </p>
              {money(
                'amount',
                mode === 'withdraw' ? 'Release' : 'Set aside',
                mode === 'complete' ? goal.gap : undefined,
                false,
                true,
                mode === 'complete',
              )}
              <small>
                This changes earmarks only. No transaction will be posted.
              </small>
            </>
          )}
          {mode === 'reserve' && (
            <>
              {money(
                'designated',
                'Set aside from liquid savings',
                r?.designated,
              )}
              {number('months', 'Target months', r?.months, 120)}
              {money('target', 'Optional fixed target', r?.target, true, true)}
              <small>
                A fixed target replaces the months-based target. Profile target{' '}
                {format(data.profile_target)}.
              </small>
              {money('monthly', 'Monthly saving plan', r?.monthly ?? '0')}
              <p>
                Optional overrides replace the entire monthly estimate. Enter
                zero to confirm none.
              </p>
              {money(
                'essential',
                'Essentials excluding debt',
                r?.essential,
                true,
              )}
              <small>
                Automatic · {format(data.essential)} from{' '}
                {data.actual != null
                  ? 'last month’s classified ledger'
                  : 'profile estimates'}
              </small>
              {money('debt', 'Total mandatory debt', r?.debt, true)}
              <small>
                Automatic · {format(data.debt)} from{' '}
                {data.loans.length ? 'tracked loans' : 'profile estimates'}.
                Include other debts in an override.
              </small>
            </>
          )}
          {loanForm && (
            <>
              {locked && (
                <small>After a payment only the name can change.</small>
              )}
              <div className="fieldPair">
                {money(
                  'principal',
                  'Original principal',
                  loan?.principal,
                  false,
                  true,
                  locked,
                )}
                {money(
                  'opening',
                  'Initial outstanding',
                  loan?.opening,
                  false,
                  false,
                  locked,
                )}
              </div>
              <div className="fieldPair">
                {number('tenure', 'Original months', loan?.tenure)}
                {number('remaining', 'Months at entry', loan?.remaining)}
              </div>
              {date('start', 'First repayment date', loan?.start ?? data.today)}
              <small>
                For an existing loan use the balance and term before the first
                payment you will track. Past payments are never generated.
              </small>
              {mode === 'loan' && (
                <label className="flex! items-center gap-2">
                  <input
                    type="checkbox"
                    disabled={locked}
                    checked={unknown}
                    onChange={(e) => setUnknown(e.target.checked)}
                  />
                  Interest rate unknown
                </label>
              )}
              {unknown ? (
                money(
                  'payment',
                  'Contractual monthly payment',
                  loan?.payment,
                  false,
                  true,
                  locked,
                )
              ) : (
                <label>
                  Annual interest (%)
                  <input
                    type="number"
                    min="0"
                    max="1000"
                    step=".0001"
                    name="rate"
                    required
                    defaultValue={loan?.rate ?? ''}
                    readOnly={locked}
                  />
                </label>
              )}
              {estimate && (
                <p role="status" className="callout">
                  EMI {inr(estimate.emi)} · Total interest{' '}
                  {format(estimate.interest)} · Total repayment{' '}
                  {format(estimate.total)} · Final payment{' '}
                  {format(estimate.schedule.at(-1)?.amount)}
                </p>
              )}
            </>
          )}
          {payment && loan && (
            <>
              <p>
                {mode === 'repay'
                  ? 'Due ' +
                    inr(loan.due_amount) +
                    ' · Interest first ' +
                    format(loan.due_interest)
                  : 'Principal only · Up to ' + inr(loan.outstanding)}
              </p>
              <label>
                Ledger source
                <select value={entry} onChange={(e) => choose(e.target.value)}>
                  <option value="">Record a new debit</option>
                  {data.debits.map((t) => (
                    <option value={t.id} key={t.id}>
                      {displayDate(t.date)} ·{' '}
                      {data.accounts.find((a) => a.id === t.account)?.name} ·{' '}
                      {t.description || 'Expense'} · {inr(t.amount)}
                    </option>
                  ))}
                </select>
              </label>
              {!linked && (
                <>
                  <label>
                    Pay from
                    <select name="account" required>
                      <option value="">Choose account</option>
                      {data.accounts.map((a) => (
                        <option key={a.id} value={a.id}>
                          {a.name}
                        </option>
                      ))}
                    </select>
                  </label>
                  {money(
                    'amount',
                    'Amount',
                    mode === 'repay' ? loan.due_amount : undefined,
                    false,
                    true,
                  )}
                  {date(
                    'date',
                    'Payment date',
                    data.today,
                    data.today,
                    mode === 'repay' ? loan.due! : undefined,
                  )}
                </>
              )}
              {loan.rate == null &&
                mode === 'repay' &&
                money('interest', 'Actual interest paid')}
              <small>
                Link an existing expense to avoid a duplicate debit. Payments
                are final. Dates through the opening balance affect history
                only.
              </small>
            </>
          )}
          {mode === 'archive' && (
            <p>
              Archive this{' '}
              {loan
                ? 'loan and remove its projected commitments'
                : 'goal and release all its earmarked savings'}
              ? History is retained.
            </p>
          )}
          {error && (
            <p className="problem" role="alert">
              {error}
            </p>
          )}
          <div className="spread">
            <button className="action" type="button" onClick={close}>
              Cancel
            </button>
            <Button type="submit">
              {busy
                ? 'Working…'
                : mode === 'calculator'
                  ? 'Calculate EMI'
                  : mode === 'archive'
                    ? 'Confirm archive'
                    : payment
                      ? 'Confirm payment'
                      : allocation
                        ? 'Confirm allocation'
                        : 'Save'}
            </Button>
          </div>
        </fieldset>
      </form>
    </dialog>
  )
}
