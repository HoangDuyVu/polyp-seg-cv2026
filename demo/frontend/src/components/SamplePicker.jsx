import { useRef, useState } from 'react'
import { sampleLabel, sampleNote, useI18n } from '../i18n.js'

const ACCEPT = 'image/png,image/jpeg,image/bmp'

export default function SamplePicker({ samples, selectedId, pendingId, onPick, onUpload, uploadMaxMb = 10, disabled }) {
  const { t, lang } = useI18n()
  const [tab, setTab] = useState('unseen')
  const [dragging, setDragging] = useState(false)
  const input = useRef(null)
  const groups = { seen: samples.filter((s) => s.domain === 'seen'), unseen: samples.filter((s) => s.domain === 'unseen') }
  const list = groups[tab]

  const take = (files) => {
    const file = files && files[0]
    if (file) onUpload(file)
  }

  return (
    <div className="card flex h-full flex-col">
      <div className="mb-4 flex items-center justify-between">
        <h2 className="card-title">{t('samples.title')}</h2>
        <div className="flex rounded-lg bg-page/70 p-1" role="tablist">
          {[['seen', 'Seen'], ['unseen', 'Unseen']].map(([key, name]) => (
            <button key={key} type="button" role="tab" aria-selected={tab === key} onClick={() => setTab(key)}
              className={`flex items-center gap-1.5 rounded-md px-3 py-1 text-[13px] font-semibold ${tab === key ? 'bg-card text-ink shadow-sm' : 'text-ink-soft hover:text-ink'}`}>
              <span className={`h-1.5 w-1.5 rounded-full ${key === 'seen' ? 'bg-mint' : 'bg-amber'}`} />
              {name}<span className="tabular-nums text-ink-mute">{groups[key].length}</span>
            </button>
          ))}
        </div>
      </div>
      <p className="mb-3 text-[12px] text-ink-soft">
        {tab === 'seen' ? t('samples.seenDesc') : t('samples.unseenDesc')}
      </p>
      <div className="grid max-h-[372px] grid-cols-3 gap-2.5 overflow-y-auto pr-1">
        {list.length === 0 && <p className="col-span-3 py-6 text-center text-[13px] text-ink-mute">{t('samples.empty')}</p>}
        {list.map((s) => {
          const selected = s.id === selectedId
          const pending = s.id === pendingId
          const label = sampleLabel(s, lang)
          const note = sampleNote(s, lang)
          return (
            <button key={s.id} type="button" onClick={() => onPick(s)} disabled={disabled}
              title={note}
              className={`group relative overflow-hidden rounded-lg bg-page text-left ring-offset-2 transition ${selected
                ? 'ring-2 ring-primary' : 'hover:ring-2 hover:ring-primary/40'}`}>
              <img src={s.thumb_url} alt={note || s.id} loading="lazy" className="aspect-[4/3] w-full object-cover" />
              <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/75 to-transparent px-1.5 pb-1 pt-4">
                <div className="truncate text-[11px] font-semibold text-white">{s.dataset}</div>
                {label && <div className="truncate text-[10px] text-white/80">{label}</div>}
              </div>
              {pending && <div className="absolute inset-0 grid place-items-center bg-black/40"><span className="h-5 w-5 animate-spin rounded-full border-2 border-white border-t-transparent" /></div>}
            </button>
          )
        })}
      </div>
      <label
        onDragOver={(e) => { e.preventDefault(); setDragging(true) }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => { e.preventDefault(); setDragging(false); take(e.dataTransfer.files) }}
        className={`mt-4 flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed px-4 py-5 text-center transition-colors ${dragging
          ? 'border-primary bg-primary-soft' : 'border-line hover:border-primary/50 hover:bg-page/50'}`}>
        <svg viewBox="0 0 24 24" className="h-6 w-6 text-primary" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
          <path d="M12 16V4 M7 9l5-5 5 5 M4 16v3h16v-3" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
        <span className="mt-2 text-[13px] font-semibold text-ink">{t('upload.title')}</span>
        <span className="mt-0.5 text-[12px] text-ink-mute">{t('upload.hint', { mb: uploadMaxMb })}</span>
        <input ref={input} type="file" accept={ACCEPT} className="sr-only" disabled={disabled}
          onChange={(e) => { take(e.target.files); e.target.value = '' }} />
      </label>
    </div>
  )
}
