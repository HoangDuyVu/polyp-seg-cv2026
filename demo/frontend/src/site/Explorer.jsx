import { useEffect, useState } from 'react'
import Viewer, { OverlayLegend } from '../components/Viewer.jsx'
import ViewerToolbar from '../components/ViewerToolbar.jsx'
import StageSlider from '../components/StageSlider.jsx'
import StageDiceChart from '../components/StageDiceChart.jsx'
import { STAGES, seriesColor } from '../colors.js'
import { useCases, blockOf, imageOf, caseName } from './useCases.js'

// Table I order. Polyp-PVT has no c0–c3 stages: its viewer always shows the final output (P1 + P2).
export const MODELS = [
  { id: 'pranet', name: 'PraNet', setup: 'Res2Net-50-v1b · SS-20' },
  { id: 'polyp-pvt', name: 'Polyp-PVT', setup: 'PVTv2-B2 · released MS-100 recipe', finalOnly: true },
  { id: 'pvt-pranet', name: 'PVT-PraNet', setup: 'PVTv2-B2 · linear head · MS-100' },
  { id: 'scope', name: 'SCOPE', setup: 'PVTv2-B2 · RSH · MS-100' },
]
const stageKey = (m, stage) => (m.finalOnly ? 'final' : stage)
const pct = (v) => (v == null ? '—' : (v * 100).toFixed(2))

function DiceBadge({ value, color }) {
  return (
    <span className="flex items-center gap-1.5 rounded-lg bg-black/55 px-2.5 py-1 text-[12px] font-semibold tabular-nums text-white">
      <span className="h-2 w-2 rounded-full" style={{ background: color }} />Dice {pct(value)}%
    </span>
  )
}

export default function Explorer() {
  const { cases, error } = useCases()
  const [id, setId] = useState('colondb_356')
  const [stage, setStage] = useState('c3')
  const [layers, setLayers] = useState({ pred: true, gt: true, fill: false })
  const [opacity, setOpacity] = useState(0.35)

  useEffect(() => {
    const onKey = (e) => {
      if (['INPUT', 'TEXTAREA', 'SELECT'].includes(e.target.tagName)) return
      const i = STAGES.indexOf(stage)
      if (e.key === 'ArrowLeft' && i > 0) setStage(STAGES[i - 1])
      if (e.key === 'ArrowRight' && i < STAGES.length - 1) setStage(STAGES[i + 1])
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [stage])

  if (error) return <p className="card text-[13px] text-danger">Could not load the example cases ({error.message}).</p>
  if (!cases) return <div className="skeleton h-[520px] w-full rounded-2xl" />

  const current = cases.find((c) => c.sample.id === id) || cases[0]
  const { sample, result } = current
  const series = MODELS.map((m) => (m.finalOnly
    ? { id: m.id, name: m.name, finalOnly: true, final: blockOf(result, m.id)?.stages.final?.dice ?? 0 }
    : { id: m.id, name: m.name, values: Object.fromEntries(STAGES.map((s) => [s, blockOf(result, m.id)?.stages[s]?.dice ?? 0])) }))

  return (
    <div className="space-y-4">
      <div className="-mx-1 flex gap-2 overflow-x-auto px-1 pb-2" role="listbox" aria-label="Test images">
        {cases.map(({ sample: s, result: r }) => {
          const active = s.id === current.sample.id
          return (
            <button key={s.id} type="button" role="option" aria-selected={active} onClick={() => setId(s.id)}
              className={`w-[148px] shrink-0 rounded-xl border-2 bg-card p-1.5 text-left transition-colors ${active ? 'border-primary' : 'border-transparent hover:border-line'}`}>
              <img src={s.thumb_url} alt="" className="h-[78px] w-full rounded-lg object-cover" loading="lazy" />
              <div className="mt-1.5 px-0.5 text-[12px] font-semibold text-ink">{s.dataset} #{s.id.split('_').pop()}</div>
              <div className="px-0.5 text-[11px] text-ink-mute">{s.domain === 'seen' ? 'Seen' : 'Unseen'} · {(r.gt.area_ratio * 100).toFixed(1)}% area</div>
              <div className="mt-1 grid grid-cols-2 gap-x-2 px-0.5 text-[11px] tabular-nums text-ink-soft" title="Final Dice: PraNet, Polyp-PVT / PVT-PraNet, SCOPE">
                {MODELS.map((m) => (
                  <span key={m.id} className="flex items-center gap-1">
                    <span className="h-1.5 w-1.5 shrink-0 rounded-full" style={{ background: seriesColor(m.id) }} />{pct(blockOf(r, m.id)?.stages[stageKey(m, 'c3')]?.dice)}
                  </span>
                ))}
              </div>
            </button>
          )
        })}
      </div>

      <div className="grid gap-3 md:grid-cols-2">
        {MODELS.map((m) => {
          const current = blockOf(result, m.id)?.stages[stageKey(m, stage)]
          return (
            <Viewer key={m.id} image={imageOf(sample)} stage={current} gt={result.gt} layers={layers} opacity={opacity}
              heightClass="h-[240px] sm:h-[300px]" title={m.finalOnly ? `${m.name} · final output` : `${m.name} · ${stage}`}
              badge={<DiceBadge value={current?.dice} color={seriesColor(m.id)} />} />
          )
        })}
      </div>
      <p className="text-[12px] text-ink-soft">
        <span className="font-semibold text-ink">{caseName(sample)}</span> · {sample.dataset} ({sample.domain === 'seen' ? 'seen domain' : 'unseen domain'}) ·
        polyp covers {(result.gt.area_ratio * 100).toFixed(2)}% of the image
        {!/^(seen|unseen) domain$/i.test(sample.label_en) && ` · ${sample.label_en}`}
      </p>

      <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
        <div className="card space-y-5">
          <StageSlider value={stage} onChange={setStage} />
          <ViewerToolbar layers={layers} onLayers={setLayers} opacity={opacity} onOpacity={setOpacity} hasGt />
          <OverlayLegend hasGt />
          <p className="text-[12px] leading-relaxed text-ink-mute">
            {MODELS.map((m) => `${m.name}: ${m.setup}`).join(' · ')}. Two-scale test (352/448), logits averaged, threshold at logit 0.
            The stage slider moves PraNet, PVT-PraNet and SCOPE; Polyp-PVT has no c0–c3 stages and always shows its final output.
            Precomputed with the real checkpoints; nothing runs in your browser.
          </p>
        </div>
        <StageDiceChart series={series} stage={stage} onStage={setStage} hasGt />
      </div>
    </div>
  )
}
