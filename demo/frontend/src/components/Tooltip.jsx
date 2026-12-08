/** Tooltip đặt theo toạ độ phần trăm trong khung biểu đồ (khung phải là `relative`). */
export default function Tooltip({ tip }) {
  if (!tip) return null
  const flip = tip.x > 70
  return (
    <div className="pointer-events-none absolute z-10 min-w-[150px] rounded-lg bg-ink px-3 py-2 text-[12px] text-white shadow-lg"
      style={{ left: `${tip.x}%`, top: `${tip.y}%`, transform: `translate(${flip ? 'calc(-100% - 10px)' : '10px'}, -50%)` }}>
      <div className="mb-1 font-semibold">{tip.title}</div>
      {tip.rows.map((row) => (
        <div key={row.name} className="flex items-center justify-between gap-4">
          <span className="flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full" style={{ background: row.color }} />{row.name}
          </span>
          <span className="font-semibold tabular-nums">{row.value}</span>
        </div>
      ))}
    </div>
  )
}

export function Legend({ items }) {
  return (
    <div className="flex flex-wrap gap-x-4 gap-y-1 text-[12px] text-ink-soft">
      {items.map((item) => (
        <span key={item.name} className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-[3px]" style={{ background: item.color }} />
          <span className={item.bold ? 'font-semibold text-ink' : ''}>{item.name}</span>
        </span>
      ))}
    </div>
  )
}
