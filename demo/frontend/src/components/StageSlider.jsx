import { STAGES } from '../colors.js'
import { useI18n } from '../i18n.js'

export default function StageSlider({ value, onChange, dice }) {
  const { t } = useI18n()
  const index = STAGES.indexOf(value)
  return (
    <div>
      <div className="mb-2 flex items-center justify-between">
        <span className="label">{t('stage.title')}</span>
        <span className="text-[12px] text-ink-mute">{t('stage.keys')}</span>
      </div>
      <div className="relative" role="radiogroup" aria-label={t('stage.title')}>
        <div className="absolute left-[12.5%] right-[12.5%] top-[15px] h-[3px] rounded-full bg-line" />
        <div className="absolute left-[12.5%] top-[15px] h-[3px] rounded-full bg-primary transition-all"
          style={{ width: `${(index / (STAGES.length - 1)) * 75}%` }} />
        <div className="relative grid grid-cols-4">
          {STAGES.map((stage, i) => {
            const active = stage === value
            const passed = i <= index
            return (
              <button key={stage} type="button" role="radio" aria-checked={active} onClick={() => onChange(stage)}
                className="group flex flex-col items-center gap-1 rounded-lg pb-1">
                <span className={`grid h-[33px] w-[33px] place-items-center rounded-full border-2 text-[12px] font-bold transition-colors ${active
                  ? 'border-primary bg-primary text-white' : passed ? 'border-primary bg-card text-primary' : 'border-line bg-card text-ink-mute group-hover:border-primary/50'}`}>
                  {stage}
                </span>
                <span className={`text-[12px] ${active ? 'font-semibold text-ink' : 'text-ink-mute'}`}>{t(`stage.${stage}`)}</span>
                {dice && <span className="text-[11px] tabular-nums text-ink-soft">{dice[stage]}</span>}
              </button>
            )
          })}
        </div>
      </div>
    </div>
  )
}
