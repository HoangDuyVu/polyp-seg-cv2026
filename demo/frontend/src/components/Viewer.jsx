import { OVERLAY } from '../colors.js'
import { useI18n } from '../i18n.js'

const toPath = (contours) =>
  (contours || []).filter((c) => c.length > 1).map((c) => `M${c.map((p) => `${p[0]} ${p[1]}`).join('L')}Z`).join('')

function Spinner() {
  return (
    <svg viewBox="0 0 40 40" className="h-10 w-10 animate-spin" aria-hidden="true">
      <circle cx="20" cy="20" r="16" fill="none" stroke="rgba(255,255,255,0.25)" strokeWidth="4" />
      <path d="M20 4a16 16 0 0 1 16 16" fill="none" stroke="#fff" strokeWidth="4" strokeLinecap="round" />
    </svg>
  )
}

/**
 * Ảnh + SVG viền chồng lên. Ảnh `object-contain`, SVG viewBox = kích thước ảnh gốc với
 * preserveAspectRatio mặc định (xMidYMid meet) nên viền luôn khớp ảnh ở mọi kích thước khung.
 */
export default function Viewer({ image, stage, gt, layers, opacity, loading, heightClass = 'h-[460px]', title, badge }) {
  const { t } = useI18n()
  const predPath = stage ? toPath(stage.contours) : ''
  const gtPath = gt ? toPath(gt.contours) : ''
  return (
    <div className={`relative w-full overflow-hidden rounded-xl bg-[#11151f] ${heightClass}`}>
      {image ? (
        <>
          <img src={image.url} alt={image.alt || t('viewer.alt')} draggable={false}
            className="absolute inset-0 h-full w-full select-none object-contain" />
          <svg viewBox={`0 0 ${image.width} ${image.height}`} className="pointer-events-none absolute inset-0 h-full w-full"
            aria-hidden="true">
            {layers.fill && predPath && (
              <path d={predPath} fill={OVERLAY.pred} fillOpacity={opacity} stroke="none" />
            )}
            {layers.gt && gtPath && (
              <>
                <path d={gtPath} fill="none" stroke={OVERLAY.under} strokeWidth="4" strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
                <path d={gtPath} fill="none" stroke={OVERLAY.gt} strokeWidth="2" strokeDasharray="6 4" strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
              </>
            )}
            {layers.pred && predPath && (
              <>
                <path d={predPath} fill="none" stroke={OVERLAY.under} strokeWidth="4.5" strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
                <path d={predPath} fill="none" stroke={OVERLAY.pred} strokeWidth="2.5" strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
              </>
            )}
          </svg>
        </>
      ) : loading ? null : (
        <div className="absolute inset-0 grid place-items-center p-6 text-center">
          <div>
            <svg viewBox="0 0 24 24" className="mx-auto h-10 w-10 text-white/40" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
              <rect x="3" y="5" width="18" height="14" rx="2" /><circle cx="9" cy="10" r="1.6" /><path d="m21 16-5-5-8 8" />
            </svg>
            <p className="mt-3 text-[14px] text-white/70">{t('viewer.empty')}</p>
          </div>
        </div>
      )}
      {(title || badge) && (
        <div className="pointer-events-none absolute left-3 top-3 flex items-center gap-2">
          {title && <span className="rounded-lg bg-black/55 px-2.5 py-1 text-[12px] font-semibold text-white">{title}</span>}
          {badge}
        </div>
      )}
      {image && stage && predPath === '' && !loading && (
        <div className="pointer-events-none absolute bottom-3 left-3 rounded-lg bg-black/60 px-2.5 py-1 text-[12px] text-white">
          {t('viewer.noRegion')}
        </div>
      )}
      {loading && (
        <div className="absolute inset-0 grid place-items-center bg-[#11151f]/55 backdrop-blur-[1px]" aria-live="polite">
          <div className="flex flex-col items-center gap-2 text-[13px] text-white"><Spinner />{t('viewer.running')}</div>
        </div>
      )}
    </div>
  )
}

export function OverlayLegend({ hasGt }) {
  const { t } = useI18n()
  return (
    <div className="flex flex-wrap items-center gap-x-5 gap-y-1 text-[12px] text-ink-soft">
      <span className="flex items-center gap-2">
        <svg width="26" height="8" aria-hidden="true"><line x1="1" y1="4" x2="25" y2="4" stroke={OVERLAY.under} strokeWidth="5" /><line x1="1" y1="4" x2="25" y2="4" stroke={OVERLAY.pred} strokeWidth="2.5" /></svg>
        {t('legend.pred')}
      </span>
      <span className={`flex items-center gap-2 ${hasGt ? '' : 'opacity-50'}`}>
        <svg width="26" height="8" aria-hidden="true"><line x1="1" y1="4" x2="25" y2="4" stroke={OVERLAY.under} strokeWidth="4" /><line x1="1" y1="4" x2="25" y2="4" stroke={OVERLAY.gt} strokeWidth="2" strokeDasharray="6 4" /></svg>
        {t('legend.gt')}{hasGt ? '' : t('legend.gtMissing')}
      </span>
    </div>
  )
}
