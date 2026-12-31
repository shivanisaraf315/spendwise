import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Activity, ShieldCheck } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { useSession } from '../identity/Session'
import { authenticated } from '../identity/firebase'
import { format } from '../dashboard/model'
import { displayDate } from '../ledger/model'
import { keys, labels } from '../purchases/model'
import { LabNav } from './LabNav'
import { Editor } from './Editor'
import { Results, Comparison } from './Results'
import {
  initial,
  validate,
  type Data,
  type Scenario,
  type Report,
  type Saved,
} from './model'
import '../dashboard/finance.css'
import '../purchases/lab.css'
import './stress.css'

export default function Stress() {
  const { user } = useSession()
  const query = useQuery({
    queryKey: ['stress', user!.uid],
    queryFn: () => authenticated<Data>(user!, '/stress', 'GET'),
    gcTime: 0,
    retry: 1,
    refetchOnWindowFocus: false,
  })
  return (
    <>
      <LabNav />
      {query.isError ? (
        <p role="alert">
          Unable to load your plan.{' '}
          <Button onClick={() => query.refetch()}>Retry</Button>
        </p>
      ) : query.data ? (
        <Workspace
          key={user!.uid}
          data={query.data}
          refresh={() => query.refetch()}
        />
      ) : (
        <p role="status">Loading current finances…</p>
      )}
    </>
  )
}

