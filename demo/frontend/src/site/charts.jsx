import { useState } from 'react'
import Tooltip from '../components/Tooltip.jsx'

/**
 * Row-per-item dot chart on one shared horizontal axis (HTML, so it stays readable on phones).
 * rows: [{ key, label, sub, chip, right, rightSub, from, link, points: [{ name, value, color, hollow }] }]
 *       or { key, group } for a group heading.
 * from: earlier value; draws a thin connector from it to the first point (a step on a path).
 * link: draws a connector between the first two points (before/after on the same row).
 */
export function RowDots({ rows, domain, ticks, aria, legend, fmt = (v) => v.toFixed(2) }) {
  const [lo, hi] = domain
  const pos = (v) => ((v - lo) / (hi - lo)) * 100
  const [hover, setHover] = useState(null)
  const cols = 'grid grid-cols-[minmax(0,1fr)_64px] items-center gap-x-3 sm:grid-cols-[minmax(0,30%)_minmax(0,1fr)_84px]'
  return (
    <figure role="group" aria-label={aria}>
      {legend && <div className="mb-3">{legend}</div>}
      <div>
        {rows.map((r) => (r.group ? (
          <div key={r.key} className="label pb-1 pt-4 first:pt-0">{r.group}</div>
        ) : (
          <div key={r.key} className={`${cols} rounded-lg py-1.5 ${hover === r.key ? 'bg-page/60' : ''}`}
            onMouseEnter={() => setHover(r.key)} onMouseLeave={() => setHover(null)}>
            <div className="col-span-2 min-w-0 pl-1 sm:col-span-1">
              <div className="flex items-center gap-1.5 text-[13px] font-semibold leading-tight text-ink">
                {r.chip && <span className="rounded bg-[#E6EAF2] px-1.5 text-[11px] font-bold text-ink">{r.chip}</span>}
                <span className="truncate">{r.label}</span>
              </div>
              {(r.subLead || r.sub) && (
                <div className="mt-0.5 text-[11.5px] leading-snug text-ink-soft">
                  {r.subLead && <span className="font-semibold text-ink">{r.subLead}</span>}
                  {r.subLead && r.sub && ' · '}{r.sub}
                </div>
              )}
            </div>
            <div className="relative h-8 sm:h-9">
              {ticks.map((t) => <div key={t} className="absolute inset-y-0 w-px bg-line" style={{ left: `${pos(t)}%` }} />)}
              {r.from != null && <Connector a={pos(r.from)} b={pos(r.points[0].value)} dashed />}
              {r.link && r.points.length > 1 && <Connector a={pos(r.points[0].value)} b={pos(r.points[1].value)} />}
              {r.points.map((p) => (
                <span key={p.name} title={`${p.name}: ${fmt(p.value)}`}
                  className="absolute top-1/2 h-3.5 w-3.5 -translate-x-1/2 -translate-y-1/2 rounded-full ring-2 ring-white"
                  style={{ left: `${pos(p.value)}%`, background: p.hollow ? '#fff' : p.color, boxShadow: p.hollow ? `inset 0 0 0 2px ${p.color}` : undefined }} />
              ))}
              {hover === r.key && (
                <Tooltip tip={{
                  x: Math.max(...r.points.map((p) => pos(p.value))), y: 50, title: r.label,
                  rows: r.points.map((p) => ({ name: p.name, color: p.color, value: fmt(p.value) })),
                }} />
              )}
            </div>
            <div className="text-right tabular-nums">
              <div className="text-[14px] font-bold text-ink">{r.right}</div>
              {r.rightSub && (isDelta(r.rightSub)
                ? <span className="mt-0.5 inline-block rounded-md bg-[#E6EAF2] px-1.5 py-px text-[12px] font-semibold text-ink">{r.rightSub}</span>
                : <div className="text-[11px] text-ink-soft">{r.rightSub}</div>)}
            </div>
          </div>
        )))}
        <div className={cols}>
          <div className="hidden sm:block" />
          <div className="relative h-5">
            {ticks.map((t) => (
              <span key={t} className="absolute top-1 -translate-x-1/2 text-[12px] tabular-nums text-ink-soft" style={{ left: `${pos(t)}%` }}>{t}</span>
            ))}
          </div>
          <div />
        </div>
      </div>
      {lo > 0 && (
        <figcaption className="mt-1 text-[11px] text-ink-mute">
          Mean Dice (%). The axis starts at {lo}, not 0, so that differences under one point stay visible.
        </figcaption>
      )}
    </figure>
  )
}

const isDelta = (s) => typeof s === 'string' && /^[+−-]\d/.test(s)

/** a → b in % of the track. Dashed = a step from the previous row, with an arrowhead pointing at the new value. */
function Connector({ a, b, dashed }) {
  const left = Math.min(a, b)
  const width = Math.abs(b - a)
  const right = b >= a
  return (
    <>
      <div className="absolute top-1/2 -translate-y-1/2" style={{ left: `${left}%`, width: `${width}%` }}>
        <div className={`border-t-2 ${dashed ? 'border-dashed border-[#8C95A8]' : 'border-[#C9D0DB]'}`} />
      </div>
      {dashed && width > 1.5 && (
        <svg width="7" height="8" viewBox="0 0 7 8" className="absolute top-1/2 -translate-y-1/2"
          style={{ left: right ? `calc(${b}% - 15px)` : `calc(${b}% + 8px)` }} aria-hidden="true">
          <path d={right ? 'M0 0L7 4L0 8Z' : 'M7 0L0 4L7 8Z'} fill="#8C95A8" />
        </svg>
      )}
    </>
  )
}

/** Legend entry for a marker shape (filled or hollow dot). */
export function MarkerKey({ items }) {
  return (
    <div className="flex flex-wrap gap-x-5 gap-y-1 text-[12px] text-ink-soft">
      {items.map((item) => (
        <span key={item.name} className="flex items-center gap-1.5">
          <span className="h-3 w-3 rounded-full"
            style={{ background: item.hollow ? '#fff' : item.color, boxShadow: item.hollow ? `inset 0 0 0 2px ${item.color}` : undefined }} />
          {item.name}
        </span>
      ))}
    </div>
  )
}

export const signed = (v, digits = 2) => `${v >= 0 ? '+' : '−'}${Math.abs(v).toFixed(digits)}`
