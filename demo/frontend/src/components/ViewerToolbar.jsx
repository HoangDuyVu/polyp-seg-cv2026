import { useI18n } from '../i18n.js'

function Toggle({ on, disabled, onClick, children, title }) {
  return (
    <button type="button" onClick={onClick} disabled={disabled} aria-pressed={on} title={title}
      className={`rounded-lg px-3 py-1.5 text-[13px] font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-40 ${on
        ? 'bg-primary-soft text-primary' : 'bg-page/70 text-ink-soft hover:text-ink'}`}>
      {children}
    </button>
  )
}

export default function ViewerToolbar({ models, model, onModel, layers, onLayers, opacity, onOpacity, hasGt, hasImage = true }) {
  const { t } = useI18n()
  const flip = (key) => onLayers({ ...layers, [key]: !layers[key] })
  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-3">
      {models && (
        <div className="flex rounded-lg bg-page/70 p-1" role="radiogroup" aria-label={t('toolbar.modelAria')}>
          {models.map((m) => (
            <button key={m.id} type="button" role="radio" aria-checked={model === m.id} disabled={!m.available}
              onClick={() => onModel(m.id)} title={m.available ? `${m.encoder} · ${m.recipe}` : t('toolbar.modelNotReady')}
              className={`rounded-md px-3 py-1 text-[13px] font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-40 ${model === m.id
                ? 'bg-card text-ink shadow-sm' : 'text-ink-soft hover:text-ink'}`}>
              {m.name}
            </button>
          ))}
        </div>
      )}
      <div className="flex flex-wrap gap-2">
        <Toggle on={layers.pred} onClick={() => flip('pred')}>{t('toolbar.pred')}</Toggle>
        <Toggle on={layers.gt && hasGt} disabled={!hasGt} onClick={() => flip('gt')}
          title={hasGt || !hasImage ? '' : t('toolbar.noGt')}>{t('toolbar.gt')}</Toggle>
        <Toggle on={layers.fill} onClick={() => flip('fill')}>{t('toolbar.fill')}</Toggle>
      </div>
      <label className="ml-auto flex items-center gap-2 rounded-lg text-[12px] text-ink-soft">
        {t('toolbar.opacity')}
        <input type="range" min="0" max="0.8" step="0.05" value={opacity} disabled={!layers.fill}
          onChange={(e) => onOpacity(Number(e.target.value))} className="opacity-range w-28 disabled:opacity-40" />
        <span className="w-8 tabular-nums text-ink">{Math.round(opacity * 100)}%</span>
      </label>
    </div>
  )
}
