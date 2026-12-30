import { useState, useRef, useEffect } from 'react'
import { Button } from '@/components/ui/button'
import { dateForZone } from '../identity/model'
import { useSession } from '../identity/Session'
import {
  inr,
  paise,
  validMoney,
  type Draft,
  type Snapshot,
  type Row,
} from './model'

export function Editor({
  draft,
  data,
  close,
  save,
}: {
  draft: Draft
  data: Snapshot
  close: () => void
  save: (id: string, kind: string, body?: unknown) => Promise<void>
}) {
  const { row, resource, remove } = draft
  const { profile } = useSession()
  const today = dateForZone(profile!.timezone)
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    dialog.current?.showModal()
  }, [])
  const [id] = useState(() => row.id ?? crypto.randomUUID())
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const bank = resource === 'accounts',
    tx = resource === 'transactions'
  const [kind, setKind] = useState(row.kind ?? (bank ? 'bank' : 'expense'))
  const [account, setAccount] = useState(row.account ?? '')
  const [name, setName] = useState(row.name ?? '')
  const [opening, setOpening] = useState(row.opening ?? '')
  const [asOf, setAsOf] = useState(row.as_of ?? '')
  const transfer = kind === 'transfer',
    refund = kind === 'refund'
  const title =
    (remove ? (tx ? 'Delete' : 'Archive') : row.id ? 'Edit' : 'Add') +
    ' ' +
    (bank ? 'account' : tx ? kind : 'category')
  const options = (rows: Row[], current?: string) =>
    rows
      .filter((r) => !r.archived || r.id === current)
      .map((r) => (
        <option value={r.id} key={r.id}>
          {r.name}
        </option>
      ))
  return (
    <dialog
      ref={dialog}
      className="editor"
      aria-label={title}
      onCancel={(event) => {
        if (busy) event.preventDefault()
        else close()
      }}
    >
      <h2 className="text-xl font-bold">{title}</h2>
      <form
        onSubmit={async (e) => {
          e.preventDefault()
          if (busy) return
          const fields = Object.fromEntries(
            new FormData(e.currentTarget),
          ) as Record<string, string>
          const amount = bank ? fields.opening : fields.amount
          if (!remove) {
            if ((tx || bank) && !validMoney(amount, bank))
              return setError(
                'Enter up to 14 digits and two decimal places. Transactions must be positive.',
              )
            if (!tx && !fields.name.trim()) return setError('Enter a name.')
            if (refund && row.remaining && paise(amount) > paise(row.remaining))
              return setError('Amount exceeds the refundable balance.')
          }
          setBusy(true)
          try {
            await save(
              id,
              kind,
              remove
                ? undefined
                : {
                    ...fields,
                    ...(!bank && !tx
                      ? { classification: fields.classification || null }
                      : {}),
                    kind,
                    ...(tx
                      ? {
                          account,
                          category: refund
                            ? (row.category ?? null)
                            : fields.category || null,
                          original: row.original ?? null,
                          external_id: fields.external_id || null,
                        }
                      : {}),
                  },
            )
          } catch (err) {
            setError(
              err instanceof Error
                ? err.message
                : 'Could not save. Please retry.',
            )
            setBusy(false)
          }
        }}
      >
        <fieldset disabled={busy} className="grid gap-4 mt-5">
          {remove ? (
            <p>
              {tx
                ? 'Remove this entry and its balance effects? Delete any linked refunds first.'
                : 'Keep history and exclude this from new entries?'}
            </p>
          ) : (
            <>
              {(bank || !row.id) && !refund && (
                <label>
                  Type
                  <select
                    value={kind}
                    disabled={Boolean(row.id)}
                    onChange={(e) => setKind(e.target.value)}
                  >
                    {(bank
                      ? ['bank', 'cash', 'wallet', 'credit']
                      : tx
                        ? ['expense', 'income', 'transfer']
                        : ['expense', 'income']
                    ).map((k) => (
                      <option key={k} value={k}>
                        {k === 'credit' ? 'Credit card' : k}
                      </option>
                    ))}
                  </select>
                </label>
              )}
              {!tx && !bank && kind === 'expense' && (
                <label>
                  Spending class
                  <select
                    name="classification"
                    defaultValue={row.classification ?? ''}
                  >
                    <option value="">Unclassified</option>
                    <option value="essential">Essential</option>
                    <option value="discretionary">Discretionary</option>
                  </select>
                </label>
              )}
              {!tx && (
                <label>
                  Name
                  <input
                    name="name"
                    maxLength={80}
                    required
                    value={name}
                    onChange={(event) => setName(event.target.value)}
                  />
                </label>
              )}
              {bank && (
                <>
                  <label>
                    {kind === 'credit'
                      ? 'Opening debt (₹)'
                      : 'Opening balance (₹)'}
                    <input
                      name="opening"
                      required
                      value={opening}
                      onChange={(event) => setOpening(event.target.value)}
                      inputMode="decimal"
                    />
                  </label>
                  <label>
                    Balance at close of day
                    <input
                      type="date"
                      required
                      max={today}
                      name="as_of"
                      value={asOf}
                      onChange={(event) => setAsOf(event.target.value)}
                    />
                  </label>
                  <small>
                    Only later entries change this balance. Use a nickname and
                    omit banking credentials.
                  </small>
                </>
              )}
              {tx && (
                <>
                  {refund ? (
                    <p>
                      {row.remaining
                        ? 'Refund up to ' + inr(row.remaining)
                        : 'Linked refund'}{' '}
                      · {data.accounts.find((a) => a.id === account)?.name}
                    </p>
                  ) : (
                    <label>
                      {transfer ? 'From' : 'Account'}
                      <select
                        required
                        value={account}
                        onChange={(e) => setAccount(e.target.value)}
                      >
                        <option value="">Select account</option>
                        {options(data.accounts, row.account)}
                      </select>
                    </label>
                  )}
                  {transfer ? (
                    <label>
                      To
                      <select
                        name="destination"
                        required
                        defaultValue={row.destination ?? ''}
                      >
                        <option value="">Select destination</option>
                        {options(
                          data.accounts.filter((a) => a.id !== account),
                          row.destination,
                        )}
                      </select>
                    </label>
                  ) : (
                    !refund && (
                      <label>
                        Category
                        <select
                          key={kind}
                          name="category"
                          defaultValue={row.category ?? ''}
                        >
                          <option value="">Uncategorized</option>
                          {options(
                            data.categories.filter((c) => c.kind === kind),
                            row.category,
                          )}
                        </select>
                      </label>
                    )
                  )}
                  <label>
                    Amount (₹)
                    <input
                      inputMode="decimal"
                      name="amount"
                      defaultValue={row.amount}
                      required
                    />
                  </label>
                  <label>
                    Date
                    <input
                      type="date"
                      required
                      min={refund && !row.id ? row.date : undefined}
                      max={today}
                      name="date"
                      defaultValue={row.id ? row.date : today}
                    />
                  </label>
                  <label>
                    Description
                    <input
                      name="description"
                      defaultValue={row.description}
                      maxLength={300}
                    />
                  </label>
                  <label>
                    External ID (optional)
                    <input
                      name="external_id"
                      defaultValue={row.external_id ?? ''}
                      maxLength={100}
                    />
                  </label>
                </>
              )}
            </>
          )}
          {error && <p role="alert">{error}</p>}
          <div className="flex justify-end gap-5">
            <button type="button" onClick={close}>
              Cancel
            </button>
            <Button type="submit">
              {busy ? 'Saving…' : remove ? 'Confirm' : 'Save'}
            </Button>
          </div>
        </fieldset>
      </form>
    </dialog>
  )
}
