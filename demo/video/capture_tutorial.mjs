// Chụp từng bước "cách dùng ứng dụng" (giao diện tiếng Anh) bằng sự kiện chuột thật qua DevTools Protocol.
// Chạy: node demo/video/capture_tutorial.mjs  (server demo đang chạy ở :8000 với engine torch)
// Ra: demo/video/shots/tutorial/*.png (ảnh khung nhìn 1920x1080) + steps.json (vị trí con trỏ, vùng cần chú thích)
import { spawn } from 'node:child_process'
import { mkdirSync, writeFileSync, mkdtempSync, rmSync, existsSync, readFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const HERE = dirname(fileURLToPath(import.meta.url))
const OUT = join(HERE, 'shots', 'tutorial')
const UPLOAD = resolve(HERE, 'kvasir_test.png')
const APP = process.env.DEMO_URL || 'http://127.0.0.1:8000/'
const CHROME = process.env.CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe'
const PORT = 9334
const W = 1920
const H = 1080
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

mkdirSync(OUT, { recursive: true })
const profile = mkdtempSync(join(tmpdir(), 'polyp-tutorial-'))
const chrome = spawn(CHROME, ['--headless=new', `--remote-debugging-port=${PORT}`, `--user-data-dir=${profile}`,
  '--hide-scrollbars', '--force-device-scale-factor=1', `--window-size=${W},${H}`, 'about:blank'], { stdio: 'ignore' })

let target
for (let i = 0; i < 50 && !target; i++) {
  await sleep(200)
  try { target = (await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json()).find((t) => t.type === 'page') } catch { /* chưa sẵn sàng */ }
}
if (!target) throw new Error('Không kết nối được Chrome headless')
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
  if (r.exceptionDetails) throw new Error(`${r.exceptionDetails.exception?.description || r.exceptionDetails.text}\n${expression.slice(0, 160)}`)
  return r.result.value
}

