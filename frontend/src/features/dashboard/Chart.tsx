import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router'
import type { Data, PlotMouseEvent } from 'plotly.js'
import plotUrl from 'plotly.js-basic-dist-min/plotly-basic.min.js?url'
import { useSession } from '../identity/Session'
import { format } from './model'

type PlotLibrary = typeof import('plotly.js')
let library: Promise<PlotLibrary> | undefined
function loadPlotly() {
  if (!library) {
    library = new Promise<PlotLibrary>((resolve, reject) => {
      const script = document.createElement('script')
      script.src = plotUrl
      script.onload = () =>
        resolve((window as Window & { Plotly: PlotLibrary }).Plotly)
      script.onerror = () => {
        library = undefined
        reject(new Error('Plotly could not load'))
      }
      document.head.append(script)
    })
  }
  return library
}

export type Line = { name: string; values: (string | null)[]; links: string[] }
type ChartProps = {
  title: string
  labels: string[]
  lines: Line[]
  type: 'bar' | 'scatter' | 'pie'
  timeline?: { dates: string[]; events: string[][] }
  forecastAxis?: string
  simulation?: boolean
  center?: string
  total?: string | null
  rate?: boolean
}
const clean = (text: string) =>
  text.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')

const palette = (dark: boolean) => [
  dark ? '#a3e66d' : '#167256',
  dark ? '#ff918c' : '#be4146',
  '#5889bd',
  '#a575bc',
  '#3d9c94',
  '#da6f77',
  '#ab9b50',
]

