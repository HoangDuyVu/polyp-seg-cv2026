export default function StatTile({ label, value, unit, sub, loading, accent }) {
  return (
    <div className="card flex min-h-[112px] flex-col justify-between">
      <div className="flex items-center gap-2">
        {accent && <span className="h-2 w-2 rounded-full" style={{ background: accent }} />}
        <span className="label">{label}</span>
      </div>
      {loading ? (
        <div className="mt-3 space-y-2"><div className="skeleton h-7 w-24" /><div className="skeleton h-3 w-32" /></div>
      ) : (
        <div className="mt-3">
          <div className="stat">
            {value ?? '—'}
            {value != null && value !== '—' && unit && <span className="ml-1 text-[16px] font-semibold text-ink-soft">{unit}</span>}
          </div>
          <div className="mt-1.5 min-h-[18px] text-[12px] text-ink-soft">{sub}</div>
        </div>
      )}
    </div>
  )
}
