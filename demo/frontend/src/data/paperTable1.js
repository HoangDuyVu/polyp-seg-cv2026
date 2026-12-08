// Bảng I của paper: Dice foreground (%), test hai kích thước 352/448, trung bình logits, ngưỡng 0.5.
// Nguồn: demo/design.md mục 8. Sửa ở đó trước rồi mới sửa ở đây.

export const DATASETS = [
  { id: 'kvasir', name: 'Kvasir', domain: 'seen' },
  { id: 'clinicdb', name: 'ClinicDB', domain: 'seen' },
  { id: 'cvc300', name: 'CVC-300', domain: 'unseen' },
  { id: 'colondb', name: 'ColonDB', domain: 'unseen' },
  { id: 'etis', name: 'ETIS', domain: 'unseen' },
]

export const PAPER_ROWS = [
  { model: 'PraNet', id: 'pranet', dice: [88.43, 87.45, 87.97, 67.79, 61.71], mean: 78.67 },
  { model: 'Polyp-PVT', id: 'polyp-pvt', dice: [91.73, 93.03, 89.26, 78.18, 79.18], mean: 86.27 },
  { model: 'Polyper', id: 'polyper', dice: [87.34, 87.51, 87.2, 70.77, 63.7], mean: 79.3 },
  { model: 'PVT-PraNet', id: 'pvt-pranet', dice: [92.83, 91.44, 89.82, 81.03, 79.73], mean: 86.97 },
  { model: 'SCOPE (ours)', id: 'scope', dice: [92.66, 93.25, 89.8, 80.82, 79.0], mean: 87.11, ours: true },
]

// Ghi chú giao thức đánh giá (hai ngôn ngữ) nằm trong src/i18n.js: paper.protocolNotes.
