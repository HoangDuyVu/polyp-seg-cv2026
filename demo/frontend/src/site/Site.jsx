import { useState } from 'react'
import Viewer, { OverlayLegend } from '../components/Viewer.jsx'
import PaperChart, { PaperTable } from '../components/PaperChart.jsx'
import { PAPER_ROWS, DATASETS } from '../data/paperTable1.js'
import { SERIES, seriesColor } from '../colors.js'
import {
  PAPER, GAP_PATH, OUR_PATH, ENCODERS, RECIPES, REFINEMENT, SIZES, EVALUATORS, LIMITATIONS, HEADS, QUESTIONS, PROTOCOL,
} from './paper.js'
import { RowDots, MarkerKey, signed } from './charts.jsx'
import Pipeline from './Pipeline.jsx'
import Explorer from './Explorer.jsx'
import { useCases, blockOf, imageOf } from './useCases.js'

// Abstract is hidden for now; set to true to bring the section (and its nav link) back.
const SHOW_ABSTRACT = false

const NAV = [
  ...(SHOW_ABSTRACT ? [['abstract', 'Abstract']] : []), ['findings', 'Findings'], ['method', 'Method'], ['results', 'Results'],
  ['examples', 'Examples'], ['analysis', 'Analysis'], ['citation', 'Citation'],
]
const GRAY = '#98A1B2'

function Section({ id, kicker, title, children, intro }) {
  return (
    <section id={id} className="scroll-mt-16 px-5 py-14 sm:py-16">
      <div className="mx-auto max-w-5xl">
        {kicker && <div className="label mb-2 text-primary">{kicker}</div>}
        <h2 className="text-[24px] font-bold leading-tight text-ink sm:text-[28px]">{title}</h2>
        {intro && <p className="mt-3 max-w-3xl text-[15px] leading-relaxed text-ink-soft">{intro}</p>}
        <div className="mt-8">{children}</div>
      </div>
    </section>
  )
}

function Card({ title, note, children, className = '' }) {
  return (
    <div className={`card ${className}`}>
      {title && <h3 className="card-title">{title}</h3>}
      {note && <p className="mb-4 mt-1 text-[12px] leading-relaxed text-ink-soft">{note}</p>}
      {children}
    </div>
  )
}

function LinkButton({ href, children, primary }) {
  return (
    <a href={href} target={href.startsWith('#') ? undefined : '_blank'} rel="noreferrer"
      className={`inline-flex items-center gap-2 rounded-full px-4 py-2 text-[14px] font-semibold transition-colors ${primary
        ? 'bg-ink text-white hover:bg-ink/85' : 'bg-page text-ink hover:bg-line'}`}>
      {children}
    </a>
  )
}

function Nav() {
  return (
    <nav className="sticky top-0 z-30 border-b border-line bg-white/90 backdrop-blur">
      <div className="mx-auto flex h-12 max-w-5xl items-center gap-5 px-5">
        <a href="#top" className="shrink-0 text-[14px] font-bold text-ink">SCOPE</a>
        <div className="flex gap-4 overflow-x-auto text-[13px] text-ink-soft">
          {NAV.map(([id, name]) => <a key={id} href={`#${id}`} className="shrink-0 py-3 hover:text-ink">{name}</a>)}
        </div>
      </div>
    </nav>
  )
}

function Hero() {
  const { links } = PAPER
  return (
    <header id="top" className="bg-white px-5 pb-12 pt-14 text-center sm:pt-20">
      <div className="mx-auto max-w-4xl">
        <h1 className="text-balance text-[30px] font-bold leading-[1.15] text-ink sm:text-[42px]">{PAPER.title.replace(/-/g, '‑')}</h1>
        <p className="mt-3 text-[17px] text-ink-soft sm:text-[20px]">{PAPER.subtitle}</p>
        <p className="mt-6 text-[16px] font-semibold text-ink">
          {PAPER.authors.map((a, i) => <span key={a} className="whitespace-nowrap">{a}{i < PAPER.authors.length - 1 && <span className="px-2 text-ink-mute">·</span>}</span>)}
        </p>
        <div className="mt-7 flex flex-wrap justify-center gap-2">
          {links.pdf && <LinkButton href={links.pdf} primary>Paper (PDF)</LinkButton>}
          {links.arxiv && <LinkButton href={links.arxiv} primary>arXiv</LinkButton>}
          {links.code && <LinkButton href={links.code} primary>Code</LinkButton>}
          {links.video && <LinkButton href={links.video}>Video</LinkButton>}
          <LinkButton href="#examples">Interactive examples</LinkButton>
          <LinkButton href="#citation">BibTeX</LinkButton>
        </div>
      </div>
    </header>
  )
}

