import { useEffect } from 'react'
import { useI18n } from '../i18n.js'

function ToastItem({ toast, onClose }) {
  const { t } = useI18n()
  useEffect(() => {
    const timer = setTimeout(() => onClose(toast.id), 7000)
    return () => clearTimeout(timer)
  }, [toast.id, onClose])
  return (
    <div role="alert" className="pointer-events-auto flex w-[340px] items-start gap-3 rounded-xl bg-card p-4 shadow-card ring-1 ring-danger/30">
      <span className="mt-1 h-2.5 w-2.5 shrink-0 rounded-full bg-danger" />
      <div className="min-w-0 flex-1">
        <div className="font-semibold text-danger">{toast.title || t('toast.error')}</div>
        <div className="mt-0.5 break-words text-[13px] text-ink-soft">{toast.message}</div>
      </div>
      <button type="button" onClick={() => onClose(toast.id)} className="rounded-md px-1 text-ink-mute hover:text-ink" aria-label={t('toast.close')}>×</button>
    </div>
  )
}

export default function Toasts({ toasts, onClose }) {
  return (
    <div className="pointer-events-none fixed bottom-6 right-6 z-50 flex flex-col gap-3">
      {toasts.map((t) => <ToastItem key={t.id} toast={t} onClose={onClose} />)}
    </div>
  )
}
