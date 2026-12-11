import { useState } from 'react'
import { STAGES, seriesColor } from '../colors.js'
import Tooltip, { Legend } from './Tooltip.jsx'
import { useI18n } from '../i18n.js'

const W = 600
const H = 230
const PAD = { l: 36, r: 84, t: 12, b: 30 }

/** Trục y bám theo dữ liệu của ảnh đang xem (Dice của từng ảnh chênh nhau vài điểm, trục 0–100 làm phẳng hết). */
function domainOf(series) {
  const vals = series.flatMap((s) => STAGES.map((st) => s.values[st] * 100))
  const min = Math.min(...vals)
  const max = Math.max(...vals)
  let lo = Math.max(0, Math.floor((min - 3) / 5) * 5)
  let hi = Math.min(100, Math.ceil((max + 3) / 5) * 5)
  if (hi - lo < 20) { const pad = (20 - (hi - lo)) / 2; lo = Math.max(0, lo - Math.ceil(pad / 5) * 5); hi = Math.min(100, lo + 20) }
  const step = hi - lo > 50 ? 20 : hi - lo > 25 ? 10 : 5
  lo = Math.max(0, Math.floor(lo / step) * step)
  hi = Math.min(100, Math.ceil(hi / step) * step)
  const ticks = []
  for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) ticks.push(v)
  return { lo, hi, ticks }
}

/** Dời nhãn cuối đường cho khỏi đè nhau (cách nhau ít nhất gap px). */
function spreadLabels(ys, gap = 13) {
  const order = ys.map((y, i) => [y, i]).sort((a, b) => a[0] - b[0])
  const out = [...ys]
  let prev = -Infinity
  for (const [y, i] of order) { out[i] = Math.max(y, prev + gap); prev = out[i] }
  return out
}

/**
 * Dice (%) của c0..c3 cho ảnh hiện tại. series: [{ id, name, values: {c0..c3: 0-1} }]
 * hoặc { id, name, finalOnly: true, final } cho model không có tầng (Polyp-PVT): không vẽ đường,
 * chỉ có một dòng trong bảng với Dice đầu ra cuối.
 */
