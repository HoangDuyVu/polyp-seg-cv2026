import { useI18n } from '../i18n.js'
import LangSwitch from './LangSwitch.jsx'

const NAV = [
  { id: 'segment', label: 'nav.segment', icon: 'M4 5h16v14H4z M8 14c1.5-3 3-4 5-2.5S16 13 17 11' },
  { id: 'compare', label: 'nav.compare', icon: 'M4 5h7v14H4z M13 5h7v14h-7z' },
  { id: 'paper', label: 'nav.paper', icon: 'M5 19V10 M10 19V5 M15 19v-7 M20 19V8' },
]

function Icon({ d }) {
  return (
    <svg viewBox="0 0 24 24" className="h-[18px] w-[18px] shrink-0" fill="none" stroke="currentColor"
      strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={d} />
    </svg>
  )
}

function VramRing({ used, total }) {
  const { t } = useI18n()
  const ratio = total ? Math.min(1, used / total) : 0
  const r = 22
  const c = 2 * Math.PI * r
  const color = ratio > 0.85 ? '#E5484D' : ratio > 0.6 ? '#F5A524' : '#2FCB9B'
  return (
    <svg viewBox="0 0 56 56" className="h-14 w-14 shrink-0" role="img"
      aria-label={t('status.vramAria', { p: Math.round(ratio * 100) })}>
      <circle cx="28" cy="28" r={r} fill="none" stroke="#E6EAF1" strokeWidth="6" />
      <circle cx="28" cy="28" r={r} fill="none" stroke={color} strokeWidth="6" strokeLinecap="round"
        strokeDasharray={`${c * ratio} ${c}`} transform="rotate(-90 28 28)" />
      <text x="28" y="32" textAnchor="middle" className="fill-ink text-[12px] font-bold tabular-nums">
        {Math.round(ratio * 100)}%
      </text>
    </svg>
  )
}

function StatusCard({ health, connection, models }) {
  const { t } = useI18n()
  if (connection === 'lost') {
    return (
      <div className="rounded-xl border border-danger/30 bg-danger/5 p-4">
        <div className="flex items-center gap-2 font-semibold text-danger">
          <span className="h-2 w-2 rounded-full bg-danger" /> {t('status.lost')}
        </div>
        <p className="mt-1 text-[12px] text-ink-soft">{t('status.lostBody')}</p>
      </div>
    )
  }
  if (!health) {
    return <div className="rounded-xl bg-page/60 p-4"><div className="skeleton h-4 w-24" /></div>
  }
  const gpu = health.gpu
  const mock = health.engine === 'mock'
  return (
    <div className="rounded-xl bg-page/60 p-4">
      <div className="label">{t('status.title')}</div>
      <div className="mt-2 flex items-center gap-2 font-semibold">
        <span className={`h-2 w-2 rounded-full ${mock ? 'bg-amber' : 'bg-mint'}`} />
        {mock ? t('status.engineMock') : t('status.engineTorch')}
      </div>
      <div className="mt-3 flex items-center gap-3">
        {gpu ? <VramRing used={gpu.vram_used_mb} total={gpu.vram_total_mb} /> : null}
        <div className="min-w-0 text-[12px] leading-snug text-ink-soft">
          <div className="truncate font-semibold text-ink" title={gpu?.name}>{gpu ? gpu.name : t('status.noGpu')}</div>
          {gpu ? <div className="tabular-nums">{t('status.vram', { used: (gpu.vram_used_mb / 1024).toFixed(1), total: (gpu.vram_total_mb / 1024).toFixed(1) })}</div>
            : <div>{t('status.device', { device: health.device })}</div>}
        </div>
      </div>
      <ul className="mt-3 space-y-1 text-[12px]">
        {models.map((m) => (
          <li key={m.id} className="flex items-center justify-between gap-2">
            <span className="text-ink-soft">{m.name}</span>
            <span className={`chip ${m.status === 'ready' ? 'bg-mint/15 text-[#13865f]'
              : m.status === 'error' ? 'bg-danger/10 text-danger' : 'bg-amber/15 text-[#9a5d00]'}`}
              title={m.error || ''}>
              {m.status === 'ready' ? t('model.ready') : m.status === 'error' ? t('model.error') : t('model.loading')}
            </span>
          </li>
        ))}
      </ul>
    </div>
  )
}

export default function Sidebar({ screen, onScreen, health, connection, models }) {
  const { t } = useI18n()
  return (
    <aside className="flex flex-col gap-4 bg-card px-4 py-4 shadow-card lg:fixed lg:inset-y-0 lg:left-0 lg:w-[240px] lg:gap-6 lg:py-6">
      <div className="flex items-center gap-3 px-2">
        <div className="grid h-9 w-9 place-items-center rounded-xl bg-primary text-white">
          <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
            <ellipse cx="12" cy="12" rx="7" ry="5.5" /><circle cx="12" cy="12" r="1.6" fill="currentColor" />
          </svg>
        </div>
        <div>
          <div className="text-[15px] font-bold leading-tight">Polyp Demo</div>
          <div className="text-[11px] text-ink-mute">SCOPE · CV 2026</div>
        </div>
      </div>
      <div className="px-2"><LangSwitch /></div>
      <nav className="flex gap-1 overflow-x-auto lg:flex-col" aria-label={t('nav.aria')}>
        {NAV.map((item) => {
          const active = item.id === screen
          return (
            <button key={item.id} type="button" onClick={() => onScreen(item.id)}
              aria-current={active ? 'page' : undefined}
              className={`relative flex shrink-0 items-center gap-3 rounded-lg px-3 py-2.5 text-left font-semibold transition-colors ${active
                ? 'bg-primary-soft text-primary' : 'text-ink-soft hover:bg-page/70 hover:text-ink'}`}>
              {active && <span className="absolute left-0 top-2 bottom-2 hidden w-[3px] rounded-full bg-primary lg:block" />}
              <Icon d={item.icon} />
              {t(item.label)}
            </button>
          )
        })}
      </nav>
      <div className="lg:mt-auto">
        <StatusCard health={health} connection={connection} models={models} />
      </div>
    </aside>
  )
}