function Teaser() {
  const { cases } = useCases()
  const item = cases?.find((c) => c.sample.id === 'etis_149')
  const layers = { pred: true, gt: true, fill: true }
  const models = [['pranet', 'PraNet'], ['scope', 'SCOPE (ours)']]
  return (
    <div className="bg-white px-5 pb-14">
      <div className="mx-auto max-w-5xl">
        <div className="grid gap-3 sm:grid-cols-2">
          {models.map(([id, name]) => {
            const block = item && blockOf(item.result, id)
            return item ? (
              <Viewer key={id} image={imageOf(item.sample)} stage={block.stages.c3} gt={item.result.gt} layers={layers} opacity={0.3}
                heightClass="h-[250px] sm:h-[330px]" title={name}
                badge={<span className="rounded-lg bg-black/55 px-2.5 py-1 text-[12px] font-semibold tabular-nums text-white">Dice {(block.stages.c3.dice * 100).toFixed(2)}%</span>} />
            ) : <div key={id} className="skeleton h-[250px] rounded-xl sm:h-[330px]" />
          })}
        </div>
        <div className="mt-3 flex flex-wrap items-start justify-between gap-3">
          <p className="max-w-3xl text-[13px] leading-relaxed text-ink-soft">
            <span className="font-semibold text-ink">ETIS #149, an unseen test domain.</span> The polyp covers about 1.2% of the image.
            PraNet (Res2Net-50-v1b) misses most of it, while SCOPE (PVTv2-B2 encoder) outlines it. Across the five test sets,
            most of the PraNet–Polyp-PVT gap comes from the encoder rather than the decoder.
          </p>
          <OverlayLegend hasGt />
        </div>
      </div>
    </div>
  )
}

function Findings() {
  return (
    <Section id="findings" kicker="What matters" title="Three questions, answered with controlled comparisons"
      intro="PraNet and Polyp-PVT differ in encoder, decoder, training recipe and training length at the same time. We change one factor at a time on a fixed split (1,305 training and 145 validation images, seed 42) and score every checkpoint on 798 test images from five datasets.">
      <div className="grid gap-4 md:grid-cols-3">
        {QUESTIONS.map((q) => (
          <div key={q.q} className="card flex flex-col">
            <div className="label text-primary">{q.q}</div>
            <p className="mt-2 text-[15px] font-semibold leading-snug text-ink md:min-h-[63px]">{q.ask}</p>
            <div className="mt-4 grid grid-cols-2 gap-px overflow-hidden rounded-xl bg-line">
              {q.stats.map((s) => <Stat key={s.l} {...s} />)}
            </div>
            <p className="mt-4 text-[13px] leading-relaxed text-ink-soft">
              <span className="font-semibold text-ink">{q.verdict}</span> {q.answer}
            </p>
          </div>
        ))}
      </div>
      <div className="card mt-4 grid gap-4 md:grid-cols-3 md:items-center">
        <div>
          <div className="label text-primary">Protocol sensitivity</div>
          <p className="mt-2 text-[13px] leading-relaxed text-ink-soft">
            <span className="font-semibold text-ink">As large as the architecture.</span> Seed variation and the choice of
            evaluator move mean Dice as much as most architectural changes in this study.
          </p>
        </div>
        <div className="grid grid-cols-2 gap-px overflow-hidden rounded-xl bg-line md:col-span-2">
          {PROTOCOL.map((s) => <Stat key={s.l} {...s} />)}
        </div>
      </div>

      <Card className="mt-4" title="Closing the gap, one step at a time"
        note="Mean Dice over the five test sets (Table II, two-scale test). Each dashed segment is one change from the row above. The top group follows the path from PraNet to Polyp-PVT; the bottom group is our path from row (d).">
        <RowDots domain={[76, 89]} ticks={[78, 80, 82, 84, 86, 88]} aria="Mean Dice along the path from PraNet to Polyp-PVT and to SCOPE"
          rows={[
            { key: 'g1', group: 'PraNet → Polyp-PVT' },
            ...GAP_PATH.map((r, i) => pathRow(r, i ? GAP_PATH[i - 1].dice : null)),
            { key: 'g2', group: 'Our path from (d)' },
            ...OUR_PATH.map((r, i) => pathRow(r, i ? OUR_PATH[i - 1].dice : 85.05, ['Multi-scale training', '100 epochs', 'Residual semantic head'][i])),
          ]} />
        <p className="mt-4 text-[13px] leading-relaxed text-ink-soft">
          Swapping the encoder accounts for most of the 7.60-point gap. The Polyp-PVT decoder adds nothing over the PraNet decoder
          on the same encoder. SCOPE and PVT-PraNet differ by +0.14 points (paired 95% CI [−0.58, +0.92]), so we cannot tell which head is better.
        </p>
      </Card>
    </Section>
  )
}

