import { useI18n } from '../i18n.js'

export default function MockBanner() {
  const { t } = useI18n()
  return (
    <div role="alert" className="flex items-start gap-3 rounded-2xl border border-amber/40 bg-amber/10 px-5 py-3 text-[13px] text-[#7a4a00]">
      <svg viewBox="0 0 24 24" className="mt-0.5 h-5 w-5 shrink-0" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
        <path d="M12 3 2 20h20L12 3z M12 10v4 M12 17h.01" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      <div>
        <span className="font-semibold">{t('mock.title')}</span> {t('mock.body')}
      </div>
    </div>
  )
}