await cdp('Page.enable')
await cdp('DOM.enable')
await cdp('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: false })

// Hàm tìm phần tử trong trang. Toạ độ trả theo khung nhìn (viewport).
const HELPERS = `
window.__q = {
  rect(el) { if (!el) return null; const b = el.getBoundingClientRect(); return [Math.round(b.left), Math.round(b.top), Math.round(b.right), Math.round(b.bottom)] },
  byText(sel, text) { return [...document.querySelectorAll(sel)].find((e) => e.innerText.trim() === text) },
  card(title) { const h = [...document.querySelectorAll('main h2')].find((e) => e.innerText.trim().startsWith(title)); return h && h.closest('.card') },
  thumb(id) { return [...document.querySelectorAll('button')].find((b) => b.querySelector('img')?.getAttribute('src')?.includes('/' + id + '/')) },
  viewerBox(i = 0) { return [...document.querySelectorAll('main .rounded-xl.bg-\\\\[\\\\#11151f\\\\]')][i] },
  tiles() { return [...document.querySelectorAll('main > div:first-of-type > .card, main > div > .card')].slice(0, 4) },
};
true`

async function open() {
  await cdp('Page.navigate', { url: APP })
  await sleep(700)
  await js(`localStorage.setItem('polyp-demo-lang', 'en'); true`)
  await cdp('Page.navigate', { url: APP })
  await sleep(1500)
  await js(`document.fonts.ready.then(() => true)`)
  await js(HELPERS)
}

const center = (r) => [Math.round((r[0] + r[2]) / 2), Math.round((r[1] + r[3]) / 2)]
const mouse = (type, x, y, extra = {}) => cdp('Input.dispatchMouseEvent', { type, x, y, button: 'left', clickCount: 1, ...extra })
async function move(x, y) { await mouse('mouseMoved', x, y, { button: 'none' }); await sleep(250) }
async function click(x, y) { await move(x, y); await mouse('mousePressed', x, y); await mouse('mouseReleased', x, y); await sleep(500) }
const rectOf = (expr) => js(`__q.rect(${expr})`)

const steps = {}
let cursor = [1500, 700]
async function shot(name, info = {}) {
  await sleep(450)
  const r = await cdp('Page.captureScreenshot', { format: 'png' })
  writeFileSync(join(OUT, `${name}.png`), Buffer.from(r.data, 'base64'))
  // tile text lets make_tutorial.py quote the numbers this run actually showed (timings vary per run)
  const tileText = await js(`__q.tiles().map(t => t.innerText.replace(/\\s+/g, ' ').trim())`)
  steps[name] = { cursor, tileText, ...info }
  console.log('shot', name)
}
async function clickEl(expr) {
  const r = await rectOf(expr)
  if (!r) throw new Error(`không thấy phần tử: ${expr}`)
  cursor = center(r)
  await click(...cursor)
  return r
}
async function waitIdle() {
  for (let i = 0; i < 80; i++) {
    await sleep(200)
    if (await js(`!document.querySelector('main .animate-spin')`)) break
  }
  await sleep(300)
}

await open()
await move(1500, 700)
const layout = {
  nav: await rectOf(`document.querySelector('nav')`),
  lang: await rectOf(`document.querySelector('[role=radiogroup][aria-label="Language"]')`),
  status: await rectOf(`document.querySelector('aside').lastElementChild`),
  picker: await rectOf(`__q.card('Sample images')`),
  drop: await rectOf(`__q.byText('label', 'Drag and drop, or click to upload\\nJPEG, PNG, BMP · up to 10 MB · no ground truth') || document.querySelector('label.border-dashed')`),
  viewer: await rectOf(`__q.card('Viewer')`),
  tiles: await js(`__q.tiles().map(__q.rect)`),
}
await shot('t01_home', { layout })

// Bước 2: kéo ảnh vào ô tải lên (trạng thái kéo-thả), model chạy, ra kết quả
await js(`(() => { const l = document.querySelector('label.border-dashed'); l.dispatchEvent(new DragEvent('dragover', { bubbles: true, cancelable: true })); return true })()`)
cursor = center(layout.drop)
await move(...cursor)
await shot('t02_drag', { layout })
await js(`window.__realFetch = window.__realFetch || window.fetch; window.fetch = async (...a) => { if (String(a[0]).includes('/api/predict')) await new Promise((r) => setTimeout(r, 3500)); return window.__realFetch(...a) }; true`)
await js(`(() => { document.querySelector('label.border-dashed').dispatchEvent(new DragEvent('dragleave', { bubbles: true })); return true })()`)
const { root } = await cdp('DOM.getDocument', { depth: -1 })
const { nodeId } = await cdp('DOM.querySelector', { nodeId: root.nodeId, selector: 'input[type=file]' })
await cdp('DOM.setFileInputFiles', { nodeId, files: [UPLOAD] })
await sleep(900)
await shot('t03_loading', { layout })
await waitIdle()
await js(`window.fetch = window.__realFetch; true`)
await shot('t04_result', {
  layout,
  image: await rectOf(`__q.viewerBox()`),
  toolbar: await rectOf(`__q.card('Viewer').querySelector('.flex.flex-wrap.items-center')`),
  legend: await rectOf(`[...__q.card('Viewer').children].find((e) => e.innerText.includes('Prediction (solid)'))`),
})

// Bước 4: lớp tô màu và độ đậm
await clickEl(`__q.byText('button', 'Fill')`)
await shot('t05_fill_off')
await clickEl(`__q.byText('button', 'Fill')`)
const range = await rectOf(`document.querySelector('input[type=range]')`)
// kéo thanh độ đậm từ 25% lên 60% (min 0, max 0.8)
const xAt = (v) => Math.round(range[0] + 8 + (range[2] - range[0] - 16) * (v / 0.8))
const yMid = Math.round((range[1] + range[3]) / 2)
cursor = [xAt(0.25), yMid]
await move(...cursor)
await mouse('mousePressed', ...cursor)
for (const v of [0.35, 0.45, 0.55, 0.6]) { await mouse('mouseMoved', xAt(v), yMid); await sleep(60) }
await mouse('mouseReleased', xAt(0.6), yMid)
const dragFrom = cursor
cursor = [xAt(0.6), yMid]
await shot('t06_opacity', { dragFrom, range })

// Bước 5: đổi model
await clickEl(`__q.byText('[role=radio]', 'PraNet')`)
await shot('t07_pranet')
await clickEl(`__q.byText('[role=radio]', 'SCOPE')`)
await shot('t08_scope')

// Bước 6: các tầng c0..c3
const slider = await rectOf(`document.querySelector('[role=radiogroup][aria-label="Coarse-to-fine stage"]')`)
for (const s of ['c0', 'c1', 'c2', 'c3']) {
  await clickEl(`[...document.querySelectorAll('[role=radiogroup][aria-label="Coarse-to-fine stage"] [role=radio]')].find((b) => b.innerText.trim().startsWith('${s}'))`)
  await shot(`t09_stage_${s}`, { slider })
}

// Bước 7: ảnh mẫu có ground truth
await clickEl(`__q.thumb('etis_149')`)
await waitIdle()
await shot('t10_sample', { image: await rectOf(`__q.viewerBox()`), tiles: await js(`__q.tiles().map(__q.rect)`) })
await clickEl(`__q.byText('button', 'Ground truth')`)
await shot('t11_gt_off')
await clickEl(`__q.byText('button', 'Ground truth')`)
await shot('t12_gt_on')

// Bước 8: biểu đồ Dice theo tầng (cuộn xuống, rê chuột lên c0)
await js(`window.scrollTo(0, document.documentElement.scrollHeight); true`)
await sleep(500)
await move(1500, 700)
const chart = await rectOf(`__q.card('Coarse-to-fine: Dice by stage')`)
const svg = await rectOf(`__q.card('Coarse-to-fine: Dice by stage').querySelector('svg')`)
cursor = [Math.round(svg[0] + (svg[2] - svg[0]) * (36 / 600)), Math.round(svg[1] + (svg[3] - svg[1]) * 0.45)]
await shot('t13_chart', { chart, cursor: [1500, 700] })
await move(...cursor)
await shot('t14_chart_hover', { chart })

// Bước 9: màn So sánh
await js(`window.scrollTo(0, 0); true`)
await sleep(400)
await move(1500, 600)
const navCompare = await clickEl(`__q.byText('nav button', 'Compare models')`)
await shot('t15_compare', { navCompare, tiles: await js(`__q.tiles().map(__q.rect)`), viewer: await rectOf(`__q.card('Both models')`) })

// Bước 10: Bảng I
const navPaper = await clickEl(`__q.byText('nav button', 'Paper results')`)
await shot('t16_paper', { navPaper, tiles: await js(`__q.tiles().map(__q.rect)`) })
const bars = await rectOf(`__q.card('Table I').querySelector('svg')`)
cursor = [Math.round(bars[0] + (bars[2] - bars[0]) * ((36 + (1100 - 44) / 6 * 4.5) / 1100)), Math.round(bars[1] + (bars[3] - bars[1]) * 0.55)]
await move(...cursor)
await shot('t17_paper_hover', { bars })

// Bước 11: đổi ngôn ngữ
const vi = await clickEl(`[...document.querySelectorAll('[role=radiogroup][aria-label="Language"] [role=radio]')][0]`)
await shot('t18_vi', { lang: vi })
await clickEl(`[...document.querySelectorAll('[role=radiogroup] [role=radio]')].find((b) => b.innerText.trim().toLowerCase() === 'en')`)
await shot('t19_en')

// Bước 12: thử thêm nhiều ảnh test (chọn ngẫu nhiên bởi pick_extra.py). Ghi viền c3 app trả về để
// make_tutorial.py đo Dice với mask của bộ dữ liệu (ảnh tải lên thì app không có ground truth).
const EXTRA = join(OUT, 'extra')
if (existsSync(join(EXTRA, 'extra.json'))) {
  const extra = JSON.parse(readFileSync(join(EXTRA, 'extra.json'), 'utf8'))
  await move(600, 500)
  const navSeg = await clickEl(`__q.byText('nav button', 'Segmentation')`)
  await js(`window.scrollTo(0, 0); true`)
  await sleep(400)
  await shot('t20_seg', { navSeg })
  await js(`window.__realFetch = window.__realFetch || window.fetch; window.fetch = async (...a) => {
    const r = await window.__realFetch(...a)
    if (String(a[0]).includes('/api/predict')) window.__last = await r.clone().json()
    return r }; true`)
  const { root: root2 } = await cdp('DOM.getDocument', { depth: -1 })
  const { nodeId: input2 } = await cdp('DOM.querySelector', { nodeId: root2.nodeId, selector: 'input[type=file]' })
  for (const [i, item] of extra.entries()) {
    await js(`window.__last = null; true`)
    cursor = center(layout.drop)
    await cdp('DOM.setFileInputFiles', { nodeId: input2, files: [join(EXTRA, item.file)] })
    await sleep(600)
    await waitIdle()
    for (let k = 0; k < 50 && !(await js(`!!window.__last`)); k++) await sleep(200)
    const last = await js(`window.__last`)
    const scope = last.results.find((r) => r.model === 'scope')
    await shot(`t21_extra_${String(i + 1).padStart(2, '0')}`, {
      item, image: await rectOf(`__q.viewerBox()`), size: [last.image.width, last.image.height],
      contours: scope.stages[scope.final_stage].contours,
    })
  }
  await js(`window.fetch = window.__realFetch; true`)
}

writeFileSync(join(OUT, 'steps.json'), JSON.stringify(steps, null, 2))
ws.close()
chrome.kill()
await sleep(500)
try { rmSync(profile, { recursive: true, force: true }) } catch { /* bỏ qua */ }
console.log('done', Object.keys(steps).length, 'shots')
