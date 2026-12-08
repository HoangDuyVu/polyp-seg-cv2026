import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { getHealth, getModels, getSamples, predict } from './api.js'
import { STAGES } from './colors.js'
import Sidebar from './components/Sidebar.jsx'
import MockBanner from './components/MockBanner.jsx'
import Toasts from './components/Toast.jsx'
import SegmentScreen from './screens/SegmentScreen.jsx'
import CompareScreen from './screens/CompareScreen.jsx'
import PaperScreen from './screens/PaperScreen.jsx'
import { errorText, sampleNote, useI18n } from './i18n.js'

const POLL_MS = 5000
const UPLOAD_MAX_MB = 10

export default function App() {
  const { t, lang } = useI18n()
  const [screen, setScreen] = useState('segment')
  const [health, setHealth] = useState(null)
  const [connection, setConnection] = useState('ok')
  const [models, setModels] = useState([])
  const [samples, setSamples] = useState([])
  // view: kết quả đang hiển thị. Chỉ thay khi predict thành công (lỗi thì giữ kết quả cũ).
  const [view, setView] = useState(null)
  const [pending, setPending] = useState(null)
  const [toasts, setToasts] = useState([])
  const [model, setModel] = useState('scope')
  const [stage, setStage] = useState('c3')
  const [layers, setLayers] = useState({ pred: true, gt: true, fill: true })
  const [opacity, setOpacity] = useState(0.25)
  const cache = useRef(new Map())
  const requestId = useRef(0)
  const uploadUrl = useRef(null)

  const toast = useCallback((message, title) => {
    setToasts((list) => [...list.slice(-3), { id: Date.now() + Math.random(), message, title }])
  }, [])
  const closeToast = useCallback((id) => setToasts((list) => list.filter((t) => t.id !== id)), [])

  // Trạng thái server: hỏi định kỳ; lỗi mạng -> "Mất kết nối".
  useEffect(() => {
    let alive = true
    const poll = async () => {
      try {
        const [h, m] = await Promise.all([getHealth(), getModels()])
        if (!alive) return
        setHealth(h)
        setModels(m)
        setConnection('ok')
      } catch {
        if (alive) setConnection('lost')
      }
    }
    poll()
    const timer = setInterval(poll, POLL_MS)
    return () => { alive = false; clearInterval(timer) }
  }, [])

  useEffect(() => {
    if (samples.length || connection === 'lost') return
    getSamples().then(setSamples).catch((e) => toast(errorText(e, lang, UPLOAD_MAX_MB), t('toast.samplesFailed')))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [connection, samples.length, toast])

  const readyIds = useMemo(() => models.filter((m) => m.available).map((m) => m.id), [models])

  const show = useCallback((next) => {
    setView(next)
    const ids = next.result.results.map((r) => r.model)
    setModel((current) => (ids.includes(current) ? current : ids[0]))
  }, [])

  const run = useCallback(async (source, pendingInfo, onSuccess, onFail) => {
    if (!readyIds.length) {
      toast(connection === 'lost' ? t('err.network') : t('err.noModel'))
      onFail?.()
      return
    }
    const id = ++requestId.current
    setPending(pendingInfo)
    try {
      const result = await predict(source, readyIds)
      if (id === requestId.current) onSuccess(result, readyIds)
      else onFail?.()
    } catch (error) {
      if (id === requestId.current) toast(errorText(error, lang, UPLOAD_MAX_MB), error.status === 503 ? t('toast.modelFailed') : t('toast.error'))
      onFail?.()
    } finally {
      if (id === requestId.current) setPending(null)
    }
  }, [readyIds, connection, toast, t, lang])

  const pickSample = useCallback((sample) => {
    const key = `${sample.id}|${readyIds.join(',')}`
    const image = { url: sample.image_url, width: sample.width, height: sample.height, alt: sampleNote(sample, lang) }
    if (cache.current.has(key)) {
      requestId.current++
      setPending(null)
      show({ kind: 'sample', sample, image, result: cache.current.get(key) })
      return
    }
    run({ sampleId: sample.id }, { sampleId: sample.id }, (result, ids) => {
      cache.current.set(`${sample.id}|${ids.join(',')}`, result)
      show({ kind: 'sample', sample, image, result })
    })
  }, [readyIds, run, show, lang])

  const uploadFile = useCallback((file) => {
    if (file.size > UPLOAD_MAX_MB * 1024 * 1024) {
      toast(t('err.tooLarge', { mb: UPLOAD_MAX_MB }))
      return
    }
    const url = URL.createObjectURL(file)
    run({ file }, { upload: true }, (result) => {
      if (uploadUrl.current) URL.revokeObjectURL(uploadUrl.current)
      uploadUrl.current = url
      const image = { url, width: result.image.width, height: result.image.height, alt: file.name }
      show({ kind: 'upload', fileName: file.name, image, result })
    }, () => URL.revokeObjectURL(url))
  }, [run, show, toast, t])

  // Phím ← → đổi tầng (trừ khi đang ở ô nhập liệu).
  useEffect(() => {
    const onKey = (event) => {
      if (screen === 'paper' || event.altKey || event.ctrlKey || event.metaKey) return
      const tag = event.target?.tagName
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || event.target?.isContentEditable) return
      const step = event.key === 'ArrowRight' ? 1 : event.key === 'ArrowLeft' ? -1 : 0
      if (!step) return
      event.preventDefault()
      setStage((s) => STAGES[Math.min(STAGES.length - 1, Math.max(0, STAGES.indexOf(s) + step))])
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [screen])

  const shared = {
    models, samples, view, pending, model, setModel, stage, setStage, layers, setLayers, opacity, setOpacity,
    pickSample, uploadFile, uploadMaxMb: UPLOAD_MAX_MB, goPaper: () => setScreen('paper'),
  }

  return (
    <div className="min-h-screen">
      <Sidebar screen={screen} onScreen={setScreen} health={health} connection={connection} models={models} />
      <main className="space-y-5 p-4 md:p-6 lg:ml-[240px]">
        {health?.engine === 'mock' && <MockBanner />}
        {screen === 'segment' && <SegmentScreen {...shared} />}
        {screen === 'compare' && <CompareScreen {...shared} />}
        {screen === 'paper' && <PaperScreen />}
      </main>
      <Toasts toasts={toasts} onClose={closeToast} />
    </div>
  )
}
