// Full-page screenshots + region boxes for the explainer video (make_explainer.py).
//   static project page (STATIC_URL, English) and live demo (DEMO_URL, Vietnamese UI, four real models)
// Run:  node demo/video/capture_explainer.mjs                    -> demo/video/shots/explainer/*.png + shots.json
//       DEMO_LANG=en node demo/video/capture_explainer.mjs        -> demo/video/shots/explainer-en/ (English demo UI)
// Every box (page coordinates [x0, y0, x1, y1]) and every number in shots.json is read from the page,
// so zooms, highlights and captions point at what the real pages showed.
import { spawn } from 'node:child_process'
import { mkdirSync, writeFileSync, mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const HERE = dirname(fileURLToPath(import.meta.url))
const LANG = process.env.DEMO_LANG === 'en' ? 'en' : 'vi'
const OTHER = LANG === 'en' ? 'vi' : 'en'
const OUT = join(HERE, 'shots', LANG === 'en' ? 'explainer-en' : 'explainer')
// UI labels the capture clicks or measures, from demo/frontend/src/i18n.js
const T = {
  vi: { lang: 'Ngôn ngữ', models: 'Model hiển thị', baseline: 'So SCOPE với', stage: 'Tầng coarse-to-fine', pred: 'Dự đoán',
    fill: 'Tô mờ', compare: 'So sánh model', paper: 'Kết quả paper', samples: 'Ảnh mẫu', viewer: 'Khung xem',
    cmpCard: 'So sánh model', paperCard: 'Bảng I', paperCard2: 'Dice theo tập' },
  en: { lang: 'Language', models: 'Model shown', baseline: 'Compare SCOPE with', stage: 'Coarse-to-fine stage', pred: 'Prediction',
    fill: 'Fill', compare: 'Compare models', paper: 'Paper results', samples: 'Sample images', viewer: 'Viewer',
    cmpCard: 'Two models', paperCard: 'Table I', paperCard2: 'Dice by dataset' },
}
const L = T[LANG]
const LO = T[OTHER]
const UPLOAD = resolve(HERE, 'kvasir_test.png')
const APP = process.env.DEMO_URL || 'http://127.0.0.1:8000/'
const STATIC = process.env.STATIC_URL || 'http://127.0.0.1:8090/site/'
const CHROME = process.env.CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe'
const PORT = 9336
const W = 1920
const H = 1080
const DPR = 2 // shots at 2x pixel density so the video can zoom in without blur; boxes stay in CSS px
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

mkdirSync(OUT, { recursive: true })
const profile = mkdtempSync(join(tmpdir(), 'polyp-explainer-'))
const chrome = spawn(CHROME, ['--headless=new', `--remote-debugging-port=${PORT}`, `--user-data-dir=${profile}`,
  '--hide-scrollbars', `--force-device-scale-factor=${DPR}`, `--window-size=${W},${H}`, 'about:blank'], { stdio: 'ignore' })
let target
for (let i = 0; i < 50 && !target; i++) {
  await sleep(200)
  try { target = (await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json()).find((t) => t.type === 'page') } catch { /* not ready */ }
}
if (!target) throw new Error('Could not connect to headless Chrome')
const ws = new WebSocket(target.webSocketDebuggerUrl)
await new Promise((r) => ws.addEventListener('open', r, { once: true }))
let seq = 0
const pending = new Map()
ws.addEventListener('message', (event) => {
  const msg = JSON.parse(event.data)
  if (msg.id && pending.has(msg.id)) {
    const { resolve: ok, reject } = pending.get(msg.id)
    pending.delete(msg.id)
    msg.error ? reject(new Error(msg.error.message)) : ok(msg.result)
  }
})
const cdp = (method, params = {}) => new Promise((ok, reject) => {
  const id = ++seq
  pending.set(id, { resolve: ok, reject })
  ws.send(JSON.stringify({ id, method, params }))
})
const js = async (expression) => {
  const r = await cdp('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true })
  if (r.exceptionDetails) throw new Error(`${r.exceptionDetails.exception?.description || r.exceptionDetails.text}: ${expression.slice(0, 160)}`)
  return r.result.value
}
await cdp('Page.enable')
await cdp('Runtime.enable')
await cdp('DOM.enable')
await cdp('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: DPR, mobile: false })

// Boxes are page coordinates. viewers(): the dark image boxes in page order; for each, the bounding box
// of the dashed ground-truth outline and of the solid prediction outline drawn on top of the image.
const HELPERS = `window.__q = {
  box(el) { if (!el) return null; const b = el.getBoundingClientRect(); return [b.left + scrollX, b.top + scrollY, b.right + scrollX, b.bottom + scrollY].map(Math.round) },
  union(els) { const bs = els.filter(Boolean).map((e) => __q.box(e)); if (!bs.length) return null; return [Math.min(...bs.map((b) => b[0])), Math.min(...bs.map((b) => b[1])), Math.max(...bs.map((b) => b[2])), Math.max(...bs.map((b) => b[3]))] },
  text(sel, t) { return [...document.querySelectorAll(sel)].find((e) => e.innerText.trim() === t || e.innerText.trim().startsWith(t)) },
  head(t) { return [...document.querySelectorAll('h1, h2, h3')].find((e) => e.innerText.trim().startsWith(t)) },
  card(t) { const h = __q.head(t); return h && h.closest('.card') },
  thumb(id) { return [...document.querySelectorAll('button')].find((b) => b.querySelector('img')?.getAttribute('src')?.includes(id)) },
  group(label) { return document.querySelector('[role=radiogroup][aria-label="' + label + '"]') },
  viewers() {
    return [...document.querySelectorAll('img.object-contain')].map((img) => {
      const root = img.parentElement
      const shapes = [...root.querySelectorAll('svg path, svg polygon, svg polyline')]
      const dashed = shapes.filter((s) => (s.getAttribute('stroke-dasharray') || 'none') !== 'none')
      const gtD = new Set(dashed.map((s) => s.getAttribute('d')))
      return { box: __q.box(root), gt: __q.union(dashed), pred: __q.union(shapes.filter((s) => !gtD.has(s.getAttribute('d')))) }
    })
  },
}; true`

const meta = {}
async function shot(name, regions = {}, values = {}) {
  await sleep(600)
  await js('window.scrollTo(0, 0); true')
  await sleep(200)
  const size = await js('[document.documentElement.scrollWidth, document.documentElement.scrollHeight]')
  const r = await cdp('Page.captureScreenshot', { format: 'png', captureBeyondViewport: true,
    clip: { x: 0, y: 0, width: size[0], height: size[1], scale: 1 } })
  writeFileSync(join(OUT, `${name}.png`), Buffer.from(r.data, 'base64'))
  const boxes = {}
  for (const [k, expr] of Object.entries(regions)) boxes[k] = await js(`(() => { const v = (${expr}); return Array.isArray(v) && v.length && typeof v[0] !== 'number' ? v : v && v.nodeType ? __q.box(v) : v })()`)
  const vals = {}
  for (const [k, expr] of Object.entries(values)) vals[k] = await js(`(${expr})`)
  meta[name] = { size, dpr: DPR, boxes, values: vals, viewers: await js('__q.viewers()') }
  for (const [k, v] of Object.entries(boxes)) if (v == null) console.warn(`  ! ${name}: no box for ${k}`)
  console.log('shot', name, size.join('x'))
}
async function open(url, lang) {
  await cdp('Page.navigate', { url })
  await sleep(900)
  if (lang) {
    await js(`localStorage.setItem('polyp-demo-lang', '${lang}'); true`)
    await cdp('Page.navigate', { url })
    await sleep(900)
  }
  await js('document.fonts.ready.then(() => true)')
  await sleep(1200)
  await js(HELPERS)
}
async function waitIdle() {
  for (let i = 0; i < 150; i++) {
    await sleep(100)
    if (await js(`!document.querySelector('main .animate-spin, main .skeleton')`)) break
  }
  await sleep(400)
}
const click = (expr) => js(`(() => { const e = (${expr}); if (!e) throw new Error('not found'); e.click(); return true })()`)
const radio = (label, name) => click(`[...__q.group('${label}').querySelectorAll('[role=radio]')].find((b) => b.innerText.trim() === '${name}')`)
async function pick(id) {
  for (const tab of ['Unseen', 'Seen']) {
    if (await js(`!!__q.thumb('${id}')`)) break
    await click(`__q.text('[role=tab]', '${tab}')`)
    await sleep(300)
  }
  await click(`__q.thumb('${id}')`)
  await waitIdle()
}
const tilesExpr = `[...document.querySelectorAll('main .card')].slice(0, 4)`
const DEMO = {
  nav: `document.querySelector('nav')`,
  lang: `__q.group('${L.lang}')`,
  status: `document.querySelector('aside').lastElementChild`,
  tiles: `${tilesExpr}.map((c) => __q.box(c))`,
  tilesAll: `__q.union(${tilesExpr})`,
  picker: `__q.card('${L.samples}')`,
  drop: `document.querySelector('main .border-dashed')`,
  viewerCard: `__q.card('${L.viewer}') || __q.card('${L.cmpCard}')`,
  toggles: `__q.union([__q.text('main button', '${L.pred}'), __q.text('main button', '${L.fill}'), document.querySelector('main input[type=range]')])`,
  gtButton: `__q.text('main button', 'Ground truth')`,
  predButton: `__q.text('main button', '${L.pred}')`,
  fillButton: `__q.text('main button', '${L.fill}')`,
  models: `__q.group('${L.models}')`,
  baseline: `__q.group('${L.baseline}')`,
  slider: `__q.group('${L.stage}')`,
  stageChart: `__q.card('Coarse-to-fine:')`,
  paperChart: `__q.card('${L.paperCard}') || __q.card('${L.paperCard2}')`,
}
const tiles = `${tilesExpr}.map((c) => c.innerText.replace(/\\n+/g, ' | '))`

// ================================================================== static project page
await open(STATIC + '?shots=' + Date.now())
await click(`[...document.querySelectorAll('#examples [role=option]')][3]`)
await sleep(800)
await shot('s01_site', {
  hero: `document.querySelector('h1')`,
  findings: `document.querySelector('#findings')`,
  qcards: `__q.union([...document.querySelectorAll('#findings .card')].slice(0, 3))`,
  q1: `[...document.querySelectorAll('#findings .card')][0]`,
  q1Stats: `[...document.querySelectorAll('#findings .card')][0].querySelector('.grid')`,
  gap: `__q.card('Closing the gap')`,
  gapEncoder: `[...__q.card('Closing the gap').querySelectorAll('div')].filter((d) => d.innerText.startsWith('d') && d.innerText.includes('Encoder swap') && d.innerText.includes('+6.38')).sort((a, b) => a.innerText.length - b.innerText.length)[0]`,
  method: `document.querySelector('#method')`,
  pipeline: `document.querySelector('#method svg')`,
  tableCard: `__q.card('Table I')`,
  tableSvg: `__q.card('Table I').querySelector('svg')`,
  examples: `document.querySelector('#examples')`,
  thumbs: `document.querySelector('#examples [role=listbox]')`,
  explorerGrid: `__q.union([...document.querySelectorAll('#examples img.object-contain')].map((i) => i.parentElement))`,
  explorerChart: `document.querySelector('#examples') && [...document.querySelectorAll('#examples .card')].find((c) => c.innerText.includes('Coarse-to-fine'))`,
}, {
  teaser: `[...document.querySelectorAll('img.object-contain')].slice(0, 2).map((i) => i.parentElement.innerText.replace(/\\n+/g, ' '))`,
  explorer: `[...document.querySelectorAll('#examples img.object-contain')].map((i) => i.parentElement.innerText.replace(/\\n+/g, ' '))`,
})

// ================================================================== live demo (UI in LANG)
await open(APP, LANG)
await shot('d01_home', DEMO)

await pick('clinicdb_429')
await shot('d02_seen', DEMO, { tiles })
await click(`__q.text('main button', '${L.fill}')`)
await shot('d03_fill', DEMO, { tiles })
await click(`__q.text('main button', 'Ground truth')`)
await shot('d04_gt_off', DEMO, { tiles })
await click(`__q.text('main button', 'Ground truth')`)
await click(`__q.text('main button', '${L.fill}')`)

await pick('colondb_206')
for (const s of ['c0', 'c1', 'c2', 'c3']) {
  await click(`[...__q.group('${L.stage}').querySelectorAll('[role=radio]')].find((b) => b.innerText.trim().startsWith('${s}'))`)
  await shot(`d05_stage_${s}`, DEMO, { tiles, slider: `__q.group('${L.stage}').innerText.replace(/\\n+/g, ' | ')` })
}

await pick('colondb_356')
for (const [m, key] of [['PraNet', 'pranet'], ['Polyp-PVT', 'polyp-pvt'], ['PVT-PraNet', 'pvt-pranet'], ['SCOPE', 'scope']]) {
  await radio(L.models, m)
  await shot(`d06_small_${key}`, DEMO, { tiles, chart: `(__q.card('Coarse-to-fine:')?.innerText || '').replace(/\\n+/g, ' | ')` })
}

{
  const { root } = await cdp('DOM.getDocument', { depth: -1 })
  const { nodeId } = await cdp('DOM.querySelector', { nodeId: root.nodeId, selector: 'input[type=file]' })
  await cdp('DOM.setFileInputFiles', { nodeId, files: [UPLOAD] })
  // wait for the upload result itself (the polyp-area tile gets a % value), not just for the spinner
  for (let i = 0; i < 200; i++) {
    await sleep(100)
    if (await js(`/\\d%/.test(${tilesExpr}[2]?.innerText || '') && !document.querySelector('main .animate-spin')`)) break
  }
  await waitIdle()
  await shot('d07_upload', DEMO, { tiles })
}

await click(`__q.text('nav button', '${L.compare}')`)
await sleep(500)
await js(HELPERS)
await pick('etis_149')
for (const [m, key] of [['PraNet', 'pranet'], ['PVT-PraNet', 'pvt-pranet'], ['Polyp-PVT', 'polyp-pvt']]) {
  await radio(L.baseline, m)
  await shot(`d08_cmp_etis_${key}`, DEMO, { tiles })
}
await radio(L.baseline, 'PraNet')
await pick('cvc300_152')
await shot('d09_cmp_152_pranet', DEMO, { tiles })
await radio(L.baseline, 'PVT-PraNet')
await pick('colondb_379')
await shot('d10_cmp_379_pvt-pranet', DEMO, { tiles })

await click(`__q.text('nav button', '${L.paper}')`)
await sleep(800)
await shot('d11_paper', DEMO, { tiles })

await open(APP, OTHER)
await click(`__q.text('nav button', '${LO.compare}')`)
await sleep(500)
await js(HELPERS)
await pick('etis_149')
await shot(`d12_cmp_etis_${OTHER}`, DEMO, { tiles })
await open(APP, 'vi')

writeFileSync(join(OUT, 'shots.json'), JSON.stringify(meta, null, 1))
ws.close()
chrome.kill()
await sleep(500)
try { rmSync(profile, { recursive: true, force: true }) } catch { /* Chrome may still hold files */ }
console.log('done', Object.keys(meta).length, 'shots')