export function Chart({
  title,
  labels,
  lines,
  type,
  rate,
  total,
  center,
  simulation,
  forecastAxis,
  timeline,
}: ChartProps) {
  const { dark } = useSession()
  const navigate = useNavigate()
  const ref = useRef<HTMLDivElement>(null)
  const [error, setError] = useState(false)
  const empty =
    !labels.length || !lines.some((line) => line.values.some((v) => v != null))
  const single =
    !forecastAxis && !timeline &&
    type === 'scatter' &&
    labels.filter((_, i) => lines.some((l) => l.values[i] != null)).length === 1
  useEffect(() => {
    const el = ref.current
    if (!el || empty || single) return
    let closed = false
    let dispose = () => {}
    const pie = type === 'pie'
    const colors = palette(dark)
    const ink = dark ? '#ddede6' : '#23493d'
    async function draw(node: HTMLDivElement) {
      const plot = await loadPlotly()
      if (closed) return
      const traces: Data[] = lines.map((line, index) => {
        const numeric = line.values.map((v) => (v == null ? null : Number(v)))
        const text = line.values.map(
          (v, i) =>
            clean(labels[i]) +
            '<br>' +
            clean(line.name) +
            ' · ' +
            format(v, rate) +
            (timeline?.events[i]?.length
              ? '<br>' + clean(timeline.events[i].join(' · '))
              : ''),
        )
        if (pie)
          return {
            type: 'pie',
            labels: labels.map(clean),
            values: numeric.map((v) => v ?? 0),
            sort: false,
            hole: 0.75,

            marker: { colors },
            textinfo: 'none',
            hovertext: text,
            hovertemplate: '%{hovertext}<extra></extra>',
          }
        return {
          type,
          name: clean(line.name),
          x: timeline?.dates ?? labels,
          y: numeric,
          mode: 'lines+markers',
          connectgaps: false,
          marker: {
            color: timeline
              ? colors[index]
              : forecastAxis ? colors[index % colors.length] : simulation
                ? numeric.map((v) => colors[v != null && v < 0 ? 1 : 0])
                : line.name === 'Net expenses'
                  ? colors[1]
                  : colors[index % colors.length],
            size: timeline
              ? timeline.events.map((events) => (events.length ? 11 : 5))
              : 7,
            symbol: timeline
              ? timeline.events.map((events) =>
                  events.length ? 'diamond' : 'circle',
                )
              : 'circle',
          },
          line: { width: 2.5, ...(timeline || forecastAxis ? { color: colors[index % colors.length] } : {}) },
          hovertext: text,
          hovertemplate: '%{hovertext}<extra></extra>',
        }
      })
      const values = lines.flatMap((l) => l.values.map(Number))
      const min = Math.min(0, ...values),
        max = Math.max(0, ...values)
      const target = (max - min || 1) / 4
      const power = 10 ** Math.floor(Math.log10(target))
      const step = Math.max(
        0.01,
        ([1, 2, 2.5, 5, 10].find((n) => n * power >= target) ?? 10) * power,
      )
      const ticks = Array.from(
        { length: Math.ceil(max / step) - Math.floor(min / step) + 1 },
        (_, i) => Number(((i + Math.floor(min / step)) * step).toFixed(2)),
      )
      const chart = await plot.newPlot(
        node,
        traces,
        {
          autosize: true,
          height: 235,
          margin: pie
            ? { t: 6, l: 4, b: 8, r: 4 }
            : { l: 50, r: 16, t: 35, b: 48 },
          paper_bgcolor: 'transparent',
          plot_bgcolor: 'transparent',
          font: { family: 'Inter Variable, sans-serif', color: ink, size: 11 },
          showlegend: !pie && lines.length > 1,
          legend: {
            orientation: pie ? 'v' : 'h',
            x: pie ? 0.56 : 0,
            y: pie ? 0.5 : 1.16,
            font: { size: 11 },
            itemclick: false,
            itemdoubleclick: false,
          },
          xaxis: {
            type: timeline ? 'date' : 'category',
            tickformat: timeline ? '%d/%m/%y' : undefined,
            automargin: true,
            showgrid: false,
            nticks: 6,
          },
          yaxis: {
            automargin: true,
            tickmode: 'array',
            tickvals: ticks,
            ticktext: ticks.map((n) =>
              rate ? n + '%' : '₹' + n.toLocaleString('en-IN'),
            ),
            range: [ticks[0], ticks.at(-1) || (min < 0 ? 0 : step)],
            gridcolor: dark ? '#33453b' : '#e5ebe8',
            zerolinecolor: '#81968b',
          },
          hoverlabel: {
            bgcolor: dark ? '#20372c' : '#ffffff',
            font: { color: ink },
          },
        },
        {
          displayModeBar: false,
          responsive: true,
          scrollZoom: false,
          displaylogo: false,
        },
      )
      if (closed) {
        plot.purge(node)
        return
      }
      chart.on('plotly_click', (event: PlotMouseEvent) => {
        const point = event.points[0]
        const url = lines[point.curveNumber]?.links[point.pointNumber]
        if (url) navigate(url)
      })
      const observer = new ResizeObserver(() => {
        if (node.clientWidth) void plot.Plots.resize(node)
      })
      observer.observe(node)
      dispose = () => {
        observer.disconnect()
        plot.purge(node)
      }
    }
    draw(el)
      .then(() => {
        if (!closed) setError(false)
      })
      .catch(() => {
        if (!closed) setError(true)
      })
    return () => {
      closed = true
      dispose()
    }
  }, [
    dark,
    single,
    empty,
    labels,
    lines,
    navigate,
    rate,
    type,
    simulation,
    forecastAxis,
    timeline,
  ])
  return (
    <section className="surface chart">
      <h2>{title}</h2>
      {empty ? (
        <p className="muted py-7">
          No data for this chart in the selected period.
        </p>
      ) : (
        <>
          {error && (
            <p role="alert">Chart unavailable. Use the data table below.</p>
          )}
          {single ? (
            <div className="callout">
              One month with data. More history is needed for a trend.
              {lines.map((l) => {
                const i = l.values.findIndex((v) => v != null)
                return (
                  i >= 0 && (
                    <Link className="item" key={l.name} to={l.links[i]}>
                      {labels[i]} · {l.name}
                      <b>{format(l.values[i], rate)}</b>
                    </Link>
                  )
                )
              })}
            </div>
          ) : (
            <div className={type === 'pie' ? 'pieLayout' : undefined}>
              <div className="plotArea">
                <div
                  ref={ref}
                  role="img"
                  aria-label={
                    title +
                    (simulation
                      ? '. Estimated values follow.'
                      : '. Exact figures and transaction links follow.')
                  }
                />
                {type === 'pie' && !error && (
                  <div className="donut">
                    <small>{center ?? 'Net spend'}</small>
                    <b
                      style={{
                        fontSize:
                          'min(14px,' + 95 / format(total).length + 'cqw)',
                      }}
                    >
                      {format(total)}
                    </b>
                  </div>
                )}
              </div>
              {type === 'pie' && (
                <div className="pieLegend">
                  {labels.map((label, i) =>
                    simulation ? (
                      <span key={i} className="flex items-center gap-2 py-1">
                        <i
                          style={{
                            background: palette(dark)[i % palette(dark).length],
                          }}
                        />
                        {label}
                      </span>
                    ) : (
                      <Link
                        key={i}
                        to={lines[0].links[i]}
                        title={format(lines[0].values[i])}
                      >
                        <i
                          style={{
                            background: palette(dark)[i % palette(dark).length],
                          }}
                        />
                        {label}
                      </Link>
                    ),
                  )}
                </div>
              )}
            </div>
          )}
          <details>
            <summary>
              {simulation
                ? forecastAxis ? 'View data table' : 'View projected figures'
                : center
                  ? 'View breakdown'
                  : 'View data and transactions'}
            </summary>
            <div className="overflow-auto max-h-64">
              <table>
                <thead>
                  <tr>
                    <th>
                      {timeline
                        ? 'Period ending'
                        : simulation
                          ? forecastAxis ?? 'Scenario'
                          : type === 'pie'
                            ? 'Category'
                            : 'Month'}
                    </th>
                    {lines.map((l, i) => (
                      <th key={i}>{l.name}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {labels.map((label, i) => (
                    <tr key={i}>
                      <th>{label}</th>
                      {lines.map((l, j) => (
                        <td key={j}>
                          {simulation ? (
                            format(l.values[i], rate)
                          ) : (
                            <Link className="action" to={l.links[i]}>
                              {format(l.values[i], rate)}
                            </Link>
                          )}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
        </>
      )}
    </section>
  )
}