function Workspace({
  data: d,
  refresh,
}: {
  data: Data
  refresh: () => Promise<unknown>
}) {
  const { user } = useSession()
  const [p, set] = useState(() => initial(d.today))
  const [result, show] = useState<Report>()
  const [other, compare] = useState<{ title: string; r: Report }>()
  const [busy, lock] = useState(false)
  const [message, notify] = useState('')
  const [error, fail] = useState('')
  const [remove, confirm] = useState('')
  const focus = (id: string) =>
    requestAnimationFrame(() => {
      const el = document.getElementById(id)
      el?.focus()
      el?.scrollIntoView({ block: 'start' })
    })
  function update(x: Partial<Scenario>) {
    set({ ...p, ...x })
    show(undefined)
    fail('')
    notify('')
  }
  async function run(action: () => Promise<void>) {
    lock(true)
    fail('')
    notify('')
    try {
      await action()
    } catch (e) {
      fail(e instanceof Error ? e.message : 'Unable to calculate. Try again.')
      focus('stressError')
    } finally {
      lock(false)
    }
  }
  function calculate(input: Scenario, saved = false) {
    const error = validate(input, d.today)
    if (error) {
      fail(error)
      focus('stressError')
      return
    }
    run(async () => {
      const r = await authenticated<Report>(
        user!,
        '/stress/evaluate',
        'POST',
        input,
      )
      if (r.context.missing.length) {
        if (saved) {
          fail('Reopen the saved scenario to supply missing estimates.')
          focus('stressError')
          return
        }
        const details = document.querySelector<HTMLDetailsElement>(
          '#stressInput details',
        )
        if (details) details.open = true
      }
      if (saved) {
        compare({ title: input.name, r })
        focus('stressComparison')
      } else {
        show(r)
        focus('stressResult')
      }
    })
  }
  function save() {
    run(async () => {
      await authenticated(
        user!,
        '/stress/saved/' + crypto.randomUUID(),
        'PUT',
        p,
      )
      await refresh()
      notify('Stress scenario saved.')
      focus('stressSaved')
    })
  }
  function discard(s: Saved) {
    run(async () => {
      await authenticated(user!, '/stress/saved/' + s.id, 'DELETE')
      await refresh()
      confirm('')
      compare(undefined)
      notify('Stress scenario deleted.')
    })
  }
  const ready = result && !result.context.missing.length
  const c = result?.context ?? d
  return (
    <div className="finance lab stress">
      <header className="spread">
        <div>
          <p className="eyebrow">Financial Decision Lab</p>
          <h1>Financial stress test</h1>
        </div>
        <a href="#stressSaved">Saved scenarios ({d.saved.length})</a>
      </header>
      <p>
        <ShieldCheck size={17} /> Simulations leave your accounts and plans
        unchanged. Projections are estimates. Each monthly cycle starts on the
        anniversary of {displayDate(d.today)}.
      </p>
      {error && (
        <p className="callout" id="stressError" tabIndex={-1} role="alert">
          {error}
        </p>
      )}
      <div className="labGrid">
        <form
          id="stressInput"
          tabIndex={-1}
          className="surface"
          onSubmit={(e) => {
            e.preventDefault()
            calculate(p)
          }}
        >
          <fieldset disabled={busy}>
            <Editor p={p} d={d} update={update} />
            <Button type="submit">
              <Activity size={18} />
              {busy ? 'Working…' : 'Run stress test'}
            </Button>
          </fieldset>
        </form>
        <section className="labStack" id="stressResult" tabIndex={-1}>
          {ready ? (
            <>
              <div className="spread">
                <h2>{p.name}</h2>
                <Button disabled={busy} onClick={save}>
                  Save stress scenario
                </Button>
              </div>
              <Results r={result} />
            </>
          ) : (
            <article className="surface">
              {result && (
                <p className="assessmentBox labCaution" role="alert">
                  <b>Insufficient information</b> · Add estimates for{' '}
                  {c === d
                    ? ''
                    : result.context.missing
                        .map((k) => labels[k])
                        .join(', ')}{' '}
                  under Financial assumptions.
                </p>
              )}
              <h2>Starting finances</h2>
              <div className="labFields">
                {[
                  ['Liquid balance', format(c.values.liquid)],
                  ['Designated reserve', format(p.designated ?? d.designated)],
                  ['Goal allocations', format(d.allocated)],
                  ['Card payments', format(d.cards)],
                ].map(([k, v]) => (
                  <div className="labMetric" key={k}>
                    <small>{k}</small>
                    <strong>{v}</strong>
                  </div>
                ))}
              </div>
              <h3>Monthly assumptions</h3>
              {keys
                .filter((k) => k !== 'liquid')
                .map((k) => (
                  <div key={k} className="item">
                    <span>
                      {labels[k]}
                      <small>
                        {p.overrides[k] != null
                          ? 'Your estimate'
                          : c.sources[k]}
                      </small>
                    </span>
                    <b>
                      {k === 'months'
                        ? (p.overrides[k] ?? c.values[k])
                        : format(p.overrides[k] ?? c.values[k])}
                    </b>
                  </div>
                ))}
              <p>
                Tracked repayments of {format(d.tracked)} are included in debt.
                The median uses three closed months of ledger history. Review
                any missing values above.
              </p>
              {d.warnings.map((w) => (
                <small key={w}>{w}</small>
              ))}
            </article>
          )}
        </section>
      </div>
      {ready && (
        <details className="surface">
          <summary>Sources used for this run</summary>
          {keys.map((k) => (
            <div key={k} className="item">
              {labels[k]} · {c.sources[k]}
              <b>{k === 'months' ? c.values[k] : format(c.values[k])}</b>
            </div>
          ))}
          {result.context.warnings.map((w) => (
            <p key={w}>{w}</p>
          ))}
        </details>
      )}
      {other && (
        <article id="stressComparison" tabIndex={-1} className="surface">
          <div className="spread">
            <h2>Recalculated comparison</h2>
            <Button onClick={() => compare(undefined)}>Dismiss</Button>
          </div>
          <p>
            Current records with each plan’s own overrides. Check the horizon
            before comparing runway.
          </p>
          <Comparison
            plans={
              ready
                ? [
                    [p.name + ' · ' + p.horizon + ' mo', result.stress],
                    [
                      other.title + ' · ' + other.r.stress.rows.length + ' mo',
                      other.r.stress,
                    ],
                  ]
                : [[other.title, other.r.stress]]
            }
          />
        </article>
      )}
      <section className="surface" id="stressSaved" tabIndex={-1}>
        <h2>Saved stress scenarios</h2>
        {message && <p role="status">{message}</p>}
        <p>
          {d.saved.length
            ? 'Reopen to edit saved inputs. Compare uses current records and keeps saved overrides. Update dates that have passed.'
            : 'Run a test to save a hypothetical plan. You can compare it later with updated financial records.'}
        </p>
        {d.saved.map((s) => (
          <div className="item" key={s.id}>
            <details>
              <summary>
                {s.inputs.name} · {s.inputs.horizon} months
              </summary>
              Saved assumptions on {displayDate(s.assumptions.today)}
              {keys.map((k) => (
                <p key={k}>
                  {labels[k]} · {s.assumptions.values[k] ?? '—'} (
                  {s.assumptions.sources[k]})
                </p>
              ))}
              <p>Designated reserve · {format(s.assumptions.designated)}</p>
            </details>
            <fieldset disabled={busy} className="spread labActions">
              <button
                onClick={() => {
                  update(s.inputs)
                  notify(
                    'Saved inputs restored. Recalculate with current finances.',
                  )
                  focus('stressInput')
                }}
              >
                Reopen
              </button>
              <button onClick={() => calculate(s.inputs, true)}>Compare</button>
              {remove === s.id ? (
                <>
                  <span>Delete this hypothetical plan?</span>
                  <button className="labLoss" onClick={() => discard(s)}>
                    Confirm deletion
                  </button>
                  <button onClick={() => confirm('')}>Cancel</button>
                </>
              ) : (
                <button onClick={() => confirm(s.id)}>Delete scenario</button>
              )}
            </fieldset>
          </div>
        ))}
      </section>
    </div>
  )
}
