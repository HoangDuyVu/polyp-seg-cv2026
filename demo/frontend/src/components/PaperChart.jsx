import { useState } from 'react'
import { seriesColor } from '../colors.js'
import { DATASETS, PAPER_ROWS } from '../data/paperTable1.js'
import Tooltip, { Legend } from './Tooltip.jsx'
import { useI18n } from '../i18n.js'

const GROUPS = [...DATASETS.map((d) => ({ name: d.name, domain: d.domain })), { name: 'Mean', domain: null, mean: true }]
// Mọi giá trị Bảng I đều trên 60, nên trục bắt đầu từ 50 để thấy rõ chênh lệch (có ghi chú trên biểu đồ).
const LO = 50
const TICKS = [50, 60, 70, 80, 90, 100]

/** Cột nhóm Dice (%) theo tập test. rows: tập con của PAPER_ROWS (giữ thứ tự gốc). */
export default function PaperChart({ rows = PAPER_ROWS, height = 280, width = 720 }) {
  const { t } = useI18n()
  const [hover, setHover] = useState(null)
  const W = width
  const H = height
  const PAD = { l: 36, r: 8, t: 14, b: 44 }
  const plotW = W - PAD.l - PAD.r
  const plotH = H - PAD.t - PAD.b
  const groupW = plotW / GROUPS.length
  const inner = groupW * 0.78
  const gap = 2
  const barW = (inner - gap * (rows.length - 1)) / rows.length
  const y = (v) => PAD.t + plotH * (1 - (Math.max(v, LO) - LO) / (100 - LO))
  const valueOf = (row, g) => (g < DATASETS.length ? row.dice[g] : row.mean)

  const tip = hover == null ? null : {
    x: ((PAD.l + groupW * (hover + 0.5)) / W) * 100, y: 40,
    title: (GROUPS[hover].mean ? t('chart.mean') : GROUPS[hover].name) + (GROUPS[hover].domain ? ` · ${GROUPS[hover].domain}` : ''),
    rows: rows.map((r) => ({ name: r.model, color: seriesColor(r.id), value: valueOf(r, hover).toFixed(2) })),
  }

  return (
    <div>
      <div className="mb-3 flex flex-wrap items-center justify-between gap-x-4 gap-y-1">
        <Legend items={rows.map((r) => ({ name: r.model, color: seriesColor(r.id), bold: r.ours }))} />
        <span className="text-[11px] text-ink-mute">{t('chart.axisFrom', { v: LO })}</span>
      </div>
      <div className="relative">
        <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label={t('chart.paperAria')}
          onMouseLeave={() => setHover(null)}>
          {TICKS.map((t) => (
            <g key={t}>
              <line x1={PAD.l} x2={W - PAD.r} y1={y(t)} y2={y(t)} stroke={t === LO ? '#C9D0DB' : '#E6EAF1'} />
              <text x={PAD.l - 8} y={y(t) + 4} textAnchor="end" className="fill-ink-mute text-[11px] tabular-nums">{t}</text>
            </g>
          ))}
          {GROUPS.map((g, gi) => {
            const gx = PAD.l + groupW * gi
            const x0 = gx + (groupW - inner) / 2
            return (
              <g key={g.name}>
                {hover === gi && <rect x={gx + 2} y={PAD.t} width={groupW - 4} height={plotH} rx="8" fill="#F3F5F9" />}
                {gi === DATASETS.length && <line x1={gx} x2={gx} y1={PAD.t} y2={PAD.t + plotH} stroke="#E6EAF1" strokeDasharray="4 4" />}
                {rows.map((r, ri) => {
                  const v = valueOf(r, gi)
                  const bx = x0 + ri * (barW + gap)
                  const top = y(v)
                  const h = PAD.t + plotH - top
                  const rad = Math.min(4, barW / 2)
                  // Cột bo 4 px ở đầu, đáy phẳng trên đường 0.
                  const d = `M${bx},${top + h}V${top + rad}Q${bx},${top} ${bx + rad},${top}H${bx + barW - rad}Q${bx + barW},${top} ${bx + barW},${top + rad}V${top + h}Z`
                  return <path key={r.id} d={d} fill={seriesColor(r.id)} />
                })}
                <text x={gx + groupW / 2} y={H - 24} textAnchor="middle" className={`text-[12px] ${gi === DATASETS.length ? 'fill-ink font-semibold' : 'fill-ink-soft'}`}>{g.mean ? t('chart.mean') : g.name}</text>
                {g.domain && <text x={gx + groupW / 2} y={H - 9} textAnchor="middle" className="fill-ink-mute text-[10px] uppercase tracking-wider">{g.domain}</text>}
                <rect x={gx} y={PAD.t} width={groupW} height={plotH + PAD.b} fill="transparent" onMouseEnter={() => setHover(gi)} />
              </g>
            )
          })}
        </svg>
        <Tooltip tip={tip} />
      </div>
    </div>
  )
}

export function PaperTable({ rows = PAPER_ROWS }) {
  const { t } = useI18n()
  const best = GROUPS.map((_, gi) => Math.max(...rows.map((r) => (gi < DATASETS.length ? r.dice[gi] : r.mean))))
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[560px] text-[13px] tabular-nums">
        <thead>
          <tr className="text-ink-mute">
            <th className="py-2 text-left font-semibold">{t('chart.model')}</th>
            {GROUPS.map((g) => (
              <th key={g.name} className="py-2 text-right font-semibold">
                {g.mean ? t('chart.mean') : g.name}{g.domain && <div className="text-[10px] font-semibold uppercase tracking-wider">{g.domain}</div>}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id} className={`border-t border-line ${r.ours ? 'bg-primary-soft/60' : ''}`}>
              <td className="py-2 pl-2 font-semibold text-ink">
                <span className="mr-2 inline-block h-2.5 w-2.5 rounded-[3px] align-middle" style={{ background: seriesColor(r.id) }} />{r.model}
              </td>
              {GROUPS.map((g, gi) => {
                const v = gi < DATASETS.length ? r.dice[gi] : r.mean
                return <td key={g.name} className={`py-2 pr-1 text-right ${v === best[gi] ? 'font-bold text-ink' : 'text-ink-soft'}`}>{v.toFixed(2)}</td>
              })}
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-2 text-[12px] text-ink-mute">{t('chart.bestNote')}</p>
    </div>
  )
}
