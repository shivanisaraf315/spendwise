import { useEffect, useState } from 'react'
import { Plus } from 'lucide-react'
import { useQuery } from '@tanstack/react-query'
import { Link, useSearchParams } from 'react-router'
import { Button } from '@/components/ui/button'
import { authenticated } from '../identity/firebase'
import { useSession } from '../identity/Session'
import { Editor } from './Editor'
import {
  displayDate,
  inr,
  type Draft,
  type Snapshot,
  type Resource,
  type Row,
} from './model'
import './ledger.css'

export function Ledger({ accounts = false }: { accounts?: boolean }) {
  const { user } = useSession()
  const [search] = useSearchParams()
  const [draft, edit] = useState<Draft | undefined>(() => {
    const add = search.get('add')
    if (accounts && add === 'account') return { resource: 'accounts', row: {} }
    if (!accounts && (add === 'income' || add === 'expense'))
      return { resource: 'transactions', row: { kind: add } }
  })
  const [notice, setNotice] = useState('')
  useEffect(() => {
    if (!notice) return
    const timer = setTimeout(() => setNotice(''), 5000)
    return () => clearTimeout(timer)
  }, [notice])
  const [filter, setFilter] = useState(() => {
    const params = new URLSearchParams()
    for (const key of [
      'account',
      'category',
      'kind',
      'start',
      'end',
      'uncategorized',
    ]) {
      const value = search.get(key)
      if (value && !accounts) params.set(key, value)
    }
    return params.toString()
  })
  const [page, setPage] = useState(1)
  const { data, isError, refetch, isFetching } = useQuery({
    queryKey: ['ledger', user?.uid, filter, page],
    queryFn: () =>
      authenticated<Snapshot>(
        user!,
        '/ledger?page=' + page + '&' + filter,
        'GET',
      ),
    gcTime: 0,
    retry: false,
  })
  if (!data)
    return isError ? (
      <Button onClick={() => refetch()}>Ledger unavailable · Retry</Button>
    ) : (
      <p role="status">Loading ledger…</p>
    )
  const active = data.accounts.filter((a) => !a.archived)
  const name = (id?: string) => data.accounts.find((a) => a.id === id)?.name
  function actions(resource: Resource, row: Row) {
    return (
      !row.archived &&
      !row.builtin && (
        <div className="flex items-center gap-4 text-sm font-semibold flex-wrap">
          {resource === 'accounts' && (
            <Button
              onClick={() =>
                edit({ resource: 'transactions', row: { account: row.id } })
              }
            >
              <Plus aria-hidden="true" /> Add transaction
            </Button>
          )}
          {row.kind === 'expense' &&
            row.remaining &&
            !/^0(\.00)?$/.test(row.remaining) &&
            active.some((a) => a.id === row.account) && (
              <button
                onClick={() =>
                  edit({
                    resource,
                    row: {
                      original: row.id,
                      remaining: row.remaining,
                      account: row.account,
                      category: row.category,
                      kind: 'refund',
                      date: row.date,
                    },
                  })
                }
              >
                Refund
              </button>
            )}
          <button onClick={() => edit({ resource, row })}>Edit</button>
          <button onClick={() => edit({ resource, row, remove: true })}>
            {resource === 'transactions' ? 'Delete' : 'Archive'}
          </button>
        </div>
      )
    )
  }
  const params = new URLSearchParams(filter)
  return (
    <section className="ledger grid gap-5">
      <div className="line">
        <h1 className="text-2xl font-bold">
          {accounts ? 'Accounts' : 'Transactions'}
        </h1>
        {accounts ? (
          <Button onClick={() => edit({ resource: 'accounts', row: {} })}>
            Add account
          </Button>
        ) : active.length ? (
          <div className="flex flex-wrap gap-3 items-center">
            <Link className="action" to="/imports">
              Import CSV
            </Link>
            <Button
              className="w-full sm:w-auto"
              onClick={() => edit({ resource: 'transactions', row: {} })}
            >
              <Plus aria-hidden="true" /> Add transaction
            </Button>
          </div>
        ) : (
          <div className="flex gap-3 items-center flex-wrap">
            <Link to="/imports" className="action">
              Import CSV
            </Link>
            <Link
              className="rounded-lg bg-primary text-primary-foreground px-4 py-3 font-semibold"
              to="/accounts"
            >
              Add an account to begin
            </Link>
          </div>
        )}
      </div>
      {isError ? (
        <button role="alert" onClick={() => refetch()}>
          Could not refresh. Retry
        </button>
      ) : (
        <span
          role="status"
          className="empty:hidden fixed z-20 bottom-5 left-1/2 -translate-x-1/2 rounded-xl bg-foreground text-background px-5 py-3 text-center text-sm font-semibold shadow-lg pointer-events-none"
        >
          {notice || (isFetching ? 'Refreshing…' : '')}
        </span>
      )}
      {accounts ? (
        <div className="grid gap-4 md:grid-cols-2">
          {!data.accounts.length && (
            <p>
              Start with the closing balance of a bank account, cash, wallet or
              credit card.
            </p>
          )}
          {data.accounts.map((a) => (
            <article key={a.id} className="panel grid gap-3">
              <div className="line">
                <strong>{a.name}</strong>
                <span className="capitalize text-sm bg-secondary rounded-full px-3 py-1">
                  {a.kind}
                  {a.archived ? ' · Archived' : ''}
                </span>
              </div>
              <b className="text-2xl">
                {inr(a.balance!)} {a.kind === 'credit' ? 'owed' : ''}
              </b>
              <small>
                Opening {inr(a.opening!)} · {displayDate(a.as_of!)}
              </small>
              {actions('accounts', a)}
            </article>
          ))}
        </div>
      ) : (
        <>
          <div>
            <h2 className="font-semibold mb-3">
              All accounts ·{' '}
              {params.get('start') || params.get('end')
                ? [
                    params.get('start')
                      ? displayDate(params.get('start')!)
                      : 'Beginning',
                    params.get('end')
                      ? displayDate(params.get('end')!)
                      : 'Today',
                  ].join(' – ')
                : 'All dates'}
            </h2>
            <div className="grid grid-cols-2 xl:grid-cols-5 gap-3">
              {Object.entries(data.summary).map(([key, value]) => (
                <div className="panel" key={key}>
                  <small className="capitalize">
                    {{
                      expenses: 'Net expenses',
                      cash_flow: 'Net cash flow',
                      surplus: 'Economic surplus',
                    }[key] ?? key}
                  </small>
                  <strong className="block mt-2 text-lg">{inr(value)}</strong>
                </div>
              ))}
            </div>
          </div>
          <details className="panel">
            <summary id="categories">Categories</summary>
            <Button
              className="my-3"
              onClick={() => edit({ resource: 'categories', row: {} })}
            >
              Add category
            </Button>
            {data.categories.map((c) => (
              <div className="line py-2" key={c.id}>
                <span>
                  {c.name} · {c.kind}
                  {c.archived ? ' · Archived' : ''}
                </span>
                {actions('categories', c)}
              </div>
            ))}
          </details>
          <form
            className="panel grid gap-3 sm:grid-cols-2 lg:grid-cols-4 items-end"
            onSubmit={(e) => {
              e.preventDefault()
              const query = new URLSearchParams()
              new FormData(e.currentTarget).forEach((v, k) => {
                if (k === 'category' && v === 'none')
                  query.set('uncategorized', 'true')
                else if (v) query.set(k, String(v))
              })
              if ((query.get('start') ?? '') > (query.get('end') ?? '9999'))
                return setNotice('End date must follow start date.')
              setNotice('')
              setPage(1)
              setFilter(query.toString())
            }}
          >
            <label>
              Search
              <input
                name="q"
                maxLength={100}
                defaultValue={params.get('q') ?? ''}
              />
            </label>
            {(['account', 'category'] as const).map((key) => (
              <label key={key} className="capitalize">
                {key}
                <select
                  name={key}
                  defaultValue={
                    key === 'category' && params.has('uncategorized')
                      ? 'none'
                      : (params.get(key) ?? '')
                  }
                >
                  <option value="">All</option>
                  {key === 'category' && (
                    <option value="none">Uncategorized spending</option>
                  )}
                  {(key === 'account' ? data.accounts : data.categories).map(
                    (r) => (
                      <option key={r.id} value={r.id}>
                        {r.name}
                      </option>
                    ),
                  )}
                </select>
              </label>
            ))}
            <label>
              Type
              <select name="kind" defaultValue={params.get('kind') ?? ''}>
                <option value="">All</option>
                <option value="spending">Expenses and refunds</option>
                {['income', 'expense', 'transfer', 'refund'].map((k) => (
                  <option key={k}>{k}</option>
                ))}
              </select>
            </label>
            {['start', 'end'].map((k) => (
              <label key={k} className="capitalize">
                {k}
                <input
                  name={k}
                  type="date"
                  defaultValue={params.get(k) ?? ''}
                />
              </label>
            ))}
            <label>
              Sort
              <select name="sort" defaultValue={params.get('sort') ?? 'newest'}>
                {['newest', 'oldest', 'highest', 'lowest'].map((k) => (
                  <option key={k}>{k}</option>
                ))}
              </select>
            </label>
            <div className="flex gap-3">
              <Button type="submit">Apply</Button>
              <button
                type="button"
                onClick={(event) => {
                  event.currentTarget.form?.reset()
                  setFilter('')
                  setPage(1)
                  setNotice('')
                }}
              >
                Clear
              </button>
            </div>
          </form>
          <div className="panel divide-y">
            {!data.transactions.length && <p>No transactions to show.</p>}
            {data.transactions.map((t) => (
              <article className="line py-4" key={t.id}>
                <div className="grid gap-1">
                  <strong>{t.description || t.kind}</strong>
                  <small>
                    {displayDate(t.date!)} · {name(t.account)}
                    {t.destination
                      ? ' → ' + name(t.destination)
                      : ' · ' +
                        (data.categories.find((c) => c.id === t.category)
                          ?.name ?? 'Uncategorized')}
                  </small>
                  <span className="capitalize">
                    {t.kind} · {inr(t.amount!)}
                  </span>
                </div>
                {t.interest != null ? (
                  <small>
                    Loan repayment · {inr(t.principal!)} principal ·{' '}
                    {inr(t.interest)} interest
                  </small>
                ) : (
                  actions('transactions', t)
                )}
              </article>
            ))}
          </div>
          <div className="line">
            <button disabled={page === 1} onClick={() => setPage(page - 1)}>
              Previous
            </button>
            Page {page} · {data.count} results
            <button
              disabled={page * 10 >= data.count}
              onClick={() => setPage(page + 1)}
            >
              Next
            </button>
          </div>
        </>
      )}
      {draft && (accounts || active.length > 0) && (
        <Editor
          key={draft.row.id ?? draft.resource}
          draft={draft}
          data={data}
          close={() => edit(undefined)}
          save={async (id, kind, body) => {
            await authenticated(
              user!,
              '/' +
                draft.resource +
                '/' +
                id +
                '?revision=' +
                (draft.row.revision ?? 0),
              draft.remove ? 'DELETE' : 'PUT',
              body,
            )
            edit(undefined)
            const transaction = draft.resource === 'transactions'
            const subject = transaction
              ? kind
              : draft.resource === 'accounts'
                ? 'account'
                : 'category'
            const action = draft.remove
              ? transaction
                ? 'deleted'
                : 'archived'
              : draft.row.id
                ? 'updated'
                : transaction
                  ? 'recorded'
                  : 'created'
            setNotice(
              subject.charAt(0).toUpperCase() +
                subject.slice(1) +
                ' ' +
                action +
                '.',
            )
            await refetch()
          }}
        />
      )}
    </section>
  )
}