function Stat({ v, l, s }) {
  return (
    <div className="bg-[#F4F6FA] px-3 py-3">
      <div className="text-[24px] font-bold leading-none tabular-nums text-ink">{v}</div>
      <div className="mt-2 text-[12px] font-semibold leading-tight text-ink">{l}</div>
      <div className="mt-0.5 text-[11px] leading-snug text-ink-mute">{s}</div>
    </div>
  )
}

function pathRow(r, from, step = r.step) {
  return {
    key: `${r.row || r.model}-${r.dice}`, chip: r.row, label: r.model, subLead: step, sub: r.setup,
    from, right: r.dice.toFixed(2), rightSub: from != null ? signed(r.dice - from) : null,
    points: [{ name: r.model, value: r.dice, color: seriesColor(r.id) }],
  }
}

function Method() {
  return (
    <Section id="method" kicker="Method" title="One coarse-to-fine pipeline, three things varied"
      intro="All models share PraNet's pipeline. An encoder produces features X1–X4. Receptive field blocks and a parallel partial decoder turn X2–X4 into a 96-channel feature S, and a coarse head maps S to the first logit map c0. Three reverse-attention stages then refine it. We vary the encoder, the coarse head and the training recipe.">
      <Card>
        <Pipeline />
        <div className="mt-4 flex flex-col gap-3 border-t border-line pt-4 md:flex-row md:items-center md:justify-between">
          <p className="max-w-xl text-[12px] leading-relaxed text-ink-soft">
            Each reverse-attention stage looks at what the previous prediction has not covered yet and adds a correction.
            All four outputs c0–c3 are supervised; c3 is the final prediction.
          </p>
          <div className="shrink-0 rounded-xl bg-page px-4 py-2.5 font-serif text-[15px] text-ink">
            <div>g<sub>k</sub> = 1 − σ(c<sub>prev</sub>)</div>
            <div>c<sub>next</sub> = c<sub>prev</sub> + h<sub>k</sub>(X<sub>k</sub> ⊙ g<sub>k</sub>)</div>
          </div>
        </div>
      </Card>
      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Card title="SCOPE: Semantic COarse head on a PVT Encoder"
          note="PVT-PraNet is PraNet with a PVTv2-B2 encoder and the original linear head. SCOPE replaces the linear head with a residual semantic head (RSH) and is trained with the multi-scale recipe.">
          <ul className="space-y-2 text-[13px] leading-relaxed text-ink-soft">
            <li><span className="font-semibold text-ink">RSH</span> projects S to 32 channels and adds a residual depthwise-separable block. After folding, it has 4,609 parameters and gives identical logits.</li>
            <li><span className="font-semibold text-ink">Multi-scale training (MS)</span>: one AdamW update at each of 256, 352 and 448 px per batch, gradient clipping at 0.5.</li>
            <li><span className="font-semibold text-ink">Test</span>: two scales (352 and 448), logits averaged, threshold at logit 0. Metric: per-image foreground Dice.</li>
          </ul>
        </Card>
        <Card title="Eight coarse heads span only 0.72 points"
          note="Table IV: heads on PVTv2-B2 with the SS-20 recipe, seed 42. Heads (6) and (8) have the same folded structure; their 0.31-point difference shows the noise level of this table.">
          <RowDots domain={[84.4, 85.6]} ticks={[84.5, 85, 85.5]} fmt={(v) => v.toFixed(2)} aria="Mean Dice of eight coarse-head designs"
            rows={HEADS.map((h) => ({
              key: h.id, chip: `(${h.id})`, label: h.name, sub: h.detail, right: h.dice.toFixed(2),
              points: [{ name: h.name, value: h.dice, color: h.id === 8 ? SERIES.scope : h.id === 1 ? SERIES['pvt-pranet'] : GRAY }],
            }))} />
        </Card>
      </div>
    </Section>
  )
}

