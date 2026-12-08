/** Hiển thị chuỗi có **đậm** (dùng cho câu dịch có phần nhấn mạnh). */
export default function Rich({ text }) {
  return text.split('**').map((part, i) => (i % 2 ? <span key={i} className="font-semibold text-ink">{part}</span> : part))
}
