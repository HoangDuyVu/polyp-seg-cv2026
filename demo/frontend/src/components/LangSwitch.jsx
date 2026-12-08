import { LANGS, useI18n } from '../i18n.js'

export default function LangSwitch() {
  const { lang, setLang, t } = useI18n()
  return (
    <div className="inline-flex rounded-lg bg-page/70 p-1" role="radiogroup" aria-label={t('lang.switch')}>
      {LANGS.map((code) => (
        <button key={code} type="button" role="radio" aria-checked={lang === code} onClick={() => setLang(code)}
          className={`rounded-md px-2.5 py-1 text-[12px] font-bold uppercase tracking-wider transition-colors ${lang === code
            ? 'bg-card text-primary shadow-sm' : 'text-ink-mute hover:text-ink'}`}>
          {code}
        </button>
      ))}
    </div>
  )
}
