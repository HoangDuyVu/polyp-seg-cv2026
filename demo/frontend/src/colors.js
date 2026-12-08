// Màu series cố định theo model (design.md mục 5.2). Đã kiểm tra mù màu và tương phản.
export const SERIES = {
  pranet: '#C77800',
  'polyp-pvt': '#1A9E78',
  polyper: '#6C6FF2',
  'pvt-pranet': '#C2417A',
  scope: '#2B5CE6',
}
export const seriesColor = (id) => SERIES[id] || '#5C6578'

// Màu vẽ trên ảnh nội soi (design.md mục 4.1).
export const OVERLAY = {
  pred: '#39F0B0',
  gt: '#FFD84A',
  under: 'rgba(0,0,0,0.55)',
}

export const STAGES = ['c0', 'c1', 'c2', 'c3']

export const pct = (x, digits = 2) => (x == null ? '—' : (x * 100).toFixed(digits))