export default function StageDiceChart({ series: all, stage, onStage, loading, hasGt }) {
  const { t } = useI18n()
  const series = all.filter((s) => !s.finalOnly)
  const finalOnly = all.filter((s) => s.finalOnly)
  const [hover, setHover] = useState(null)
  const plotW = W - PAD.l - PAD.r
  const plotH = H - PAD.t - PAD.b
  const x = (i) => PAD.l + (plotW * i) / (STAGES.length - 1)

  let body
  if (loading) body = <div className="skeleton h-[230px] w-full" />
  else if (!series.length) body = <Empty text={t('chart.stageEmpty')} />
  else if (!hasGt) body = <Empty text={t('chart.stageNoGt')} />
  else {
    const { lo, hi, ticks } = domainOf(series)
    const y = (v) => PAD.t + plotH * (1 - (v - lo) / (hi - lo))
    const labelY = spreadLabels(series.map((s) => y(s.values.c3 * 100) + 4))
    const tip = hover == null ? null : {
      x: (x(hover) / W) * 100, y: 45, title: t('chart.stageTip', { stage: STAGES[hover] }),
      rows: series.map((s) => ({ name: s.name, color: seriesColor(s.id), value: `${(s.values[STAGES[hover]] * 100).toFixed(2)}%` })),
    }
    body = (
      <div className="relative">
        <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label={t('chart.stageAria')}
          onMouseLeave={() => setHover(null)}>
          {ticks.map((t) => (
            <g key={t}>
              <line x1={PAD.l} x2={W - PAD.r} y1={y(t)} y2={y(t)} stroke="#E6EAF1" />
              <text x={PAD.l - 8} y={y(t) + 4} textAnchor="end" className="fill-ink-mute text-[11px] tabular-nums">{t}</text>
            </g>
          ))}
          {STAGES.map((s, i) => (
            <g key={s}>
              {s === stage && <rect x={x(i) - 18} y={PAD.t} width="36" height={plotH} rx="6" fill="#EAF0FE" />}
              <text x={x(i)} y={H - 10} textAnchor="middle"
                className={`text-[12px] ${s === stage ? 'fill-primary font-semibold' : 'fill-ink-mute'}`}>{s}</text>
            </g>
          ))}
          {hover != null && <line x1={x(hover)} x2={x(hover)} y1={PAD.t} y2={PAD.t + plotH} stroke="#98A1B2" strokeDasharray="3 3" />}
          {series.map((s, si) => {
            const pts = STAGES.map((st, i) => [x(i), y(s.values[st] * 100)])
            const color = seriesColor(s.id)
            const last = pts[pts.length - 1]
            return (
              <g key={s.id}>
                <polyline points={pts.map((p) => p.join(',')).join(' ')} fill="none" stroke={color} strokeWidth="2" strokeLinejoin="round" />
                {pts.map((p, i) => (
                  <circle key={i} cx={p[0]} cy={p[1]} r={hover === i ? 5.5 : 4} fill={color} stroke="#fff" strokeWidth="2" />
                ))}
                <text x={last[0] + 10} y={labelY[si]} className="fill-ink text-[11px] font-semibold">{s.name}</text>
              </g>
            )
          })}
          {STAGES.map((s, i) => (
            <rect key={s} x={x(i) - plotW / 6} y={PAD.t} width={plotW / 3} height={plotH + PAD.b} fill="transparent"
              className="cursor-pointer" onMouseEnter={() => setHover(i)} onClick={() => onStage(s)} />
          ))}
        </svg>
        <Tooltip tip={tip} />
      </div>
    )
  }

  return (
    <div className="card h-full">
      <div className="mb-1 flex items-center justify-between gap-3">
        <h2 className="card-title">{t('chart.stageTitle')}</h2>
        {series.length > 1 && hasGt && !loading && <Legend items={series.map((s) => ({ name: s.name, color: seriesColor(s.id) }))} />}
      </div>
      <p className="mb-3 text-[12px] text-ink-soft">{t('chart.stageDesc')}</p>
      {body}
      {all.length > 0 && hasGt && !loading && (
        <>
        <table className="mt-3 w-full text-[12px] tabular-nums">
          <thead><tr className="text-ink-mute"><th className="py-1 text-left font-semibold">{t('chart.model')}</th>{STAGES.map((s) => <th key={s} className="py-1 text-right font-semibold">{s}</th>)}<th className="py-1 text-right font-semibold">c3 − c0</th></tr></thead>
          <tbody>
            {series.map((s) => {
              const delta = (s.values.c3 - s.values.c0) * 100
              return (
                <tr key={s.id} className="border-t border-line">
                  <td className="py-1.5 font-semibold text-ink">{s.name}</td>
                  {STAGES.map((st) => <td key={st} className={`py-1.5 text-right ${st === stage ? 'font-semibold text-ink' : 'text-ink-soft'}`}>{(s.values[st] * 100).toFixed(2)}</td>)}
                  <td className="py-1.5 text-right text-ink">{delta >= 0 ? '+' : ''}{delta.toFixed(2)}</td>
                </tr>
              )
            })}
            {finalOnly.map((s) => (
              <tr key={s.id} className="border-t border-line">
                <td className="py-1.5 font-semibold text-ink">{s.name}*</td>
                {STAGES.map((st, i) => (
                  <td key={st} className="py-1.5 text-right text-ink-soft">{i === STAGES.length - 1 ? (s.final * 100).toFixed(2) : '—'}</td>
                ))}
                <td className="py-1.5 text-right text-ink-mute">—</td>
              </tr>
            ))}
          </tbody>
        </table>
        {finalOnly.length > 0 && (
          <p className="mt-2 text-[11px] text-ink-mute">* {t('chart.finalOnly', { name: finalOnly.map((s) => s.name).join(', ') })}</p>
        )}
        </>
      )}
    </div>
  )
}

function Empty({ text }) {
  return <div className="grid h-[230px] place-items-center rounded-xl bg-page/50 px-6 text-center text-[13px] text-ink-mute">{text}</div>
}
