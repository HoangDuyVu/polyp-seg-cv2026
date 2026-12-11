import { useState } from 'react'
import StatTile from '../components/StatTile.jsx'
import Viewer, { OverlayLegend } from '../components/Viewer.jsx'
import ViewerToolbar from '../components/ViewerToolbar.jsx'
import StageSlider from '../components/StageSlider.jsx'
import SamplePicker from '../components/SamplePicker.jsx'
import StageDiceChart from '../components/StageDiceChart.jsx'
import { seriesColor } from '../colors.js'
import { datasetTile, fmtPct, resultOf, stageOf, stageSeries, viewCaption } from './common.js'
import { useI18n } from '../i18n.js'
import Rich from '../components/Rich.jsx'

// Phải luôn là SCOPE; trái là model chọn để so (mặc định PraNet, design.md mục 5.1).
const OURS = 'scope'

function Badge({ dice, hasGt }) {
  if (!hasGt || dice == null) return null
  return <span className="rounded-lg bg-black/55 px-2.5 py-1 text-[12px] font-semibold tabular-nums text-white">Dice {fmtPct(dice)}%</span>
}

export default function CompareScreen(props) {
  const { models, samples, view, pending, stage, setStage, layers, setLayers, opacity, setOpacity,
    pickSample, uploadFile, uploadMaxMb } = props
  const { t, lang } = useI18n()
  const loading = Boolean(pending)
  const gt = view?.result.gt || null
  const ds = datasetTile(view, t)
  const [baseline, setBaseline] = useState('pranet')
  const baselines = models.filter((m) => m.id !== OURS)
  const baseInfo = models.find((m) => m.id === baseline)
  const baseName = baseInfo?.name || baseline
  const sides = [baseline, OURS].map((id) => {
    const info = models.find((m) => m.id === id)
    const block = resultOf(view, id)
    return { id, info, block, current: stageOf(block, stage, info) }
  })
  const [left, right] = sides
  const delta = gt && left.current && right.current ? (right.current.dice - left.current.dice) * 100 : null

  return (
    <>
      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 xl:grid-cols-4">
        {sides.map((s) => (
          <StatTile key={s.id} label={t('tile.dice', { name: s.info?.name || s.id })} accent={seriesColor(s.id)} loading={loading}
            value={!view ? null : !s.block ? '—' : gt ? fmtPct(s.current?.dice) : '—'} unit="%"
            sub={!view ? t('tile.noImage') : !s.block ? t('tile.modelNotReady') : gt ? t(s.info?.has_stages === false ? 'tile.finalTime' : 'tile.stageTime', { stage, ms: s.block.time_ms.toFixed(0) }) : t('tile.noGt')} />
        ))}
        <StatTile label={t('tile.delta', { name: baseName })} loading={loading}
          value={delta == null ? (view ? '—' : null) : `${delta >= 0 ? '+' : '−'}${Math.abs(delta).toFixed(2)}`} unit={t('tile.points')}
          sub={delta == null ? (view && !gt ? t('tile.noGt') : t('tile.noImage')) : delta >= 0 ? t('tile.scopeBetter') : t('tile.baseBetter', { name: baseName })} />
        <StatTile label={t('tile.dataset')} loading={loading} value={ds.value}
          sub={ds.domain ? <span className="flex items-center gap-1.5"><span className={`h-1.5 w-1.5 rounded-full ${ds.domain === 'seen' ? 'bg-mint' : 'bg-amber'}`} />{ds.sub}</span> : ds.sub} />
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <section className="card space-y-4 lg:col-span-8">
          <div className="flex items-center justify-between gap-3">
            <h2 className="card-title">{t('compare.title')}</h2>
            {view && <span className="truncate text-[12px] text-ink-mute">{viewCaption(view, lang)}</span>}
          </div>
          {baselines.length > 1 && (
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[12px] text-ink-soft">{t('compare.baseline')}</span>
              <div className="flex rounded-lg bg-page/70 p-1" role="radiogroup" aria-label={t('compare.baseline')}>
                {baselines.map((m) => (
                  <button key={m.id} type="button" role="radio" aria-checked={baseline === m.id} disabled={!m.available}
                    onClick={() => setBaseline(m.id)} title={m.available ? `${m.encoder} · ${m.recipe}` : t('toolbar.modelNotReady')}
                    className={`rounded-md px-3 py-1 text-[13px] font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-40 ${baseline === m.id
                      ? 'bg-card text-ink shadow-sm' : 'text-ink-soft hover:text-ink'}`}>
                    {m.name}
                  </button>
                ))}
              </div>
            </div>
          )}
          <ViewerToolbar layers={layers} onLayers={setLayers} opacity={opacity} onOpacity={setOpacity} hasGt={Boolean(gt)} hasImage={Boolean(view)} />
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            {sides.map((s) => (
              <Viewer key={s.id} image={view?.image} stage={s.current} gt={gt} layers={layers} opacity={opacity} loading={loading}
                heightClass="h-[280px] md:h-[360px]"
                title={`${s.info?.name || s.id}${s.info?.has_stages === false ? t('compare.finalOnly') : ''}${view && !s.block ? t('compare.notReady') : ''}`}
                badge={<Badge dice={s.current?.dice} hasGt={Boolean(gt)} />} />
            ))}
          </div>
          <OverlayLegend hasGt={Boolean(gt)} />
          <StageSlider value={stage} onChange={setStage} />
        </section>
        <div className="lg:col-span-4">
          <SamplePicker samples={samples} selectedId={view?.kind === 'sample' ? view.sample.id : null}
            pendingId={pending?.sampleId} onPick={pickSample} onUpload={uploadFile} uploadMaxMb={uploadMaxMb} />
        </div>
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <div className="lg:col-span-7">
          <StageDiceChart series={stageSeries(view, models).filter((s) => s.id === baseline || s.id === OURS)} stage={stage} onStage={setStage} loading={loading} hasGt={Boolean(gt)} />
        </div>
        <section className="card lg:col-span-5">
          <h2 className="card-title mb-3">{t('compare.howTitle')}</h2>
          <ul className="space-y-3 text-[13px] leading-relaxed text-ink-soft">
            {t('compare.how').map((line) => <li key={line}><Rich text={line} /></li>)}
          </ul>
        </section>
      </div>
    </>
  )
}
