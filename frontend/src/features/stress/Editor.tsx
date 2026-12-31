import {
  BriefcaseBusiness,
  HeartPulse,
  Home,
  Wallet,
  Users,
  Landmark,
  SlidersHorizontal,
  Plus,
} from 'lucide-react'
import { format } from '../dashboard/model'
import { keys, labels } from '../purchases/model'
import {
  shock,
  templates,
  type Shock,
  type Scenario,
  type Data,
  type Kind,
  type Field,
} from './model'
const icons = {
  job: BriefcaseBusiness,
  salary: Wallet,
  medical: HeartPulse,
  rent: Home,
  family: Users,
  emi: Landmark,
  custom: SlidersHorizontal,
}
function EventFields({
  e,
  change,
  today,
}: {
  e: Shock
  change: (x: Partial<Shock>) => void
  today: string
}) {
  const number = (
    k: Field,
    title: string,
    required = false,
    signed = false,
    max?: number,
  ) => (
    <label>
      {title}
      <input
        name={k}
        type="number"
        min={signed ? undefined : 0}
        step=".01"
        max={max}
        required={required}
        value={e[k] ?? ''}
        onChange={(ev) => change({ [k]: ev.target.value || undefined })}
      />
    </label>
  )
  const fixed = e.fixed !== undefined
  const loan = e.principal !== undefined
  return (
    <div className="labFields">
      <label className="wide">
        {e.kind === 'job'
          ? 'Income source'
          : e.kind === 'rent'
            ? 'Expense category'
            : 'Event name'}
        <input
          required
          maxLength={80}
          name="eventName"
          value={e.name}
          onChange={(ev) => change({ name: ev.target.value })}
        />
      </label>
      <label>
        Start date
        <input
          name="start"
          required
          type="date"
          min={today}
          value={e.start}
          onChange={(ev) => change({ start: ev.target.value })}
        />
      </label>
      <label>
        {e.kind === 'emi' ? 'Payments left' : 'Duration (months)'}
        <input
          type="number"
          name="duration"
          required
          disabled={e.months === null}
          min="1"
          max="120"
          value={e.months || ''}
          onChange={(ev) => change({ months: Number(ev.target.value) })}
        />
      </label>
      {['salary', 'rent', 'custom'].includes(e.kind) && (
        <label className="tick wide">
          <input
            type="checkbox"
            checked={e.months === null}
            onChange={(ev) => change({ months: ev.target.checked ? null : 1 })}
          />
          Ongoing change
        </label>
      )}
      {e.kind === 'job' && (
        <>
          {number('percent', 'Income lost (%)', true, false, 100)}
          {number('source', 'Source income (₹)')}
          {number('severance', 'Severance (₹)')}
          {number('replacement', 'Replacement / mo')}
          {number('resumed', 'Income on return')}
          <small>
            Blank source uses total income. Blank return restores the previous
            total.
          </small>
        </>
      )}
      {e.kind === 'rent' && number('current', 'Current monthly cost', true)}
      {(e.kind === 'rent' || e.kind === 'salary') && (
        <>
          <label>
            Change by
            <select
              value={fixed ? 'fixed' : 'percent'}
              onChange={(ev) =>
                change(
                  ev.target.value === 'fixed'
                    ? { fixed: '', percent: undefined }
                    : { fixed: undefined, percent: '' },
                )
              }
            >
              <option value="percent">Percentage</option>
              <option value="fixed">Fixed INR</option>
            </select>
          </label>
          {fixed ? (
            <label>
              Monthly amount
              <input
                required
                type="number"
                min=".01"
                step=".01"
                value={e.fixed ?? ''}
                onChange={(ev) => change({ fixed: ev.target.value })}
              />
            </label>
          ) : (
            number('percent', 'Percentage (%)', true, false, 100)
          )}
        </>
      )}
      {['medical', 'family', 'custom'].includes(e.kind) && (
        <>
          {number('once', 'Immediate cost (₹)')}
          {number(
            'recurring',
            e.kind === 'custom' ? 'Living cost change ±' : 'Monthly cost (₹)',
            false,
            e.kind === 'custom',
          )}
        </>
      )}
      {e.kind === 'medical' && (
        <>
          {number('refund', 'Insurance payout')}
          <label>
            Payment date
            <input
              type="date"
              min={e.start}
              value={e.received ?? ''}
              onChange={(ev) =>
                change({ received: ev.target.value || undefined })
              }
            />
          </label>
        </>
      )}
      {e.kind === 'emi' && (
        <>
          <label className="wide">
            New debt only
            <select
              value={loan ? 'rate' : 'fixed'}
              onChange={(ev) =>
                change(
                  ev.target.value === 'rate'
                    ? { principal: '', debt: undefined }
                    : { principal: undefined, rate: undefined },
                )
              }
            >
              <option value="fixed">Known monthly payment</option>
              <option value="rate">Calculate reducing-balance EMI</option>
            </select>
          </label>
          {loan ? (
            <>
              <label>
                Principal (₹)
                <input
                  type="number"
                  step=".01"
                  min=".01"
                  required
                  value={e.principal ?? ''}
                  onChange={(ev) => change({ principal: ev.target.value })}
                />
              </label>
              {number('rate', 'Annual rate (%)', true, false, 1000)}
            </>
          ) : (
            number('debt', 'Added EMI (₹)', true)
          )}
          <small>
            Exclude existing loans. No borrowing proceeds are added.
          </small>
        </>
      )}
      {e.kind === 'custom' && (
        <>
          {number('income', 'Monthly income ±', false, true)}
          {number('debt', 'Monthly debt ±', false, true)}
          <small className="wide">
            Use negative amounts for reductions. Tracked payments remain due.
          </small>
        </>
      )}
    </div>
  )
}
export function Editor({
  p,
  d,
  update,
}: {
  p: Scenario
  d: Data
  update: (x: Partial<Scenario>) => void
}) {
  const a = p.adjustment
  const adjust = (x: Partial<typeof a>) =>
    update({ adjustment: { ...a, ...x } })
  function list(variant: boolean) {
    const items = variant ? p.alternative! : p.events
    const set = (next: Shock[]) =>
      update(
        variant ? { alternative: next } : { events: next, alternative: null },
      )
    return items.map((e, i) => (
      <section key={i} className="eventBlock">
        <div className="spread">
          <h3>
            {i + 1} · {templates[e.kind]}
          </h3>
          {!variant && items.length > 1 && (
            <button
              type="button"
              onClick={() => set(items.filter((_, j) => j !== i))}
            >
              Remove event
            </button>
          )}
        </div>
        <EventFields
          e={e}
          today={d.today}
          change={(x) =>
            set(items.map((old, j) => (j === i ? { ...old, ...x } : old)))
          }
        />
      </section>
    ))
  }
  return (
    <>
      <div className="labFields">
        <label>
          Scenario name
          <input
            name="scenario"
            required
            maxLength={80}
            value={p.name}
            onChange={(ev) => update({ name: ev.target.value })}
          />
        </label>
        <label>
          Outlook (months)
          <input
            list="outlooks"
            name="horizon"
            required
            type="number"
            min={1}
            max={120}
            value={p.horizon || ''}
            onChange={(ev) => update({ horizon: Number(ev.target.value) })}
          />
          <datalist id="outlooks">
            {[3, 6, 12, 24, 36].map((v) => (
              <option key={v} value={v} />
            ))}
          </datalist>
        </label>
      </div>
      <div>
        <h2>Choose a disruption</h2>
        <div className="templates">
          {(Object.keys(templates) as Kind[]).map((k) => {
            const Icon = icons[k]
            return (
              <button
                type="button"
                key={k}
                aria-pressed={p.events[0].kind === k}
                onClick={() =>
                  update({
                    events: [shock(k, d.today), ...p.events.slice(1)],
                    alternative: null,
                  })
                }
              >
                <Icon size={18} />
                {templates[k]}
              </button>
            )
          })}
        </div>
        <small>
          Choose the first event above. Add another below to combine shocks.
          Amounts are in INR.
        </small>
      </div>
      {list(false)}
      <label className="addShock">
        <span>
          <Plus size={16} />
          Combine events
        </span>
        <select
          aria-label="Add event"
          disabled={p.events.length >= 12}
          value=""
          onChange={(ev) =>
            update({
              events: [...p.events, shock(ev.target.value as Kind, d.today)],
              alternative: null,
            })
          }
        >
          <option value="">Add a disruption…</option>
          {Object.entries(templates).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </select>
      </label>
      <details>
        <summary>Financial assumptions</summary>
        <p>
          Clear an estimate to use its source. Enter zero only when confirmed.
          Reserve money is part of liquid savings.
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
                onChange={(ev) =>
                  update({
                    overrides: { ...p.overrides, [k]: ev.target.value || null },
                  })
                }
              />
              <small>
                {p.overrides[k] != null ? 'Your estimate' : d.sources[k]}
              </small>
            </label>
          ))}
          <label>
            Designated reserve
            <input
              name="designated"
              type="number"
              step=".01"
              min="0"
              placeholder={d.designated}
              value={p.designated ?? ''}
              onChange={(ev) => update({ designated: ev.target.value || null })}
            />
            <small>
              {p.designated != null ? 'Your estimate' : 'Current plan'}
            </small>
          </label>
          <label>
            Liquidity warning at
            <input
              type="number"
              min="0"
              step=".01"
              required
              value={p.buffer}
              onChange={(ev) => update({ buffer: ev.target.value })}
            />
          </label>
        </div>
      </details>
      <details className="mitigate">
        <summary>Try adjustments</summary>
        <p>
          Apply from the first disruption until events end, or set a duration.
          Compare the effect after running.
        </p>
        <div className="spread labActions">
          {[0, 25, 50, 100].map((n) => (
            <button
              type="button"
              key={n}
              aria-pressed={Number(a.cut) === n}
              onClick={() => adjust({ cut: String(n) })}
            >
              {n}%
            </button>
          ))}
        </div>
        <div className="labFields">
          {(
            [
              ['cut', 'Optional spend cut (%)'],
              ['saving', 'Monthly living cost cut'],
              ['freelance', 'Freelance / month'],
              ['bonus', 'Extra one-off payout'],
            ] as const
          ).map(([k, label]) => (
            <label key={k}>
              {label}
              <input
                type="number"
                name={k}
                min="0"
                step=".01"
                required
                max={k === 'cut' ? 100 : undefined}
                value={a[k]}
                onChange={(ev) => adjust({ [k]: ev.target.value })}
              />
            </label>
          ))}
          <label>
            Months active
            <input
              type="number"
              min="1"
              max="120"
              placeholder="Event period"
              value={a.months ?? ''}
              onChange={(ev) =>
                adjust({ months: Number(ev.target.value) || null })
              }
            />
          </label>
        </div>
        {d.goals.map((g) => (
          <div key={g.id}>
            <h3>
              {g.name} · {format(g.allocated)}
            </h3>
            {(['pause', 'release'] as const).map((k) => (
              <label className="tick" key={k}>
                <input
                  type="checkbox"
                  checked={a[k].includes(g.id)}
                  onChange={(ev) =>
                    adjust({
                      [k]: ev.target.checked
                        ? [...a[k], g.id]
                        : a[k].filter((id) => id !== g.id),
                    })
                  }
                />
                {k === 'pause'
                  ? 'Pause contributions'
                  : 'Release earmarked funds immediately'}
              </label>
            ))}
          </div>
        ))}
        <label className="tick">
          <input
            type="checkbox"
            checked={!!p.alternative}
            onChange={(ev) =>
              update({ alternative: ev.target.checked ? p.events : null })
            }
          />
          Change event terms in the adjusted plan
        </label>
        {p.alternative && (
          <>
            <small>Changing the original event list resets this copy.</small>
            {list(true)}
          </>
        )}
      </details>
    </>
  )
}