function Results() {
  const rows = PAPER_ROWS.filter((r) => r.id !== 'polyper')
  const polyper = PAPER_ROWS.find((r) => r.id === 'polyper')
  return (
    <Section id="results" kicker="Results" title="Main results on five test sets"
      intro="Mean foreground Dice (%) on 798 test images. Kvasir and ClinicDB are seen domains (their training splits are in the training pool); CVC-300, ColonDB and ETIS are unseen. PraNet is the SS-20 run at seed 42; Polyp-PVT uses its released MS-100 recipe.">
      <Card title="Table I · Dice by test set">
        <PaperChart rows={rows} />
        <div className="mt-5"><PaperTable rows={rows} /></div>
        <p className="mt-3 text-[12px] leading-relaxed text-ink-mute">
          Polyper is listed separately because it was trained on the full training pool with a different recipe:
          {' '}{DATASETS.map((d, i) => `${d.name} ${polyper.dice[i].toFixed(2)}`).join(', ')}, mean {polyper.mean.toFixed(2)}.
        </p>
      </Card>
      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Card title="Encoder swap with a fixed decoder"
          note="Table III: PraNet decoder with the low-level fusion head, SS-20, seed 42. PVTv2-B2 is 3.06 points above Res2Net-50-v1b, with the largest gains on the unseen ETIS (+5.41) and ColonDB (+4.53) sets.">
          <RowDots domain={[76, 86]} ticks={[78, 80, 82, 84]} aria="Mean Dice by encoder"
            rows={ENCODERS.map((e) => ({
              key: e.name, label: e.name, right: e.dice.toFixed(2),
              points: [{ name: e.name, value: e.dice, color: e.name === 'PVTv2-B2' ? SERIES.scope : e.name === 'Res2Net-50-v1b' ? SERIES.pranet : GRAY }],
            }))} />
        </Card>
        <Card title="Scale diversity, not extra updates"
          note="Table V: SCOPE for 20 epochs with identical initialization and batch order. Only the input sizes and the number of updates per batch change.">
          <RowDots domain={[85, 87]} ticks={[85.5, 86, 86.5]} aria="Mean Dice by training recipe"
            rows={RECIPES.map((r, i) => ({
              key: r.name, label: r.name, sub: `sizes ${r.sizes} · ${r.updates} update${r.updates > 1 ? 's' : ''} per batch`,
              right: r.dice.toFixed(2), rightSub: i ? signed(r.dice - RECIPES[0].dice) : 'baseline',
              points: [{ name: r.name, value: r.dice, color: i === 2 ? SERIES.scope : GRAY }],
            }))} />
        </Card>
      </div>
    </Section>
  )
}

