// Gọi API của backend (design.md mục 3). Lỗi ném ApiError với thông báo tiếng Việt.

export class ApiError extends Error {
  constructor(message, status = 0) {
    super(message)
    this.status = status
  }
}

async function request(path, options = {}) {
  let response
  try {
    response = await fetch(path, options)
  } catch {
    throw new ApiError('network', 0)
  }
  let body = null
  try {
    body = await response.json()
  } catch {
    body = null
  }
  if (!response.ok) {
    const detail = body && typeof body.detail === 'string' ? body.detail : `HTTP ${response.status}`
    throw new ApiError(detail, response.status)
  }
  return body
}

// Bản tĩnh (npm run build:static): đọc kết quả đã xuất sẵn từ model thật (demo/tools/export_static.py),
// không cần server; không tải ảnh lên được.
export const STATIC = import.meta.env.VITE_STATIC === '1'
// ?v=<thời điểm build>: sau mỗi lần xuất lại dữ liệu, trình duyệt không dùng bản JSON cũ trong cache.
const data = (name) => request(`${import.meta.env.BASE_URL}data/${name}?v=${__DATA_VERSION__}`)

export const getHealth = () => (STATIC ? data('health.json') : request('/api/health'))
export const getModels = () => (STATIC ? data('models.json') : request('/api/models'))
export const getSamples = () => (STATIC ? data('samples.json') : request('/api/samples'))

/** source: { sampleId } hoặc { file }. models: mảng id. */
export function predict(source, models) {
  if (STATIC) {
    if (!source.sampleId) return Promise.reject(new ApiError('static', 0))
    return data(`predict/${encodeURIComponent(source.sampleId)}.json`)
  }
  const form = new FormData()
  if (source.sampleId) form.append('sample_id', source.sampleId)
  else form.append('file', source.file)
  form.append('models', models.join(','))
  return request('/api/predict', { method: 'POST', body: form })
}
