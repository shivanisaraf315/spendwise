import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import type { User } from 'firebase/auth'
import { ArrowUp, Copy, Plus, Sparkles, Square } from 'lucide-react'
import { authenticated } from '../identity/firebase'
import { PublicError } from '../identity/model'
import { useSession } from '../identity/Session'
import { inr } from '../ledger/model'
import { Chart } from '../dashboard/Chart'
import '../dashboard/finance.css'
import './assistant.css'

type Row = { label: string; value: string | null; unit: string; detail: string }
export type Reply = {
  assumptions?: string[]
  provider?: string
  text: string
  items: Row[]
  follow: string[]
  kind: string
  source: string
  path: string
  context: string | null
  tool: string | null
}
type Turn = { message: string; answer?: Reply; error?: string }
const suggestions = [
  'How much did I spend this month?',
  'What is my available balance?',
  'Show spending by category',
  'What bills are due next month?',
  'Show my financial forecast',
  'Which transactions look unusual?',
]
const format = (r: Row) =>
  r.value === null
    ? 'Unavailable'
    : r.unit === 'INR'
      ? inr(r.value)
      : r.value + (r.unit === '%' ? '%' : r.unit === 'months' ? ' months' : '')
export function ResponseCard({ answer: a }: { answer: Reply }) {
  const [expanded, setExpanded] = useState(false)
  const [status, setStatus] = useState('')
  async function copy() {
    try {
      await navigator.clipboard.writeText(
        [
          a.kind,
          a.text,
          ...(a.assumptions ?? []),
          ...a.items.map((r) => [r.label, format(r), r.detail].join(' ')),
          a.source,
        ].join('\n'),
      )
      setStatus('Copied')
    } catch {
      setStatus('Select the text to copy')
    }
  }
  const matrix = a.tool === 'finance' || a.tool === 'purchase'
  const columns = [
    ...new Set(a.items.map((r) => r.label.split('\u00b7')[0].trim())),
  ]
  const measures = [
    ...new Set(a.items.map((r) => r.label.split('\u00b7')[1]?.trim())),
  ].filter(Boolean)
  const compact =
    a.items.length > 5 &&
    !matrix &&
    !['compare', 'repayment'].includes(a.tool ?? '')
  const visible =
    a.tool === 'stress'
      ? a.items.filter((r) =>
          [
            'Funded runway',
            'Unrestricted funds',
            'Monthly essentials',
          ].includes(r.label),
        )
      : compact
        ? a.items
            .filter((r) => r.value !== null && Number(r.value) !== 0)
            .slice(0, 3)
        : a.items
  const comparison = ['finance', 'compare', 'repayment'].includes(a.tool ?? '')
  const series = a.items.filter(
    (r) =>
      r.unit === 'INR' &&
      r.value !== null &&
      (a.tool !== 'forecast' || r.label.endsWith('Expenses')),
  )
  return (
    <article className="surface reply">
      <header className="spread">
        <strong>
          <Sparkles size={17} /> {a.kind}
        </strong>
        <button onClick={copy}>
          <Copy size={14} /> {status || 'Copy response'}
        </button>
      </header>
      <p>{a.text}</p>
      {a.provider?.startsWith('Ollama') && <small>{a.provider}</small>}
      {matrix && measures.length ? (
        <table className="methods">
          <thead>
            <tr>
              <th>Measure</th>
              {columns.map((name) => (
                <th scope="col" key={name}>
                  {name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {measures.map((label) => (
              <tr key={label}>
                <th scope="row">{label}</th>
                {columns.map((name) => {
                  const r = a.items.find(
                    (i) => i.label === name + ' \u00b7 ' + label,
                  )
                  return <td key={name}>{r && format(r)}</td>
                })}
              </tr>
            ))}
          </tbody>
        </table>
      ) : comparison && a.items.length > 0 ? (
        <table>
          <thead>
            <tr>
              <th>Measure</th>
              <th>Result</th>
            </tr>
          </thead>
          <tbody>
            {a.items.map((r, i) => (
              <tr key={i}>
                <th scope="row">{r.label}</th>
                <td>
                  {format(r)}
                  <small>{r.detail}</small>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <div className="figures">
          {visible.map((r, i) => (
            <div key={i}>
              {r.label}
              <strong>{format(r)}</strong>
              <small>{r.detail}</small>
              {r.unit === '%' &&
                r.value !== null &&
                Number(r.value) >= 0 &&
                Number(r.value) <= 100 && (
                  <progress aria-label={r.label} max="100" value={r.value} />
                )}
            </div>
          ))}
        </div>
      )}
      {series.length >= 2 &&
        (a.tool !== 'category' ||
          (a.source === 'Category spending' && a.kind === 'Calculated')) &&
        [
          'forecast',
          'income_forecast',
          'savings_forecast',
          'category',
        ].includes(a.tool ?? '') && (
          <details onToggle={(e) => setExpanded(e.currentTarget.open)}>
            <summary>Explore chart</summary>
            {expanded && (
              <Chart
                simulation
                type="bar"
                forecastAxis="Measure"
                title={a.tool === 'forecast' ? 'Forecast expenses' : a.source}
                labels={series.map((r) => r.label)}
                lines={[
                  {
                    name: 'Amount',
                    values: series.map((r) => r.value),
                    links: [],
                  },
                ]}
              />
            )}
          </details>
        )}
      {(a.assumptions?.length ||
        compact ||
        (matrix && a.items.some((r) => r.detail))) && (
        <details>
          <summary>Calculations and assumptions</summary>
          {a.assumptions?.map((note, i) => (
            <p key={i}>{note}</p>
          ))}
          {a.items
            .filter((r) =>
              matrix ? r.detail : !visible.includes(r) || r.detail,
            )
            .map((r, i) => (
              <p key={i}>
                <b>{r.label}</b> {(r.value !== null || !r.detail) && format(r)}{' '}
                {r.detail}
              </p>
            ))}
        </details>
      )}
      <Link className="action" to={a.path}>
        Source · {a.source} ↗
      </Link>
    </article>
  )
}

function Conversation({ user }: { user: User }) {
  const [turns, setTurns] = useState<Turn[]>([])
  const [draft, setDraft] = useState('')
  const [busy, setBusy] = useState(false)
  const pending = useRef<AbortController | null>(null)
  const context = useRef<string | null>(null)
  const input = useRef<HTMLTextAreaElement>(null)
  const feed = useRef<HTMLDivElement>(null)
  useEffect(() => () => pending.current?.abort(), [])
  useEffect(() => {
    const node = feed.current
    if (node && turns.length)
      node.scrollTop =
        node.lastElementChild instanceof HTMLElement
          ? node.lastElementChild.offsetTop
          : node.scrollHeight
  }, [turns])
  function clear() {
    pending.current?.abort()
    pending.current = null
    if (context.current)
      void authenticated(user, '/assistant/' + context.current, 'DELETE').catch(
        () => undefined,
      )
    context.current = null
    setTurns([])
    setBusy(false)
    setDraft('')
    input.current?.focus()
  }
  async function send(raw: string, retry = false) {
    const message = raw.trim()
    if (!message || pending.current) return
    const history = retry ? turns.slice(0, -1) : turns.slice(-19)
    if (
      /@|https?:\/\/|postgres(?:ql)?(?:\+psycopg)?:|\b(?:password|bearer|secret|token|api[_ -]?key)\b|(?:AIza|ghp_|eyJ)\S{15,}|\b\d{12,}\b/i.test(
        message,
      )
    ) {
      setTurns([
        ...history,
        {
          message: 'Message withheld',
          error: 'Remove identifiers, links and secrets before asking.',
        },
      ])
      setDraft('')
      return
    }
    const controller = new AbortController()
    pending.current = controller
    setBusy(true)
    setTurns([...history, { message }])
    setDraft('')
    try {
      const answer = await authenticated<Reply>(
        user,
        '/assistant',
        'POST',
        { message, context: context.current },
        controller.signal,
      )
      if (!controller.signal.aborted) {
        context.current = answer.context
        setTurns([...history, { message, answer }])
      }
    } catch (e) {
      if (!controller.signal.aborted)
        setTurns([
          ...history,
          {
            message,
            error:
              e instanceof PublicError
                ? e.message
                : 'Connection interrupted. Try again.',
          },
        ])
    } finally {
      if (pending.current === controller) {
        pending.current = null
        setBusy(false)
        input.current?.focus()
      }
    }
  }
  function stop() {
    pending.current?.abort()
    pending.current = null
    setBusy(false)
    setTurns((t) => [
      ...t.slice(0, -1),
      { ...t[t.length - 1], error: 'Stopped waiting for the response.' },
    ])
  }
  const latest = turns.at(-1)
  const options = latest?.answer?.follow.filter(
    (q) => q.toLowerCase() !== latest.message.toLowerCase(),
  )
  return (
    <section className="finance assistant">
      <header className="spread">
        <div>
          <h1>AI Assistant</h1>
          <span className="availability">● Local rules · Read only</span>
        </div>
        <button onClick={clear}>
          <Plus size={16} /> New conversation
        </button>
      </header>
      <div
        className="dialogue"
        ref={feed}
        role="log"
        aria-label="Conversation"
        tabIndex={0}
      >
        {!turns.length && (
          <div className="welcome surface">
            <Sparkles size={30} />
            <h2>What would you like to understand?</h2>
            <p>
              Explore your SpendWise records or try a scenario. Questions stay
              on your device and SpendWise server.
            </p>
            <div className="prompts">
              {suggestions.map((q) => (
                <button key={q} onClick={() => send(q)}>
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}
        {turns.map((t, i) => (
          <div key={i} className="turn">
            <p className="question">{t.message}</p>
            {t.answer ? (
              <ResponseCard answer={t.answer} />
            ) : t.error ? (
              <p role="alert">
                {t.error}{' '}
                {t.message !== 'Message withheld' && (
                  <button
                    disabled={busy}
                    onClick={() => send(t.message, i === turns.length - 1)}
                  >
                    Retry
                  </button>
                )}
              </p>
            ) : (
              <p role="status">Checking SpendWise…</p>
            )}
          </div>
        ))}
      </div>
      <form
        className="surface"
        onSubmit={(e) => {
          e.preventDefault()
          void send(draft)
        }}
      >
        <div className="follow">
          {(options ?? []).map((q) => (
            <button type="button" key={q} onClick={() => send(q)}>
              {q}
            </button>
          ))}
        </div>
        <div className="compose">
          <textarea
            ref={input}
            aria-label="Ask SpendWise"
            rows={2}
            maxLength={600}
            placeholder="Ask about your finances…"
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => {
              if (
                e.key === 'Enter' &&
                !e.shiftKey &&
                !e.nativeEvent.isComposing
              ) {
                e.preventDefault()
                void send(draft)
              }
            }}
          />
          {busy ? (
            <button key="stop" type="button" onClick={stop}>
              <Square size={16} />
              Stop
            </button>
          ) : (
            <button key="send" type="submit" disabled={!draft.trim()}>
              <ArrowUp size={16} />
              Send
            </button>
          )}
        </div>
        <footer className="spread">
          <small>
            Shift + Enter for a new line · Avoid personal details and secrets.
          </small>
          <button type="button" onClick={clear}>
            Clear conversation
          </button>
        </footer>
      </form>
    </section>
  )
}
export default function Assistant() {
  const { user } = useSession()
  return user ? <Conversation key={user.uid} user={user} /> : null
}
