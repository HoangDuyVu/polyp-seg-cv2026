// Records the walkthrough video frame by frame from the real pages (no screen recorder needed):
//   part 1 (~20 s): the static project page (npm run build:static, served at STATIC_URL)
//   part 2 (~2 min): the live demo with the four real checkpoints (server on :8000, torch engine)
// Every video frame is one Chrome screenshot taken after the scripted mouse/scroll step for that frame,
// so scrolling, hovers, clicks and inference results are what the pages really showed.
//
// Run:  node demo/video/capture_walkthrough.mjs [outDir]
// Out:  <outDir>/frames/*.jpg + timeline.json (per frame: image, cursor, caption; click frames; part starts)
// Then: python demo/video/make_walkthrough.py <outDir>
import { spawn } from 'node:child_process'
import { mkdirSync, writeFileSync, mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const HERE = dirname(fileURLToPath(import.meta.url))
const OUT = resolve(process.argv[2] || join(HERE, 'shots', 'walkthrough'))
const FRAMES = join(OUT, 'frames')
const UPLOAD = resolve(HERE, 'kvasir_test.png')
const APP = process.env.DEMO_URL || 'http://127.0.0.1:8000/'
const STATIC = process.env.STATIC_URL || 'http://127.0.0.1:8090/site/'
const CHROME = process.env.CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe'
const PORT = 9335
const W = 1920
const H = 1080
const FPS = 30
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

rmSync(FRAMES, { recursive: true, force: true })
mkdirSync(FRAMES, { recursive: true })
const profile = mkdtempSync(join(tmpdir(), 'polyp-walk-'))
const chrome = spawn(CHROME, ['--headless=new', `--remote-debugging-port=${PORT}`, `--user-data-dir=${profile}`,
  '--hide-scrollbars', '--force-device-scale-factor=1', `--window-size=${W},${H}`, 'about:blank'], { stdio: 'ignore' })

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
await cdp('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: false })

// ------------------------------------------------------------------ frame recorder
const timeline = { fps: FPS, width: W, height: H, frames: [], clicks: [], parts: [] }
let cursor = [W * 0.62, H * 0.55]
let caption = null
let last = null
let count = 0

async function snap() {
  const r = await cdp('Page.captureScreenshot', { format: 'jpeg', quality: 92 })
  last = `f${String(count++).padStart(5, '0')}.jpg`
  writeFileSync(join(FRAMES, last), Buffer.from(r.data, 'base64'))
  push()
}
const push = () => timeline.frames.push({ img: last, cur: cursor.map(Math.round), cap: caption })
const n = (sec) => Math.max(1, Math.round(sec * FPS))
// Pace of the current part: holds and cursor moves are stretched by these factors.
let HOLD = 1
let MOVE = 1
/** Still frames: one screenshot, repeated. */
async function hold(sec) { await snap(); for (let i = 1; i < n(sec * HOLD); i++) push() }
/** Live frames: a screenshot every frame (for anything that changes on its own). */
async function live(sec) { for (let i = 0; i < n(sec); i++) await snap() }
const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2)
const mouse = (type, x, y, extra = {}) => cdp('Input.dispatchMouseEvent', { type, x, y, button: 'left', clickCount: 1, ...extra })

async function moveTo(x, y, sec = 0.7) {
  const [x0, y0] = cursor
  const k = n(sec * MOVE)
  for (let i = 1; i <= k; i++) {
    const t = ease(i / k)
    cursor = [x0 + (x - x0) * t, y0 + (y - y0) * t]
    await mouse('mouseMoved', cursor[0], cursor[1], { button: 'none' })
    await snap()
  }
}
async function click() {
  await mouse('mousePressed', cursor[0], cursor[1])
  await mouse('mouseReleased', cursor[0], cursor[1])
  timeline.clicks.push(timeline.frames.length)
}
async function scrollTo(y, sec = 1.2) {
  const y0 = await js('scrollY')
  const max = await js('document.documentElement.scrollHeight - innerHeight')
  const y1 = Math.max(0, Math.min(max, y))
  const k = n(sec)
  for (let i = 1; i <= k; i++) {
    await js(`window.scrollTo(0, ${y0 + (y1 - y0) * ease(i / k)}); true`)
    await snap()
  }
}
/** Waits (no frames) until no spinner/skeleton is left, i.e. the real result is on the page. */
async function waitIdle(extra = 250) {
  for (let i = 0; i < 150; i++) {
    await sleep(100)
    if (await js(`!document.querySelector('main .animate-spin, main .skeleton')`)) break
  }
  await sleep(extra)
}

const HELPERS = `window.__q = {
  rect(el) { if (!el) return null; const b = el.getBoundingClientRect(); return [b.left, b.top, b.right, b.bottom] },
  text(sel, t) { return [...document.querySelectorAll(sel)].find((e) => e.innerText.trim() === t || e.innerText.trim().startsWith(t)) },
  card(title) { const h = [...document.querySelectorAll('h2, h3')].find((e) => e.innerText.trim().startsWith(title)); return h && h.closest('.card, section, figure') },
  thumb(id) { return [...document.querySelectorAll('button')].find((b) => b.querySelector('img')?.getAttribute('src')?.includes(id)) },
}; true`
const rect = async (expr) => {
  const r = await js(`__q.rect(${expr})`)
  if (!r) throw new Error(`element not found: ${expr}`)
  return r
}
const center = (r) => [(r[0] + r[2]) / 2, (r[1] + r[3]) / 2]
/** Page y that puts the element's top `offset` px below the top of the viewport. */
const topOf = async (expr, offset = 90) => (await rect(expr))[1] + (await js('scrollY')) - offset
async function clickOn(expr, sec = 0.7, dx = 0, dy = 0) {
  const [x, y] = center(await rect(expr))
  await moveTo(x + dx, y + dy, sec)
  await click()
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
  await js(HELPERS)
  await sleep(1200)
  await js(HELPERS)
}

// ================================================================== part 1: static project page (~20 s)
timeline.parts.push({ at: 0, name: 'Project page' })
await open(STATIC + '?walk=' + Date.now())
await mouse('mouseMoved', cursor[0], cursor[1], { button: 'none' })
caption = 'Project page: the results site linked from the paper'
await hold(2.6)

caption = 'Three questions, each answered with a controlled comparison'
await scrollTo(await topOf(`__q.card('Q1') || document.querySelector('#findings')`, 210), 1.4)
await hold(1.6)

caption = 'Closing the gap one step at a time: the encoder swap gives most of it'
await scrollTo(await topOf(`__q.card('Closing the gap')`, 70), 1.2)
await moveTo(1180, 400, 0.6)
await hold(1.4)

caption = 'One coarse-to-fine pipeline; we vary the encoder, the coarse head and the recipe'
await scrollTo(await topOf(`document.querySelector('#method')`, 0), 1.1)
await hold(1.4)

caption = 'Table I: Dice on five test sets'
await scrollTo(await topOf(`document.querySelector('#results')`, 0), 1.1)
const bars = await rect(`[...document.querySelectorAll('svg[aria-label]')].find((s) => s.getAttribute('aria-label').includes('Table I'))`)
await moveTo(bars[0] + (bars[2] - bars[0]) * 0.67, bars[1] + (bars[3] - bars[1]) * 0.55, 0.6)
await hold(1.4)

caption = 'Interactive examples: real predictions of PraNet, Polyp-PVT, PVT-PraNet and SCOPE'
await scrollTo(await topOf(`document.querySelector('#examples [role=listbox]')`, 20), 1.2)
await clickOn(`[...document.querySelectorAll('#examples [role=option]')][3]`, 0.6)
await sleep(300)
await hold(2.8)

// ================================================================== part 2: live demo (~2 min)
timeline.parts.push({ at: timeline.frames.length, name: 'Live demo' })
HOLD = 1.35
MOVE = 1.15
await open(APP, 'en')
cursor = [1500, 640]
await mouse('mouseMoved', cursor[0], cursor[1], { button: 'none' })
caption = 'Live demo: FastAPI + React, four real checkpoints on one RTX 5060'
await hold(1.6)
await moveTo(170, 760, 0.9)
await hold(2.2)

// --- a seen-domain case
caption = 'Pick a test image: each model runs on the GPU (two-scale test, 352/448)'
await clickOn(`__q.text('[role=tab]', 'Seen')`, 0.9)
await hold(0.5)
await clickOn(`__q.thumb('clinicdb_429')`, 0.8)
await waitIdle()
await hold(3.2)

caption = 'Overlay controls: prediction, ground truth and a filled mask'
await clickOn(`__q.text('main button', 'Fill')`, 0.8)
await hold(0.7)
{
  const r = await rect(`document.querySelector('main input[type=range]')`)
  const yMid = (r[1] + r[3]) / 2
  const xAt = (v) => r[0] + 8 + (r[2] - r[0] - 16) * (v / 0.8)
  await moveTo(xAt(0.25), yMid, 0.6)
  await mouse('mousePressed', cursor[0], cursor[1])
  for (let i = 1; i <= n(1.0); i++) {
    cursor = [xAt(0.25 + 0.3 * ease(i / n(1.0))), yMid]
    await mouse('mouseMoved', cursor[0], cursor[1])
    await snap()
  }
  await mouse('mouseReleased', cursor[0], cursor[1])
}
await hold(1.6)
caption = 'Hide the ground truth to look at the prediction alone'
await clickOn(`__q.text('main button', 'Ground truth')`, 0.8)
await hold(1.8)
await clickOn(`__q.text('main button', 'Ground truth')`, 0.4)
await hold(1.2)

// --- stages c0..c3
caption = 'Step through the coarse map c0 and the three reverse-attention outputs'
for (const s of ['c0', 'c1', 'c2', 'c3']) {
  await clickOn(`[...document.querySelectorAll('[role=radiogroup][aria-label="Coarse-to-fine stage"] [role=radio]')].find((b) => b.innerText.trim().startsWith('${s}'))`, 0.6)
  await hold(1.5)
}

// --- a tiny polyp on an unseen set, four models
caption = 'A tiny polyp on an unseen dataset: switch between the four models'
await clickOn(`__q.text('[role=tab]', 'Unseen')`, 0.9)
await hold(0.4)
await clickOn(`__q.thumb('colondb_356')`, 0.7)
await waitIdle()
await hold(1.6)
for (const m of ['PraNet', 'Polyp-PVT', 'PVT-PraNet', 'SCOPE']) {
  await clickOn(`[...document.querySelectorAll('[role=radiogroup][aria-label="Model shown"] [role=radio]')].find((b) => b.innerText.trim() === '${m}')`, 0.6)
  await hold(1.7)
}

// --- Dice by stage chart
caption = 'Dice of every stage for each model (Polyp-PVT has only a final output)'
await scrollTo(await topOf(`__q.card('Coarse-to-fine: Dice')`, 120), 1.2)
{
  const svg = await rect(`__q.card('Coarse-to-fine: Dice').querySelector('svg')`)
  await moveTo(svg[0] + 40, svg[1] + (svg[3] - svg[1]) * 0.45, 0.8)
  await hold(1.4)
  await moveTo(svg[0] + (svg[2] - svg[0] - 80) * 0.333 + 36, svg[1] + (svg[3] - svg[1]) * 0.45, 0.7)
  await hold(1.6)
}

// --- upload
caption = 'Upload your own image (no ground truth, so no Dice is shown)'
await scrollTo(0, 1.0)
{
  const drop = await rect(`document.querySelector('main .border-dashed')`)
  await moveTo(...center(drop), 0.9)
  await hold(0.4)
  // A real click would open the OS file dialog; show the click, then hand the file to the input
  // the way a file chosen in that dialog arrives.
  timeline.clicks.push(timeline.frames.length)
  const { root } = await cdp('DOM.getDocument', { depth: -1 })
  const { nodeId } = await cdp('DOM.querySelector', { nodeId: root.nodeId, selector: 'input[type=file]' })
  await cdp('DOM.setFileInputFiles', { nodeId, files: [UPLOAD] })
  await live(0.4)
  await waitIdle()
  await moveTo(900, 560, 0.8)
  await hold(3.2)
}

// --- compare screen
caption = 'Compare models: SCOPE next to a baseline on the same image'
await clickOn(`__q.text('nav button', 'Compare models')`, 0.9)
await waitIdle()
await hold(0.6)
await clickOn(`__q.thumb('etis_149')`, 0.9)
await waitIdle()
await hold(3.0)

caption = 'Choose the baseline: PVT-PraNet differs from SCOPE only in the coarse head'
await clickOn(`[...document.querySelectorAll('[role=radiogroup][aria-label="Compare SCOPE with"] [role=radio]')].find((b) => b.innerText.trim() === 'PVT-PraNet')`, 0.8)
await hold(2.6)
caption = 'Polyp-PVT: a different decoder on the same encoder'
await clickOn(`[...document.querySelectorAll('[role=radiogroup][aria-label="Compare SCOPE with"] [role=radio]')].find((b) => b.innerText.trim() === 'Polyp-PVT')`, 0.7)
await hold(2.6)

caption = 'Not every image goes our way: here PraNet beats SCOPE'
await clickOn(`[...document.querySelectorAll('[role=radiogroup][aria-label="Compare SCOPE with"] [role=radio]')].find((b) => b.innerText.trim() === 'PraNet')`, 0.7)
await hold(0.4)
await clickOn(`__q.thumb('cvc300_152')`, 0.8)
await waitIdle()
await hold(3.0)
caption = 'And here SCOPE misses a small polyp that PVT-PraNet finds'
await clickOn(`[...document.querySelectorAll('[role=radiogroup][aria-label="Compare SCOPE with"] [role=radio]')].find((b) => b.innerText.trim() === 'PVT-PraNet')`, 0.7)
await clickOn(`__q.thumb('colondb_379')`, 0.8)
await waitIdle()
await hold(3.2)

caption = 'Per-image Dice varies a lot; the paper reports full test-set averages'
await scrollTo(await topOf(`__q.card('Coarse-to-fine: Dice')`, 140), 1.1)
await hold(2.6)

// --- paper results
caption = 'Paper results: Table I over the 798 test images'
await scrollTo(0, 0.8)
await clickOn(`__q.text('nav button', 'Paper results')`, 0.9)
await sleep(600)
await hold(0.6)
{
  const svg = await rect(`[...document.querySelectorAll('svg[aria-label]')].find((s) => s.getAttribute('aria-label').includes('Table I'))`)
  const at = (g) => svg[0] + 36 + (svg[2] - svg[0] - 44) * ((g + 0.5) / 6)
  await moveTo(at(3), svg[1] + (svg[3] - svg[1]) * 0.5, 0.9)
  await hold(1.8)
  await moveTo(at(4), svg[1] + (svg[3] - svg[1]) * 0.5, 0.6)
  await hold(1.8)
  await moveTo(at(5), svg[1] + (svg[3] - svg[1]) * 0.5, 0.6)
  await hold(2.2)
}
caption = 'The interface is bilingual: Vietnamese and English'
await clickOn(`[...document.querySelectorAll('[role=radiogroup] [role=radio]')].find((b) => b.innerText.trim().toLowerCase() === 'vi')`, 1.0)
await sleep(400)
await hold(2.6)
await clickOn(`[...document.querySelectorAll('[role=radiogroup] [role=radio]')].find((b) => b.innerText.trim().toLowerCase() === 'en')`, 0.5)
await sleep(400)
await hold(1.6)
caption = null
await hold(1.0)

writeFileSync(join(OUT, 'timeline.json'), JSON.stringify(timeline))
ws.close()
chrome.kill()
await sleep(500)
try { rmSync(profile, { recursive: true, force: true }) } catch { /* Chrome may still hold files */ }
const sec = timeline.frames.length / FPS
console.log(`done: ${timeline.frames.length} frames (${sec.toFixed(1)} s), ${count} screenshots, parts at`,
  timeline.parts.map((p) => (p.at / FPS).toFixed(1)).join(' / '))
