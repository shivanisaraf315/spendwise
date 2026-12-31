import { LabNav } from '../stress/LabNav'
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Calculator, ShieldCheck } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { useSession } from '../identity/Session'
import { authenticated } from '../identity/firebase'
import { format } from '../dashboard/model'
import { displayDate } from '../ledger/model'
import {
  keys,
  labels,
  methods,
  makePurchase,
  validate,
  type Purchase,
  type Workspace,
  type Result,
  type Method,
  type Saved,
} from './model'
import { Report, Compare } from './Report'
import '../dashboard/finance.css'
import './lab.css'

export default function DecisionLab() {
  const { user } = useSession()
  const q = useQuery({
    queryKey: ['purchases', user!.uid],
    queryFn: () => authenticated<Workspace>(user!, '/purchases', 'GET'),
    gcTime: 0,
    retry: 1,
    refetchOnWindowFocus: false,
  })
  if (q.isError)
    return (
      <p role="alert">
        Could not load your finances.{' '}
        <Button onClick={() => q.refetch()}>Retry</Button>
      </p>
    )
  if (!q.data) return <p role="status">Loading your financial plan…</p>
  return (
    <>
      <LabNav />
      <Lab key={user!.uid} d={q.data} refresh={() => q.refetch()} />
    </>
  )
}

