import StatTile from '../components/StatTile.jsx'
import Viewer, { OverlayLegend } from '../components/Viewer.jsx'
import ViewerToolbar from '../components/ViewerToolbar.jsx'
import StageSlider from '../components/StageSlider.jsx'
import SamplePicker from '../components/SamplePicker.jsx'
import StageDiceChart from '../components/StageDiceChart.jsx'
import PaperChart from '../components/PaperChart.jsx'
import { PAPER_ROWS } from '../data/paperTable1.js'
import { seriesColor } from '../colors.js'
import { datasetTile, fmtPct, resultOf, stageOf, stageSeries, viewCaption } from './common.js'
import { useI18n } from '../i18n.js'

export default function SegmentScreen(props) {
  const { models, samples, view, pending, model, setModel, stage, setStage, layers, setLayers, opacity, setOpacity,
    pickSample, uploadFile, uploadMaxMb, goPaper } = props
  const { t, lang } = useI18n()
  const loading = Boolean(pending)
  const info = models.find((m) => m.id === model)
  const block = resultOf(view, model)
  const current = stageOf(block, stage, info)
  const gt = view?.result.gt || null
  const ds = datasetTile(view, t)
  const displayStage = info?.has_stages === false ? block?.final_stage : stage

  return (
    <>
      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 xl:grid-cols-4">
        <StatTile label={t('tile.dice', { name: info?.name || '' })} accent={seriesColor(model)} loading={loading}
          value={view ? (gt ? fmtPct(current?.dice) : '—') : null} unit="%"
          sub={!view ? t('tile.noImage') : gt ? t(info?.has_stages === false ? 'tile.diceSubFinal' : 'tile.diceSub', { stage: displayStage }) : t('tile.noGt')} />
        <StatTile label={t('tile.time')} loading={loading} value={block ? block.time_ms.toFixed(0) : null} unit="ms"
          sub={block ? t('tile.timeSub') : t('tile.noImage')} />
        <StatTile label={t('tile.area')} loading={loading} value={current ? fmtPct(current.area_ratio) : null} unit="%"
          sub={current && gt ? t('tile.areaGt', { p: fmtPct(gt.area_ratio) }) : t('tile.areaSub')} />
        <StatTile label={t('tile.dataset')} loading={loading} value={ds.value}
          sub={ds.domain ? <span className="flex items-center gap-1.5"><span className={`h-1.5 w-1.5 rounded-full ${ds.domain === 'seen' ? 'bg-mint' : 'bg-amber'}`} />{ds.sub}</span> : ds.sub} />
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <section className="card space-y-4 lg:col-span-8">
          <div className="flex items-center justify-between gap-3">
            <h2 className="card-title">{t('segment.viewer')}</h2>
            {view && <span className="truncate text-[12px] text-ink-mute">{viewCaption(view, lang)}</span>}
          </div>
          <ViewerToolbar models={models} model={model} onModel={setModel} layers={layers} onLayers={setLayers}
            opacity={opacity} onOpacity={setOpacity} hasGt={Boolean(gt)} hasImage={Boolean(view)} />
          <Viewer image={view?.image} stage={current} gt={gt} layers={layers} opacity={opacity} loading={loading}
            heightClass="h-[320px] md:h-[460px]" />
          <OverlayLegend hasGt={Boolean(gt)} />
          {info?.has_stages !== false && (
            <StageSlider value={stage} onChange={setStage}
              dice={block && gt ? Object.fromEntries(Object.entries(block.stages).map(([k, v]) => [k, t('stage.dice', { v: fmtPct(v.dice, 1) })])) : null} />
          )}
        </section>
        <div className="lg:col-span-4">
          <SamplePicker samples={samples} selectedId={view?.kind === 'sample' ? view.sample.id : null}
            pendingId={pending?.sampleId} onPick={pickSample} onUpload={uploadFile} uploadMaxMb={uploadMaxMb} />
        </div>
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <div className="lg:col-span-6">
          <StageDiceChart series={stageSeries(view, models)} stage={stage} onStage={setStage} loading={loading} hasGt={Boolean(gt)} />
        </div>
        <section className="card lg:col-span-6">
          <div className="mb-1 flex items-center justify-between">
            <h2 className="card-title">{t('segment.paperTitle')}</h2>
            <button type="button" onClick={goPaper} className="rounded-lg px-2 py-1 text-[13px] font-semibold text-primary hover:bg-primary-soft">{t('segment.paperMore')}</button>
          </div>
          <p className="mb-3 text-[12px] text-ink-soft">{t('segment.paperDesc')}</p>
          <PaperChart rows={PAPER_ROWS.filter((r) => r.id !== 'polyper')} height={230} width={580} />
        </section>
      </div>
    </>
  )
}
