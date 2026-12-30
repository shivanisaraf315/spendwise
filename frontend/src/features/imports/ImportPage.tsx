import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import { Upload, Download } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { authenticated } from '../identity/firebase'
import { useSession } from '../identity/Session'
import { displayDate, inr, type Snapshot } from '../ledger/model'

const columns = [
  'date',
  'description',
  'amount',
  'debit',
  'credit',
  'reference',
  'balance',
  'category',
  'currency',
]
type Mapping = Record<string, number>
type Fields = Record<string, string>
type Edits = Record<number, Fields>
type Row = {
  number: number
  kind?: string
  fields: Fields
  error?: string
  flags: string[]
  entry?: { date: string; kind: string; amount: string }
}
type Review = { rows: Row[]; preview: string }
type Batch = {
  id: string
  created_at: string
  accepted: number
  total: number
  account: string
}
type Receipt = {
  accepted: number
  total: number
  duplicate?: boolean
  can_retry: boolean
  previously_imported: number
  invalid: number
  duplicates: number
  skipped?: { number: number; reason: string }[]
}
type Header = {
  convention: string | null
  ambiguous: boolean
  headers: string[]
  suggested: Mapping
  total: number
}
export function cleanSelection(rows: Row[]) {
  return new Set(
    rows
      .filter((row) => row.entry && !row.flags.length)
      .map((row) => row.number),
  )
}
export function ImportPage() {
  const { user, profile } = useSession()
  const [retry, setRetry] = useState(false)
  const [confirming, confirm] = useState(false)
  const [account, setAccount] = useState('')
  const [text, setText] = useState('')
  const [fileKey, setFileKey] = useState(0)
  const [source, setSource] = useState<Header>()
  const [mapping, map] = useState<Mapping>({})
  const [convention, setConvention] = useState('')
  const [order, setOrder] = useState('auto')
  const [review, setReview] = useState<Review>()
  const [edits, setEdits] = useState<Edits>({})
  const [dirty, setDirty] = useState(false)
  const [selected, select] = useState(new Set<number>())
  const [receipt, setReceipt] = useState<Receipt>()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [page, setPage] = useState(0)
  const [issues, setIssues] = useState(false)
  const [historyPage, setHistoryPage] = useState(1)
  const ledger = useQuery({
    queryKey: ['csvAccounts', user!.uid],
    queryFn: () => authenticated<Snapshot>(user!, '/ledger', 'GET'),
    gcTime: 0,
  })
  const history = useQuery({
    queryKey: ['imports', user!.uid, historyPage],
    queryFn: () =>
      authenticated<{ batches: Batch[]; more: boolean }>(
        user!,
        '/imports?page=' + historyPage,
        'GET',
      ),
    gcTime: 0,
  })
  const active = ledger.data?.accounts.filter((a) => !a.archived) ?? []
  function reset() {
    setRetry(false)
    confirm(false)
    setText('')
    setFileKey((k) => k + 1)
    setSource(undefined)
    setReview(undefined)
    setEdits({})
    setDirty(false)
    select(new Set())
    setError('')
    setReceipt(undefined)
    setOrder('auto')
    setConvention('')
    map({})
  }
  async function run(
    action: 'detect' | 'preview' | 'confirm' | 'retry',
    file?: File,
  ) {
    setError('')
    setBusy(true)
    try {
      const body = {
        account,
        text,
        retry: action === 'retry' || (action !== 'detect' && retry),
      }
      if (action === 'detect') {
        reset()
        if (
          !file ||
          !file.name.toLowerCase().endsWith('.csv') ||
          !file.size ||
          file.size > 10485760
        )
          throw new Error('Choose a non-empty CSV up to 10 MiB.')
        try {
          body.text = new TextDecoder('utf-8', { fatal: true }).decode(
            await file.arrayBuffer(),
          )
        } catch {
          throw new Error('Save your CSV in UTF-8 and try again.')
        }
      }
      const result = await authenticated<Header & Review & Receipt>(
        user!,
        '/imports',
        'POST',
        {
          ...body,
          ...(action === 'detect' || action === 'retry'
            ? {}
            : { mapping, order, convention, edits }),
          ...(action === 'confirm'
            ? {
                preview: review!.preview,
                selected: [...selected],
                confirm: true,
              }
            : {}),
        },
      )
      if (result.duplicate || action === 'confirm') {
        reset()
        if (result.can_retry) setText(body.text)
        setReceipt(result)
        setHistoryPage(1)
        void history.refetch()
      } else if (action === 'detect' || action === 'retry') {
        setRetry(body.retry)
        setReceipt(undefined)
        setConvention(result.convention ?? '')
        setText(body.text)
        setSource(result)
        map(result.suggested)
      } else {
        setReview(result)
        setDirty(false)
        select(cleanSelection(result.rows))
        setPage(0)
        setIssues(false)
      }
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Could not process this file.',
      )
    } finally {
      setBusy(false)
    }
  }
  const visible = columns.filter((key) =>
    key === 'amount'
      ? convention !== 'split'
      : ['debit', 'credit'].includes(key)
        ? convention === 'split'
        : true,
  )
  const validMap =
    (!source?.ambiguous || order !== 'auto') &&
    convention &&
    visible
      .filter((key) =>
        ['date', 'description', 'amount', 'debit', 'credit'].includes(key),
      )
      .every((k) => mapping[k] != null) &&
    new Set(Object.values(mapping)).size === Object.keys(mapping).length
  async function create(kind: string, name: string) {
    setBusy(true)
    setError('')
    try {
      await authenticated(
        user!,
        '/categories/' + crypto.randomUUID() + '?revision=0',
        'PUT',
        { kind, name },
      )
      await ledger.refetch()
      await run('preview')
    } catch {
      setError('Could not create category. Check its name and try again.')
    } finally {
      setBusy(false)
    }
  }
  const duplicates =
    review?.rows.filter((r) => r.flags.includes('Possible duplicate')).length ??
    0
  const flagged = review?.rows.filter((r) => r.error || r.flags.length) ?? []
  const rows = (issues ? flagged : review?.rows) ?? []
  const invalid = review?.rows.filter((r) => r.error).length ?? 0
  return (
    <div className="finance">
      <div className="spread">
        <div>
          <p className="eyebrow">Transactions</p>
          <h1>Import CSV</h1>
        </div>
        <Link className="action" to="/transactions">
          Back to transactions
        </Link>
      </div>
      <div className="steps">
        {['Upload', 'Review', 'Confirm'].map((label, i) => (
          <div className="flex items-center gap-2" key={label}>
            {i > 0 && '→'}
            <span
              aria-current={
                (receipt || confirming ? 2 : source ? 1 : 0) === i
                  ? 'step'
                  : undefined
              }
            >
              {label}
            </span>
          </div>
        ))}
      </div>
      {!source && (
        <section className="surface">
          <div className="spread">
            <h2>Choose an account and statement</h2>
            <button
              className="action inline-flex gap-2"
              onClick={async () => {
                try {
                  const blob = await authenticated<Blob>(
                    user!,
                    '/imports/sample',
                    'GET',
                  )
                  const link = document.createElement('a')
                  link.href = URL.createObjectURL(blob)
                  link.download = 'spendwise-synthetic.csv'
                  link.click()
                  setTimeout(() => URL.revokeObjectURL(link.href), 1000)
                } catch {
                  setError('Could not download the sample. Try again.')
                }
              }}
            >
              <Download />
              Synthetic sample CSV
            </button>
          </div>
          <p className="muted mb-4">
            UTF-8 · 10 MiB maximum · up to 5,000 rows. You can also{' '}
            <Link className="action" to="/transactions">
              enter transactions manually
            </Link>
            .
          </p>
          {ledger.isPending ? (
            <p role="status">Loading accounts…</p>
          ) : ledger.isError ? (
            <button onClick={() => ledger.refetch()}>
              Retry loading accounts
            </button>
          ) : !active.length ? (
            <Link className="action" to="/accounts?add=account">
              Create an account first
            </Link>
          ) : (
            <>
              <div className="flex items-end flex-wrap gap-4">
                <label>
                  Destination account
                  <select
                    disabled={busy || !!source}
                    value={account}
                    onChange={(e) => {
                      reset()
                      setAccount(e.target.value)
                    }}
                  >
                    <option value="">Select account</option>
                    {active.map((a) => (
                      <option value={a.id} key={a.id}>
                        {a.name}
                      </option>
                    ))}
                  </select>
                </label>
                <label
                  className="drop"
                  onDragOver={(e) => e.preventDefault()}
                  onDrop={(e) => {
                    e.preventDefault()
                    if (account && !busy && e.dataTransfer.files[0])
                      void run('detect', e.dataTransfer.files[0])
                  }}
                >
                  Drop a CSV here or choose a file
                  <input
                    key={fileKey}
                    disabled={!account || busy || !!source}
                    type="file"
                    accept=".csv,text/csv"
                    onChange={(e) => {
                      const file = e.target.files?.[0]
                      if (file) void run('detect', file)
                      e.target.value = ''
                    }}
                  />
                </label>
              </div>
            </>
          )}
        </section>
      )}
      {source && (
        <div className="spread">
          <b>
            {active.find((a) => a.id === account)?.name} ·{' '}
            {retry ? 'Skipped rows only' : source.total + ' statement rows'}
          </b>
          <button disabled={busy} className="action" onClick={reset}>
            Cancel import
          </button>
        </div>
      )}
      {source && !review && (
        <section className="surface">
          <h2>Check statement columns</h2>
          <fieldset disabled={busy} className="grid gap-4">
            <div className="flex gap-3 flex-wrap">
              <label>
                Amount convention
                <select
                  value={convention}
                  onChange={(e) => {
                    const next = e.target.value
                    setConvention(next)
                    const updated = { ...source.suggested, ...mapping }
                    for (const k of next === 'split'
                      ? ['amount']
                      : ['debit', 'credit'])
                      delete updated[k]
                    map(updated)
                  }}
                >
                  <option value="">Choose how money moves</option>
                  <option value="split">
                    Debit = expense, credit = income
                  </option>
                  <option value="signed">
                    Negative = expense, positive = income
                  </option>
                  <option value="reverse">
                    Positive = expense, negative = income
                  </option>
                </select>
              </label>
              <label>
                Date convention
                <select
                  value={order}
                  onChange={(e) => setOrder(e.target.value)}
                >
                  <option value="auto">Unambiguous dates only</option>
                  <option value="dmy">Day first · DD/MM/YYYY</option>
                  <option value="mdy">Month first · MM/DD/YYYY</option>
                </select>
              </label>
            </div>
            {source.ambiguous && order === 'auto' && (
              <p className="problem">
                These dates could be read two ways. Choose day first or month
                first.
              </p>
            )}
            {convention && (
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                {visible.map((key) => (
                  <label className="capitalize" key={key}>
                    {key}
                    <select
                      value={mapping[key] ?? ''}
                      onChange={(e) => {
                        const next = { ...mapping }
                        if (!e.target.value) delete next[key]
                        else next[key] = Number(e.target.value)
                        map(next)
                      }}
                    >
                      <option value="">
                        {[
                          'amount',
                          'date',
                          'description',
                          'debit',
                          'credit',
                        ].includes(key)
                          ? 'Select column'
                          : 'Ignore'}
                      </option>
                      {source.headers.map((h, i) => (
                        <option key={i} value={i}>
                          {h}
                        </option>
                      ))}
                    </select>
                  </label>
                ))}
              </div>
            )}
            <small>
              Use each column once. Balances are validated only. Search, create
              or correct categories in review.
            </small>
            <Button
              className="justify-self-start"
              disabled={!validMap}
              onClick={() => run('preview')}
            >
              Preview transactions
            </Button>
          </fieldset>
        </section>
      )}
      {review && !confirming && (
        <section className="surface review">
          <div className="spread">
            <h2>Review transactions</h2>
            <button
              disabled={busy}
              className="action"
              onClick={() => {
                setReview(undefined)
                setEdits({})
              }}
            >
              Change mapping
            </button>
          </div>
          <p>
            {review.rows.length} {review.rows.length === 1 ? 'row' : 'rows'} ·{' '}
            {invalid} invalid · {duplicates} duplicates ·{' '}
            {flagged.length - invalid} need review · {selected.size} selected
          </p>
          <p className="callout">
            Verify each selection. Leave refunds and transfers unchecked and
            record them separately. Dates up to the opening balance affect
            history only.
          </p>
          <fieldset disabled={busy} className="min-w-0 grid gap-3">
            <div className="flex flex-wrap gap-4">
              <button
                className="action"
                onClick={() => {
                  setIssues(!issues)
                  setPage(0)
                }}
              >
                {issues ? 'Show all rows' : 'Show issues only'}
              </button>
              <button
                className="action"
                onClick={() => select(cleanSelection(review.rows))}
              >
                Select unflagged only
              </button>
              <button className="action" onClick={() => select(new Set())}>
                Clear selections
              </button>
            </div>
            <div
              className="overflow-auto max-h-[34rem]"
              tabIndex={0}
              aria-label="CSV preview"
            >
              {rows.slice(page * 25, page * 25 + 25).map((r) => {
                const value = (k: string) => edits[r.number]?.[k] ?? r.fields[k]
                const name = value('category').trim()
                const options =
                  ledger.data?.categories.filter(
                    (c) => !c.archived && c.kind === r.kind,
                  ) ?? []
                const unknown =
                  r.kind &&
                  name &&
                  ![
                    'uncategorized',
                    ...options.map((c) => c.name!.toLowerCase()),
                  ].includes(name.toLowerCase())
                const matches = review.rows.filter(
                  (o) =>
                    o.kind === r.kind &&
                    o.fields.category.toLowerCase() ===
                      r.fields.category.toLowerCase(),
                )
                function update(targets: Row[], key: string, v: string) {
                  const next = { ...edits }
                  for (const row of targets)
                    next[row.number] = { ...next[row.number], [key]: v }
                  setDirty(true)
                  setEdits(next)
                }
                return (
                  <article className="reviewRow" key={r.number}>
                    <div className="spread">
                      <label className="flex! items-center gap-2">
                        <input
                          aria-label={'Include row ' + r.number}
                          type="checkbox"
                          disabled={!!r.error || dirty}
                          checked={selected.has(r.number)}
                          onChange={() => {
                            const next = new Set(selected)
                            if (!next.delete(r.number)) next.add(r.number)
                            select(next)
                          }}
                        />
                        Row {r.number}{' '}
                        {r.entry &&
                          ' · ' +
                            displayDate(r.entry.date) +
                            ' · ' +
                            r.entry.kind +
                            ' ' +
                            inr(r.entry.amount)}
                      </label>
                      <b className={r.error ? 'problem' : ''}>
                        {r.error || r.flags.join(' · ') || 'Ready'}
                      </b>
                    </div>
                    <div className="cells">
                      {Object.keys(r.fields).map((k) => (
                        <label key={k}>
                          {k}
                          <input
                            aria-label={k + ' row ' + r.number}
                            value={value(k)}
                            placeholder={
                              k === 'category' ? 'Uncategorized' : ''
                            }
                            list={
                              k === 'category'
                                ? 'options' + r.number
                                : undefined
                            }
                            onChange={(e) => update([r], k, e.target.value)}
                          />
                        </label>
                      ))}
                    </div>
                    <datalist id={'options' + r.number}>
                      <option value="Uncategorized" />
                      {options.map((c) => (
                        <option key={c.id} value={c.name} />
                      ))}
                    </datalist>
                    <div className="flex flex-wrap gap-3">
                      {unknown && (
                        <button
                          className="action"
                          onClick={() => create(r.kind!, name)}
                        >
                          Create {r.kind} category “{name}” now
                        </button>
                      )}
                      {name && (
                        <button
                          className="action"
                          onClick={() => update([r], 'category', '')}
                        >
                          Use Uncategorized
                        </button>
                      )}
                      {r.fields.category &&
                        matches.length > 1 &&
                        name !== r.fields.category && (
                          <button
                            className="action"
                            onClick={() => update(matches, 'category', name)}
                          >
                            Apply to all {matches.length} “{r.fields.category}”
                            rows
                          </button>
                        )}
                    </div>
                  </article>
                )
              })}
              {!rows.length && <p>No rows need review.</p>}
            </div>
            <div className="spread">
              <button disabled={!page} onClick={() => setPage(page - 1)}>
                Previous rows
              </button>
              <span>
                Page {page + 1} of {Math.max(1, Math.ceil(rows.length / 25))}
              </span>
              <button
                disabled={page * 25 + 25 >= rows.length}
                onClick={() => setPage(page + 1)}
              >
                Next rows
              </button>
            </div>
            <small>
              Edit a cell and recheck to apply corrections. Rechecking resets
              selections. You can retry unchecked rows.
            </small>
            <div className="flex gap-4 flex-wrap">
              <button className="action" onClick={() => run('preview')}>
                Recheck rows
              </button>
              <Button
                disabled={!selected.size || dirty || busy}
                onClick={() => confirm(true)}
              >
                <Upload />
                Continue to confirmation
              </Button>
            </div>
          </fieldset>
        </section>
      )}
      {review && confirming && (
        <section className="surface">
          <h2>Confirm transactions</h2>
          <p>
            {selected.size} selected · {review.rows.length - selected.size}{' '}
            skipped · {invalid} invalid · {duplicates} possible duplicates
          </p>
          <div className="max-h-64 overflow-auto">
            {review.rows
              .filter((r) => !selected.has(r.number) || r.flags.length)
              .map((r) => (
                <div key={r.number} className="item">
                  Row {r.number} ·{' '}
                  {selected.has(r.number) ? 'Included' : 'Skipped'} ·{' '}
                  {r.error || r.flags.join(' · ') || 'Not selected'}
                </div>
              ))}
          </div>
          <div className="spread mt-4">
            <button disabled={busy} onClick={() => confirm(false)}>
              Back to review
            </button>
            <Button disabled={busy} onClick={() => run('confirm')}>
              Confirm import of {selected.size}
            </Button>
          </div>
        </section>
      )}
      {busy && <p role="status">Processing CSV…</p>}
      {error && <p role="alert">{error}</p>}
      {receipt && (
        <section role="status" className="surface">
          <h2>
            {receipt.duplicate
              ? 'Already imported. No additional transactions created.'
              : 'Imported ' +
                receipt.accepted +
                ' of ' +
                (receipt.total - receipt.previously_imported) +
                ' transactions.'}
          </h2>
          <p>
            {receipt.previously_imported} previously imported ·{' '}
            {receipt.total - receipt.accepted - receipt.previously_imported}{' '}
            skipped{' '}
            {receipt.skipped &&
              ' · ' +
                receipt.invalid +
                ' invalid · ' +
                receipt.duplicates +
                ' possible duplicates'}
          </p>
          <div className="max-h-48 overflow-auto">
            {receipt.skipped?.map((r) => (
              <div className="item" key={r.number}>
                Row {r.number} · {r.reason}
              </div>
            ))}
          </div>
          <div className="spread mt-3">
            {receipt.can_retry && (
              <Button disabled={busy} onClick={() => run('retry')}>
                Retry skipped rows
              </Button>
            )}
            <Link className="action" to="/transactions">
              View transactions
            </Link>
          </div>
        </section>
      )}
      <section className="surface">
        <h2>Import history</h2>
        {history.isPending ? (
          <p>Loading history…</p>
        ) : history.isError ? (
          <button onClick={() => history.refetch()}>Retry history</button>
        ) : !history.data.batches.length ? (
          <p className="muted">No confirmed imports yet.</p>
        ) : (
          history.data.batches.map((b) => (
            <div key={b.id} className="item">
              <span>
                {ledger.data?.accounts.find((a) => a.id === b.account)?.name} ·{' '}
                {new Date(b.created_at).toLocaleDateString('en-GB', {
                  timeZone: profile!.timezone,
                })}
              </span>
              <strong>
                {b.accepted} of {b.total} imported
              </strong>
            </div>
          ))
        )}
        <div className="spread">
          {historyPage > 1 && (
            <button onClick={() => setHistoryPage(historyPage - 1)}>
              Newer imports
            </button>
          )}
          {history.data?.more && (
            <button onClick={() => setHistoryPage(historyPage + 1)}>
              Older imports
            </button>
          )}
        </div>
      </section>
    </div>
  )
}
