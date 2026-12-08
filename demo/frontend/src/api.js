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

export const getHealth = () => request('/api/health')
export const getModels = () => request('/api/models')
export const getSamples = () => request('/api/samples')

/** source: { sampleId } hoặc { file }. models: mảng id. */
export function predict(source, models) {
  const form = new FormData()
  if (source.sampleId) form.append('sample_id', source.sampleId)
  else form.append('file', source.file)
  form.append('models', models.join(','))
  return request('/api/predict', { method: 'POST', body: form })
}
