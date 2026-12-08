// Chụp giao diện demo thật (server đang chạy ở :8000) để dựng video.
// Chạy: node demo/video/capture.mjs   -> demo/video/shots/*.png + shots.json (toạ độ các vùng)
// Dùng Chrome headless + DevTools Protocol qua WebSocket có sẵn của Node, không cần thư viện.
import { spawn } from 'node:child_process'
import { mkdirSync, writeFileSync, mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'

const HERE = dirname(fileURLToPath(import.meta.url))
const OUT = join(HERE, 'shots')
const APP = process.env.DEMO_URL || 'http://127.0.0.1:8000/'
const CHROME = process.env.CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe'
const PORT = 9333
const W = 1920
const H = 1080
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

mkdirSync(OUT, { recursive: true })
const profile = mkdtempSync(join(tmpdir(), 'polyp-capture-'))
const chrome = spawn(CHROME, ['--headless=new', `--remote-debugging-port=${PORT}`, `--user-data-dir=${profile}`,
  '--hide-scrollbars', '--force-device-scale-factor=1', `--window-size=${W},${H}`, 'about:blank'], { stdio: 'ignore' })

let target
for (let i = 0; i < 50 && !target; i++) {
  await sleep(200)
  try {
    const list = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json()
    target = list.find((t) => t.type === 'page')
  } catch { /* chrome chưa sẵn sàng */ }
}
if (!target) throw new Error('Không kết nối được Chrome headless')

const ws = new WebSocket(target.webSocketDebuggerUrl)
await new Promise((r) => ws.addEventListener('open', r, { once: true }))
let seq = 0
const pending = new Map()
ws.addEventListener('message', (event) => {
  const msg = JSON.parse(event.data)
  if (msg.id && pending.has(msg.id)) {
    const { resolve, reject } = pending.get(msg.id)
    pending.delete(msg.id)
    msg.error ? reject(new Error(msg.error.message)) : resolve(msg.result)
  }
})
const cdp = (method, params = {}) => new Promise((resolve, reject) => {
  const id = ++seq
  pending.set(id, { resolve, reject })
  ws.send(JSON.stringify({ id, method, params }))
})
const js = async (expression) => {
  const r = await cdp('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true })
  if (r.exceptionDetails) throw new Error(`${r.exceptionDetails.text}: ${expression.slice(0, 120)}`)
  return r.result.value
}

await cdp('Page.enable')
await cdp('Runtime.enable')
await cdp('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: false })

async function open(lang = 'vi') {
  await cdp('Page.navigate', { url: APP })
  await sleep(800)
  await js(`localStorage.setItem('polyp-demo-lang', '${lang}'); true`)
  await cdp('Page.navigate', { url: APP })
  await sleep(1500)
  await js(`document.fonts.ready.then(() => true)`)
}

// Toạ độ (theo trang) của các vùng cần zoom trong video.
const REGIONS = `(() => {
  const r = (el) => { if (!el) return null; const b = el.getBoundingClientRect(); return [Math.round(b.left + scrollX), Math.round(b.top + scrollY), Math.round(b.width), Math.round(b.height)] }
  const cards = [...document.querySelectorAll('main .card, main section.card')]
  const byTitle = (text) => cards.find((c) => c.querySelector('h2')?.innerText.includes(text))
  return {
    page: [0, 0, document.documentElement.scrollWidth, document.documentElement.scrollHeight],
    sidebar: r(document.querySelector('aside')),
    tiles: (() => { const t = [...document.querySelectorAll('main > div:first-of-type > .card, main > div > .card')].slice(0, 4).map(r); return t })(),
    viewer: r(byTitle('Khung xem') || byTitle('So sánh model') || byTitle('Viewer') || byTitle('Both models')),
    picker: r(byTitle('Ảnh mẫu') || byTitle('Sample images')),
    slider: r(document.querySelector('[role=radiogroup][aria-label^="Tầng"], [role=radiogroup][aria-label^="Coarse"]')),
    stageChart: r(byTitle('Coarse-to-fine')),
    paperCard: r(byTitle('Bảng I') || byTitle('Dice theo tập') || byTitle('Table I')),
    tableCard: r(byTitle('Bảng số') || byTitle('Numbers')),
  }
})()`

const meta = {}
async function shot(name) {
  await sleep(500)
  const size = await js(`[document.documentElement.scrollWidth, document.documentElement.scrollHeight]`)
  const r = await cdp('Page.captureScreenshot', { format: 'png', captureBeyondViewport: true,
    clip: { x: 0, y: 0, width: size[0], height: size[1], scale: 1 } })
  writeFileSync(join(OUT, `${name}.png`), Buffer.from(r.data, 'base64'))
  meta[name] = await js(REGIONS)
  console.log('shot', name, size.join('x'))
}

const clickNav = (i) => js(`document.querySelectorAll('nav button')[${i}].click(); true`)
const pick = async (id) => {
  await js(`(() => { const b = [...document.querySelectorAll('button[title]')].find((x) => x.querySelector('img')?.getAttribute('src')?.includes('/${id}/')); if (!b) throw new Error('no sample ${id}'); b.click(); return true })()`)
  for (let i = 0; i < 60; i++) {
    await sleep(250)
    if (await js(`!document.querySelector('.animate-spin')`)) break
  }
  await sleep(400)
}
const tab = (key) => js(`[...document.querySelectorAll('[role=tab]')].find((b) => b.innerText.toLowerCase().includes('${key}')).click(); true`)
const stage = (s) => js(`[...document.querySelectorAll('[role=radio]')].find((b) => b.innerText.trim().startsWith('${s}')).click(); true`)
const model = (name) => js(`[...document.querySelectorAll('[role=radiogroup][aria-label] [role=radio]')].find((b) => b.innerText.trim() === '${name}').click(); true`)

await open('vi')
await shot('01_home')

// Ca seen điển hình
await tab('seen'); await pick('clinicdb_429'); await shot('02_seen_scope')
// Polyp rất nhỏ: SCOPE rồi PraNet
await tab('unseen'); await pick('colondb_356'); await shot('03_small_scope')
await model('PraNet'); await shot('04_small_pranet'); await model('SCOPE')

// So sánh: ETIS, PraNet tốt hơn, SCOPE sai
await clickNav(1)
await pick('etis_149'); await shot('05_cmp_etis')
await pick('cvc300_152'); await shot('06_cmp_pranet_better')
await pick('colondb_379'); await shot('07_cmp_scope_fails')

// Tầng c0..c3 trên một ca có thay đổi rõ
await clickNav(0)
await pick('colondb_206')
for (const s of ['c0', 'c1', 'c2', 'c3']) { await stage(s); await shot(`08_stage_${s}`) }

// Kết quả paper
await clickNav(2); await shot('09_paper')

// Bản tiếng Anh
await open('en'); await pick('etis_149'); await clickNav(1); await shot('10_cmp_etis_en')
await open('vi')

writeFileSync(join(OUT, 'shots.json'), JSON.stringify(meta, null, 2))
ws.close()
chrome.kill()
await sleep(500)
try { rmSync(profile, { recursive: true, force: true }) } catch { /* Chrome có thể còn giữ file */ }
console.log('done', Object.keys(meta).length, 'shots')
