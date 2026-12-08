import { useState } from 'react'
import { STAGES, seriesColor } from '../colors.js'
import Tooltip, { Legend } from './Tooltip.jsx'
import { useI18n } from '../i18n.js'

const W = 600
const H = 230
const PAD = { l: 36, r: 64, t: 12, b: 30 }
const TICKS = [0, 25, 50, 75, 100]

/** Dice (%) của c0..c3 cho ảnh hiện tại. series: [{ id, name, values: {c0..c3: 0-1} }]. */
export default function StageDiceChart({ series, stage, onStage, loading, hasGt }) {
  const { t } = useI18n()
  const [hover, setHover] = useState(null)
  const plotW = W - PAD.l - PAD.r
  const plotH = H - PAD.t - PAD.b
  const x = (i) => PAD.l + (plotW * i) / (STAGES.length - 1)
  const y = (v) => PAD.t + plotH * (1 - v / 100)

  let body
  if (loading) body = <div className="skeleton h-[230px] w-full" />
  else if (!series.length) body = <Empty text={t('chart.stageEmpty')} />
  else if (!hasGt) body = <Empty text={t('chart.stageNoGt')} />
  else {
    const tip = hover == null ? null : {
      x: (x(hover) / W) * 100, y: 45, title: t('chart.stageTip', { stage: STAGES[hover] }),
      rows: series.map((s) => ({ name: s.name, color: seriesColor(s.id), value: `${(s.values[STAGES[hover]] * 100).toFixed(2)}%` })),
    }
    body = (
      <div className="relative">
        <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label={t('chart.stageAria')}
          onMouseLeave={() => setHover(null)}>
          {TICKS.map((t) => (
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
          {series.map((s) => {
            const pts = STAGES.map((st, i) => [x(i), y(s.values[st] * 100)])
            const color = seriesColor(s.id)
            const last = pts[pts.length - 1]
            return (
              <g key={s.id}>
                <polyline points={pts.map((p) => p.join(',')).join(' ')} fill="none" stroke={color} strokeWidth="2" strokeLinejoin="round" />
                {pts.map((p, i) => (
                  <circle key={i} cx={p[0]} cy={p[1]} r={hover === i ? 5.5 : 4} fill={color} stroke="#fff" strokeWidth="2" />
                ))}
                <text x={last[0] + 10} y={last[1] + 4} className="fill-ink text-[11px] font-semibold">{s.name}</text>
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
      {series.length > 0 && hasGt && !loading && (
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
          </tbody>
        </table>
      )}
    </div>
  )
}

function Empty({ text }) {
  return <div className="grid h-[230px] place-items-center rounded-xl bg-page/50 px-6 text-center text-[13px] text-ink-mute">{text}</div>
}
