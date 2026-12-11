// Fig. 1 of the paper, redrawn: encoder → RFB/PPD → coarse head → c0 → three reverse-attention stages.
// Main flow runs left to right on one line; every supervised output (c0–c3) drops to one row underneath.
const INK = '#1B2130'
const SOFT = '#5C6578'
const MUTE = '#98A1B2'
const LINE = '#C9D0DB'
const PRIMARY = '#2B5CE6'
const MID = 161 // y of the main flow
const OUT = 238 // y of the output row

function Box({ cx, cy, w, h, title, sub, accent }) {
  const x = cx - w / 2
  const y = cy - h / 2
  return (
    <g>
      <rect x={x} y={y} width={w} height={h} rx="10" fill={accent ? '#EAF0FE' : '#fff'} stroke={accent ? PRIMARY : LINE} strokeWidth={accent ? 2 : 1.5} />
      <text x={cx} y={cy + (sub ? -3 : 4.5)} textAnchor="middle" fontSize="13" fontWeight="600" fill={accent ? PRIMARY : INK}>{title}</text>
      {sub && <text x={cx} y={cy + 13} textAnchor="middle" fontSize="10.5" fill={SOFT}>{sub}</text>}
    </g>
  )
}

function Pill({ cx, label, note, strong }) {
  return (
    <g>
      <rect x={cx - 20} y={OUT - 13} width="40" height="26" rx="13" fill={strong ? INK : '#fff'} stroke={strong ? INK : SOFT} strokeWidth="1.5" />
      <text x={cx} y={OUT + 4.5} textAnchor="middle" fontSize="12" fontWeight="700" fill={strong ? '#fff' : INK}>{label}</text>
      {note && <text x={cx} y={OUT + 32} textAnchor="middle" fontSize="11" fontWeight={strong ? 600 : 400} fill={strong ? INK : SOFT}>{note}</text>}
    </g>
  )
}

const Arrow = ({ d, dashed }) => (
  <path d={d} fill="none" stroke={dashed ? MUTE : SOFT} strokeWidth="1.5" strokeDasharray={dashed ? '5 4' : undefined} markerEnd="url(#pipe-arrow)" />
)

export default function Pipeline() {
  const feat = [['X1', 80, 4], ['X2', 120, 8], ['X3', 160, 16], ['X4', 200, 32]]
  const ra = [
    { name: 'RA4', cx: 796, feat: 'X4', out: 'c1' },
    { name: 'RA3', cx: 918, feat: 'X3', out: 'c2' },
    { name: 'RA2', cx: 1040, feat: 'X2', out: 'c3' },
  ]
  const head = { cx: 540, w: 136 }
  const junction = 676
  return (
    <div className="overflow-x-auto">
      <svg viewBox="0 0 1092 290" className="w-full min-w-[820px]" role="img"
        aria-label="Pipeline: image, encoder features X1 to X4, RFB and PPD, coarse head producing c0, then reverse-attention stages RA4, RA3 and RA2 producing c1, c2 and c3. All four outputs are supervised.">
        <defs>
          <marker id="pipe-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
            <path d="M0,0 L10,5 L0,10 z" fill={SOFT} />
          </marker>
        </defs>

        <Box cx={50} cy={MID} w={84} h={64} title="Image" sub="256–448 px" />
        <Arrow d={`M92,${MID} H118`} />

        <rect x={120} y={14} width={116} height={230} rx="12" fill="#F3F5F9" stroke={LINE} strokeWidth="1.5" />
        <text x={178} y={38} textAnchor="middle" fontSize="13" fontWeight="600" fill={INK}>Encoder</text>
        <text x={178} y={54} textAnchor="middle" fontSize="11" fill={SOFT}>PVTv2-B2</text>
        {feat.map(([k, y, s]) => (
          <g key={k}>
            <rect x={132} y={y - 14} width={92} height={28} rx="7" fill="#fff" stroke={LINE} />
            <text x={178} y={y + 4.5} textAnchor="middle" fontSize="12" fill={INK}><tspan fontWeight="600">{k}</tspan> · 1/{s}</text>
          </g>
        ))}

        {feat.slice(1).map(([k, y]) => (
          <g key={k}>
            <Arrow d={`M224,${y} H262`} />
            <Box cx={294} cy={y} w={60} h={28} title="RFB" />
            <Arrow d={`M324,${y} H354`} />
          </g>
        ))}
        <Box cx={394} cy={MID} w={76} h={112} title="PPD" sub="96 channels" />

        <Arrow d={`M224,80 H${head.cx} V${MID - 27}`} dashed />
        <text x={(224 + head.cx) / 2 + 40} y={72} textAnchor="middle" fontSize="11" fill={MUTE}>X1 path: used by LFH, zero in RSH</text>

        <Arrow d={`M432,${MID} H${head.cx - head.w / 2 - 2}`} />
        <text x={452} y={MID - 8} textAnchor="middle" fontSize="11" fontWeight="600" fill={SOFT}>S</text>
        <Box cx={head.cx} cy={MID} w={head.w} h={52} title="Coarse head" sub="Linear · LFH · RSH" accent />

        <Arrow d={`M${head.cx + head.w / 2},${MID} H${ra[0].cx - 46}`} />
        <circle cx={junction} cy={MID} r="3.5" fill={SOFT} />
        <Arrow d={`M${junction},${MID} V${OUT - 15}`} />
        <Pill cx={junction} label="c0" note="coarse map" />

        {ra.map((s, i) => (
          <g key={s.name}>
            <rect x={s.cx - 20} y={84} width="40" height="22" rx="6" fill="#F3F5F9" stroke={LINE} />
            <text x={s.cx} y={99} textAnchor="middle" fontSize="11" fontWeight="600" fill={SOFT}>{s.feat}</text>
            <Arrow d={`M${s.cx},106 V${MID - 27}`} />
            <Box cx={s.cx} cy={MID} w={88} h={52} title={s.name} sub="reverse attn." />
            <Arrow d={`M${s.cx},${MID + 26} V${OUT - 15}`} />
            <Pill cx={s.cx} label={s.out} note={i === 2 ? 'final output' : null} strong={i === 2} />
            {i < 2 && <Arrow d={`M${s.cx + 44},${MID} H${ra[i + 1].cx - 46}`} />}
          </g>
        ))}
      </svg>
    </div>
  )
}