function Analysis() {
  const pvt = SERIES['pvt-pranet']
  return (
    <Section id="analysis" kicker="Analysis" title="Where refinement helps, where models fail, and how much the evaluator matters">
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Reverse attention helps mostly during training"
          note="Table VI: Dice of the coarse output c0 and the final output c3 of the same network. Without the RA stages, SCOPE's coarse output is 1.47 points lower than with them.">
          <RowDots domain={[78, 88]} ticks={[80, 82, 84, 86]} aria="Coarse c0 versus final c3 Dice"
            legend={<MarkerKey items={[{ name: 'c0 (coarse)', color: '#5C6578', hollow: true }, { name: 'c3 (final)', color: '#5C6578' }]} />}
            rows={REFINEMENT.map((r) => ({
              key: `${r.name}-${r.recipe}`, label: r.name, sub: r.recipe, link: true,
              right: r.c3 == null ? r.c0.toFixed(2) : signed(r.c3 - r.c0), rightSub: r.c3 == null ? 'c0 only' : 'c3 − c0',
              points: [
                { name: 'c0', value: r.c0, color: seriesColor(r.name.startsWith('SCOPE') ? 'scope' : r.name === 'PraNet' ? 'pranet' : 'pvt-pranet'), hollow: true },
                ...(r.c3 == null ? [] : [{ name: 'c3', value: r.c3, color: seriesColor(r.name.startsWith('SCOPE') ? 'scope' : r.name === 'PraNet' ? 'pranet' : 'pvt-pranet') }]),
              ],
            }))} />
        </Card>
        <Card title="Small polyps are the main failure mode"
          note="Table VII: mean Dice of the final output by polyp size (ground-truth area as a share of the image). Tiny polyps are where the two heads differ most: SCOPE's coarse output is already 65.59% there, against 59.92% for the linear head.">
          <RowDots domain={[55, 95]} ticks={[60, 70, 80, 90]} aria="Dice by polyp size"
            legend={<MarkerKey items={[{ name: 'PVT-PraNet', color: pvt }, { name: 'SCOPE', color: SERIES.scope }]} />}
            rows={SIZES.map((s) => ({
              key: s.bin, label: `Area ${s.bin}`, sub: `${s.n} images`,
              right: signed(s.scope.c3 - s.pvt.c3), rightSub: 'SCOPE − PVT',
              points: [{ name: 'PVT-PraNet', value: s.pvt.c3, color: pvt }, { name: 'SCOPE', value: s.scope.c3, color: SERIES.scope }],
            }))} />
          <table className="mt-4 w-full text-[12px] tabular-nums">
            <thead><tr className="text-ink-mute"><th className="py-1 text-left font-semibold">Area</th><th className="py-1 text-right font-semibold">N</th><th className="py-1 text-right font-semibold">PVT c0</th><th className="py-1 text-right font-semibold">PVT c3</th><th className="py-1 text-right font-semibold">SCOPE c0</th><th className="py-1 text-right font-semibold">SCOPE c3</th></tr></thead>
            <tbody>
              {SIZES.map((s) => (
                <tr key={s.bin} className="border-t border-line text-ink-soft">
                  <td className="py-1.5 font-semibold text-ink">{s.bin}</td><td className="py-1.5 text-right">{s.n}</td>
                  <td className="py-1.5 text-right">{s.pvt.c0.toFixed(2)}</td><td className="py-1.5 text-right">{s.pvt.c3.toFixed(2)}</td>
                  <td className="py-1.5 text-right">{s.scope.c0.toFixed(2)}</td><td className="py-1.5 text-right">{s.scope.c3.toFixed(2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      </div>
      <Card className="mt-4" title="The same predictions, two evaluators"
        note="Table VIII: our per-image foreground Dice against MMSegmentation's mDice, which pools pixel counts within each dataset and averages Dice over background and foreground. The gap is 5.9–11.6 points, larger than most architectural effects, so numbers from different evaluators should not be compared.">
        <RowDots domain={[76, 95]} ticks={[78, 82, 86, 90, 94]} aria="Foreground Dice versus MMSeg mDice"
          legend={<MarkerKey items={[{ name: 'Foreground Dice (ours)', color: '#5C6578', hollow: true }, { name: 'MMSeg mDice', color: '#5C6578' }]} />}
          rows={EVALUATORS.map((e) => {
            const id = { 'Polyp-PVT': 'polyp-pvt', 'PVT-PraNet': 'pvt-pranet', SCOPE: 'scope' }[e.model] || 'polyper'
            return {
              key: e.model, label: e.model, sub: `test ${e.size} · threshold ${e.thr}`, link: true,
              right: signed(e.mmseg - e.fg), rightSub: 'gap',
              points: [{ name: 'FG Dice', value: e.fg, color: seriesColor(id), hollow: true }, { name: 'MMSeg mDice', value: e.mmseg, color: seriesColor(id) }],
            }
          })} />
      </Card>
    </Section>
  )
}

function Citation() {
  const [copied, setCopied] = useState(false)
  const copy = () => navigator.clipboard?.writeText(PAPER.bibtex).then(() => { setCopied(true); setTimeout(() => setCopied(false), 1500) })
  return (
    <Section id="citation" kicker="Citation" title="BibTeX">
      <div className="relative">
        <pre className="overflow-x-auto rounded-2xl bg-ink p-5 text-[12.5px] leading-relaxed text-white/90"><code>{PAPER.bibtex}</code></pre>
        <button type="button" onClick={copy}
          className="absolute right-3 top-3 rounded-lg bg-white/10 px-3 py-1.5 text-[12px] font-semibold text-white hover:bg-white/20">
          {copied ? 'Copied' : 'Copy'}
        </button>
      </div>
    </Section>
  )
}

export default function Site() {
  return (
    <div className="min-h-screen">
      <Nav />
      <Hero />
      <Teaser />
      {SHOW_ABSTRACT ? (
        <section id="abstract" className="scroll-mt-16 bg-white px-5 pb-16">
          <div className="mx-auto max-w-3xl">
            <h2 className="text-center text-[22px] font-bold text-ink">Abstract</h2>
            {PAPER.abstract.map((p) => <p key={p.slice(0, 20)} className="mt-4 text-justify text-[15px] leading-[1.75] text-ink-soft">{p}</p>)}
          </div>
        </section>
      ) : <div className="bg-white pb-6" />}
      <Findings />
      <div className="bg-white"><Method /></div>
      <Results />
      <div className="bg-white">
        <Section id="examples" kicker="Interactive" title="Explore the predictions"
          intro="Twelve test images, including the qualitative cases of the paper, with the real checkpoints of PraNet, Polyp-PVT, PVT-PraNet and SCOPE from Table I. Pick an image, then step through the coarse map c0 and the three reverse-attention outputs. Solid outline: prediction; dashed: ground truth.">
          <Explorer />
        </Section>
      </div>
      <Analysis />
      <div className="bg-white">
        <Section id="limitations" kicker="Limitations" title="What this study does not show">
          <ul className="max-w-3xl list-disc space-y-2 pl-5 text-[14px] leading-relaxed text-ink-soft">
            {LIMITATIONS.map((l) => <li key={l.slice(0, 24)}>{l}</li>)}
          </ul>
        </Section>
      </div>
      {PAPER.videoEmbed && (
        <Section id="video" kicker="Video" title="Demo walkthrough">
          <div className="aspect-video overflow-hidden rounded-2xl bg-ink">
            <iframe src={PAPER.videoEmbed} title="Demo video" className="h-full w-full" allowFullScreen loading="lazy" />
          </div>
        </Section>
      )}
      <Citation />
      <footer className="border-t border-line bg-white px-5 py-8 text-center text-[12px] text-ink-mute">
        Interactive examples were computed with the real PraNet and SCOPE checkpoints (two-scale test) and exported as static files.
        Paper numbers are copied from the paper.
      </footer>
    </div>
  )
}