function Lab({
  d,
  refresh,
}: {
  d: Workspace
  refresh: () => Promise<unknown>
}) {
  const { user } = useSession()
  const [p, set] = useState(() => makePurchase(d.today))
  const [result, show] = useState<Result>()
  const [pin, compare] = useState<{ p: Purchase; r: Result }>()
  const [busy, lock] = useState(false)
  const [message, notify] = useState('')
  const [error, fail] = useState('')
  const [remove, confirm] = useState('')
  const goal = d.goals.find((g) => g.id === p.goal)
  const selected = result?.options.find((o) => o.method === p.method)
  function update(x: Partial<Purchase>) {
    set({ ...p, ...x })
    show(undefined)
    fail('')
    notify('')
  }
  async function run(task: () => Promise<void>) {
    lock(true)
    fail('')
    notify('')
    try {
      await task()
    } catch (e) {
      fail(
        e instanceof Error
          ? e.message
          : 'Unable to process this scenario. Try again.',
      )
    } finally {
      lock(false)
    }
  }
  function calculate(input: Purchase, saved = false) {
    const problem = validate(input, d)
    if (problem) {
      fail(problem)
      return
    }
    run(async () => {
      const r = await authenticated<Result>(
        user!,
        '/purchases/evaluate',
        'POST',
        input,
      )
      if (saved) {
        compare({ p: input, r })
        notify('Saved inputs recalculated with current records.')
      } else {
        if (input.planned !== p.planned)
          notify(
            'Scenario updated and recalculated for ' +
              displayDate(input.planned),
          )
        set(input)
        show(r)
      }
      requestAnimationFrame(() => {
        const el = document.getElementById(saved ? 'comparison' : 'assessment')
        el?.focus()
        el?.scrollIntoView({ block: 'start' })
      })
    })
  }
  function save() {
    run(async () => {
      await authenticated(
        user!,
        '/purchases/saved/' + crypto.randomUUID(),
        'PUT',
        p,
      )
      await refresh()
      notify('Hypothetical scenario saved.')
    })
  }
  function discard(s: Saved) {
    run(async () => {
      await authenticated(user!, '/purchases/saved/' + s.id, 'DELETE')
      await refresh()
      confirm('')
      compare(undefined)
      notify('Saved scenario deleted.')
    })
  }
  function reopen(s: Saved) {
    update(s.inputs)
    notify(
      'Saved inputs restored. Review the date and estimates, then recalculate with current records.',
    )
    document.getElementById('purchase')?.focus()
  }
  const amount = (
    key:
      | 'price'
      | 'charges'
      | 'fee'
      | 'rate'
      | 'term'
      | 'down'
      | 'buffer'
      | 'horizon'
      | 'dti_limit',
    title: string,
    max?: number,
  ) => (
    <label>
      {title}
      <input
        name={key}
        type="number"
        min={
          key === 'term' || key === 'horizon'
            ? 1
            : key === 'price' || key === 'dti_limit'
              ? 0.01
              : 0
        }
        max={max}
        step={
          key === 'term' || key === 'horizon'
            ? 1
            : key === 'rate'
              ? 0.0001
              : 0.01
        }
        required={
          key !== 'dti_limit' &&
          !(p.method === 'cash' && ['term', 'rate'].includes(key))
        }
        value={p[key] ?? ''}
        onChange={(e) =>
          update({
            [key]:
              key === 'term' || key === 'horizon'
                ? Number(e.target.value) || null
                : e.target.value ||
                  (['rate', 'dti_limit'].includes(key) ? null : ''),
          })
        }
      />
    </label>
  )
  return (
    <div className="finance lab">
      <header className="spread">
        <div>
          <p className="eyebrow">Financial Decision Lab</p>
          <h1>Purchase simulator</h1>
        </div>
        <a href="#saved">Saved scenarios ({d.saved.length})</a>
      </header>
      <p className="spread">
        <span>
          <ShieldCheck className="inline" size={17} /> Simulation only. Your
          accounts, loans and goals stay unchanged.
        </span>
        Estimates only. Seek professional advice for financial decisions.
      </p>
      {error && (
        <p className="callout" role="alert">
          {error}
        </p>
      )}
      {message && (
        <p role="status" className="callout">
          {message}
        </p>
      )}
      <div className="labGrid">
        <div className="labStack">
          <form
            className="surface"
            id="purchase"
            tabIndex={-1}
            onSubmit={(e) => {
              e.preventDefault()
              calculate(p)
            }}
          >
            <fieldset disabled={busy}>
              <h2>Plan a purchase</h2>
              <div className="labFields">
                <label>
                  Purchase name
                  <input
                    name="name"
                    required
                    placeholder="e.g. Laptop"
                    value={p.name}
                    onChange={(e) => update({ name: e.target.value })}
                  />
                </label>
                <label>
                  Category
                  <input
                    name="category"
                    required
                    placeholder="e.g. Electronics"
                    value={p.category}
                    onChange={(e) => update({ category: e.target.value })}
                  />
                </label>
                {amount('price', 'Price (₹)')}
                <label>
                  Purchase date
                  <input
                    type="date"
                    required
                    min={d.today}
                    value={p.planned}
                    onChange={(e) => update({ planned: e.target.value })}
                  />
                </label>
                <label>
                  Priority
                  <select
                    value={p.priority}
                    onChange={(e) => update({ priority: e.target.value })}
                  >
                    {['essential', 'planned', 'optional'].map((v) => (
                      <option key={v} value={v}>
                        {v[0].toUpperCase() + v.slice(1)}
                      </option>
                    ))}
                  </select>
                </label>
                {amount('charges', 'Other charges (₹)')}
                <label className="wide">
                  Payment method
                  <select
                    name="method"
                    value={p.method}
                    onChange={(e) =>
                      update({
                        method: e.target.value as Method,
                        ...(e.target.value === 'emi' ? { down: '0' } : {}),
                      })
                    }
                  >
                    {Object.entries(methods).map(([k, v]) => (
                      <option key={k} value={k}>
                        {v}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="wide">
                  Upfront payment account
                  <select
                    value={p.account ?? ''}
                    onChange={(e) =>
                      update({ account: e.target.value || null })
                    }
                  >
                    <option value="">Combined liquid funds</option>
                    {d.accounts.map((a) => (
                      <option key={a.id} value={a.id}>
                        {a.name} · {format(a.balance)}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="wide">
                  Use savings goal
                  <select
                    value={p.goal ?? ''}
                    onChange={(e) => update({ goal: e.target.value || null })}
                  >
                    <option value="">Protect all goals</option>
                    {d.goals.map((g) => (
                      <option key={g.id} value={g.id}>
                        {g.name} · {format(g.allocated)}
                      </option>
                    ))}
                  </select>
                </label>
                {goal && (
                  <p className="wide callout">
                    {goal.progress}% funded · {format(goal.allocated)}{' '}
                    available. This simulation releases linked funds only for
                    this purchase.
                  </p>
                )}
              </div>
              <details open={p.method !== 'cash' || p.term != null}>
                <summary>
                  {p.method === 'cash'
                    ? 'Compare with EMI (optional)'
                    : 'Financing terms'}
                </summary>
                <div className="labFields">
                  {amount('rate', 'Annual rate (%)', 1000)}
                  {amount('term', 'Term (months)', 600)}
                  {p.method !== 'emi' && amount('down', 'Down payment (₹)')}
                  {amount('fee', 'Processing fee (₹)')}
                </div>
                <small>
                  Enter 0 for interest-free financing. Fees apply only to
                  financed options.
                </small>
                {p.method === 'cash' && (
                  <button
                    type="button"
                    onClick={() =>
                      update({ term: null, rate: null, fee: '0', down: '0' })
                    }
                  >
                    Clear quote
                  </button>
                )}
              </details>
              <details open={!!result?.context.missing.length}>
                <summary>Review assumptions & limits</summary>
                <p>
                  Blank uses your current plan. Enter 0 only if none. Amounts in
                  INR. Estimates apply only to this scenario.
                </p>
                <div className="labFields">
                  {keys.map((k) => (
                    <label key={k}>
                      {labels[k]}
                      <input
                        type="number"
                        name={k}
                        min={k === 'debt' ? Number(d.tracked) : 0}
                        step={k === 'months' ? 1 : 0.01}
                        max={k === 'months' ? 120 : undefined}
                        disabled={k === 'liquid' && !!d.accounts.length}
                        placeholder={String(d.values[k] ?? 'Unknown')}
                        value={p.overrides[k] ?? ''}
                        onChange={(e) =>
                          update({
                            overrides: {
                              ...p.overrides,
                              [k]: e.target.value || null,
                            },
                          })
                        }
                      />
                      <small>
                        {p.overrides[k] != null
                          ? 'Your estimate'
                          : d.sources[k]}
                      </small>
                    </label>
                  ))}
                  {amount('horizon', 'Look ahead (months)', 120)}
                  {amount('buffer', 'Caution cushion (₹)')}
                  {amount('dti_limit', 'Debt alert (optional %)', 100)}
                </div>
                <p>
                  The date must fall inside the outlook. The cushion and debt
                  alert flag risks. Reserve months also apply to new EMI.
                </p>
              </details>
              <Button type="submit">
                <Calculator size={17} />
                {busy ? 'Working…' : 'Calculate impact'}
              </Button>
              {error && <p role="alert">{error}</p>}
            </fieldset>
          </form>
          <article className="surface">
            <h2>Current commitments</h2>
            <div className="item">
              Card balances held back <b>{format(d.cards)}</b>
            </div>
            <div className="item">
              Monthly tracked loans <b>{format(d.tracked)}</b>
            </div>
            <div className="item">
              Emergency funds set aside <b>{format(d.designated)}</b>
            </div>
            <div className="item">
              Reserved savings <b>{format(d.allocated)}</b>
            </div>
            {d.goals.map((g) => (
              <div className="item" key={g.id}>
                {g.name} · {g.progress}% <b>{format(g.monthly)}/month</b>
              </div>
            ))}
          </article>
        </div>
        <section id="projection" aria-live="polite">
          {selected && result ? (
            <Report
              notice={message}
              result={result}
              o={selected}
              p={p}
              busy={busy}
              calculate={calculate}
              save={save}
            />
          ) : (
            <article className="surface" id="assessment" tabIndex={-1}>
              <p className="eyebrow">Starting point · {displayDate(d.today)}</p>
              <h2>{result?.verdict ?? 'Your financial baseline'}</h2>
              {result && (
                <p className="callout">
                  {result.reasons} {result.risks} {result.actions} Missing
                  inputs include{' '}
                  {result.context.missing.map((k) => labels[k]).join(', ')}.
                </p>
              )}
              {keys.map((k) => {
                const c = result?.context ?? d
                return (
                  <div key={k} className="item">
                    <span>
                      {labels[k]}
                      <small>{c.sources[k]}</small>
                    </span>
                    <b>{k === 'months' ? c.values[k] : format(c.values[k])}</b>
                  </div>
                )
              })}
              <p>
                Recorded monthly estimates use the median of the last three
                closed months from {displayDate(d.start)}. Review gaps and
                exceptional activity before calculating.
              </p>
              {d.warnings.map((w) => (
                <p key={w}>{w}</p>
              ))}
            </article>
          )}
          {pin && (
            <article className="surface wide" id="comparison" tabIndex={-1}>
              <div className="spread">
                <h2>Recalculated comparison</h2>
                <button onClick={() => compare(undefined)}>Dismiss</button>
              </div>
              <Compare
                rows={[
                  ...(selected ? [{ name: p.name, o: selected }] : []),
                  ...pin.r.options
                    .filter((o) => o.method === pin.p.method)
                    .map((o) => ({ name: pin.p.name, o })),
                ]}
              />
              {pin.r.verdict}
            </article>
          )}
        </section>
      </div>
      <section id="saved" className="surface">
        <h2>Saved scenarios</h2>
        <p>
          Reopen to edit saved inputs. Compare recalculates with current records
          and keeps your saved overrides. Update expired dates before comparing.
        </p>
        {!d.saved.length && (
          <p>Calculate a purchase to save your first scenario.</p>
        )}
        {d.saved.map((s) => (
          <div key={s.id} className="item">
            <details>
              <summary>
                {s.inputs.name} · {format(s.inputs.price)} ·{' '}
                {methods[s.inputs.method]}
              </summary>
              Saved baseline on {displayDate(s.assumptions.today)}
              {keys.map((k) => (
                <p key={k}>
                  {labels[k]} · {s.assumptions.values[k] ?? '—'} (
                  {s.assumptions.sources[k]})
                </p>
              ))}
            </details>
            <fieldset disabled={busy} className="spread labActions">
              <button onClick={() => reopen(s)}>Reopen</button>
              <button onClick={() => calculate(s.inputs, true)}>Compare</button>
              {remove === s.id ? (
                <>
                  <span>Delete this saved simulation?</span>
                  <button className="labLoss" onClick={() => discard(s)}>
                    Confirm deletion
                  </button>
                  <button onClick={() => confirm('')}>Cancel</button>
                </>
              ) : (
                <button className="labLoss" onClick={() => confirm(s.id)}>
                  Delete scenario
                </button>
              )}
            </fieldset>
          </div>
        ))}
        {error && <p>{error}</p>}
      </section>
    </div>
  )
}
