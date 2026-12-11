import { STAGES } from '../colors.js'
import { sampleNote } from '../i18n.js'

export const resultOf = (view, modelId) => view?.result.results.find((r) => r.model === modelId) || null

/** Khối của tầng đang chọn; model không có tầng thì dùng tầng cuối. */
export function stageOf(block, stage, modelInfo) {
  if (!block) return null
  const key = modelInfo && modelInfo.has_stages === false ? block.final_stage : stage
  return block.stages[key] || null
}

export function stageSeries(view, models) {
  if (!view) return []
  return view.result.results.map((r) => {
    const name = models.find((m) => m.id === r.model)?.name || r.model
    // Model không có tầng (Polyp-PVT) chỉ có đầu ra cuối: không vẽ đường c0..c3.
    if (!STAGES.every((s) => r.stages[s])) return { id: r.model, name, finalOnly: true, final: r.stages[r.final_stage]?.dice ?? 0 }
    return { id: r.model, name, values: Object.fromEntries(STAGES.map((s) => [s, r.stages[s]?.dice ?? 0])) }
  })
}

export function datasetTile(view, t) {
  if (!view) return { value: null, sub: t('tile.noImage') }
  const dims = `${view.image.width}×${view.image.height}`
  if (view.kind === 'upload') return { value: t('tile.upload'), sub: `${dims} · ${view.fileName}` }
  return { value: view.sample.dataset, sub: `${view.sample.domain === 'seen' ? t('tile.seen') : t('tile.unseen')} · ${dims}`, domain: view.sample.domain }
}

/** Dòng mô tả ảnh đang xem ở đầu khung xem. */
export const viewCaption = (view, lang) => (view.kind === 'sample' ? sampleNote(view.sample, lang) : view.fileName)

export const fmtPct = (x, digits = 2) => (x == null ? null : (x * 100).toFixed(digits))
