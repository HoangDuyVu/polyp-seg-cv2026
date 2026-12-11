// Content of the one-page results site. Everything here is copied from the paper PDF
// ("Closing the Gap from PraNet to Polyp-PVT", 2026). Each table says where it comes from.
// Change the paper first, then this file. Interactive cases come from static-public/data (real checkpoints).

export const PAPER = {
  title: 'Closing the Gap from PraNet to Polyp-PVT',
  subtitle: 'A Controlled Study of Coarse-to-Fine Polyp Segmentation',
  authors: ['Lê Đức Tùng Dương', 'Nguyễn Thành Nhân', 'Hoàng Duy Vũ'],
  // Buttons in the header. Empty = not shown. Fill in when public:
  //   arxiv: 'https://arxiv.org/abs/XXXX.XXXXX', pdf: 'https://arxiv.org/pdf/XXXX.XXXXX',
  //   code: 'https://github.com/HoangDuyVu/polyp-seg-cv2026' (only once the repo is public),
  //   video: 'https://www.youtube.com/watch?v=…'
  links: { arxiv: '', pdf: '', code: '', video: '' },
  // Embedded video (YouTube "embed" URL, e.g. https://www.youtube.com/embed/<id>). Empty = no video section.
  videoEmbed: '',
  abstract: [
    'Polyp-PVT outperforms PraNet by a wide margin on unseen colonoscopy datasets, but the two models differ in encoder, decoder and training recipe at the same time. We compare encoders and decoders at seed 42 on a fixed split of 1,305 training and 145 validation images. We evaluate our checkpoints on 798 images from five test sets using per-image foreground Dice. A separate Polyper checkpoint trained on the full training pool provides a reference for the evaluator comparison.',
    'Under a matched single-scale recipe, replacing the Res2Net encoder of PraNet by PVTv2-B2 raises mean Dice by +6.38 points at seed 42, whereas the Polyp-PVT decoder is no better than the PraNet decoder on the same encoder (−0.17). Training at three input scales adds 1.11 points when the number of updates is matched, while repeating updates at one scale adds nothing. Eight coarse-head designs span only 0.72 points. Our final model, SCOPE (a PVTv2-B2 encoder with a lightweight semantic coarse head), reaches 87.11% after 100 epochs, on par with the original linear head (86.97%; paired difference +0.14, 95% CI [−0.58, +0.92]). Reverse attention changes the final output by less than half a point at test time, but a model trained without it has a 1.47-point weaker coarse prediction. Finally, seed variation (3.43 points for PraNet) and the choice of evaluator (5.9–11.6 points) are as large as most architectural effects.',
  ],
  // Draft citation. Replace with the arXiv BibTeX once the preprint has an identifier.
  bibtex: `@misc{duong2026closing,
  title  = {Closing the Gap from PraNet to Polyp-PVT: A Controlled Study of Coarse-to-Fine Polyp Segmentation},
  author = {Lê, Đức Tùng Dương and Nguyễn, Thành Nhân and Hoàng, Duy Vũ},
  year   = {2026},
  note   = {Preprint}
}`,
}

// Table II, 352/448 column: the path from PraNet to Polyp-PVT (seed 42 unless noted).
export const GAP_PATH = [
  { row: 'a', model: 'PraNet', id: 'pranet', setup: 'Res2Net-50-v1b · PraNet decoder · SS-20', dice: 78.67 },
  { row: 'd', model: 'PVT-PraNet', id: 'pvt-pranet', setup: 'PVTv2-B2 · PraNet decoder · SS-20', dice: 85.05, step: 'Encoder swap' },
  { row: 'e', model: 'Polyp-PVT', id: 'polyp-pvt', setup: 'PVTv2-B2 · Polyp-PVT decoder · SS-20', dice: 84.88, step: 'Decoder swap' },
  { row: 'f', model: 'Polyp-PVT', id: 'polyp-pvt', setup: 'PVTv2-B2 · Polyp-PVT decoder · SS-100', dice: 85.72, step: '100 epochs' },
  { row: 'g', model: 'Polyp-PVT', id: 'polyp-pvt', setup: 'Released code and recipe · MS-100', dice: 86.27, step: 'Released recipe' },
]
export const OUR_PATH = [
  { row: 'h', model: 'PVT-PraNet', id: 'pvt-pranet', setup: 'PVTv2-B2 · PraNet decoder · MS-20', dice: 86.24 },
  { row: 'i', model: 'PVT-PraNet', id: 'pvt-pranet', setup: 'PVTv2-B2 · PraNet decoder · MS-100', dice: 86.97 },
  { row: null, model: 'SCOPE', id: 'scope', setup: 'PVTv2-B2 · residual semantic head · MS-100', dice: 87.11 },
]

// Table III: encoder swap with a fixed decoder (PraNet + LFH, SS-20, seed 42), mean Dice, two-scale test.
export const ENCODERS = [
  { name: 'Res2Net-50', dice: 80.18 },
  { name: 'Res2Net-50-v1b', dice: 81.42 },
  { name: 'DINOv2-S', dice: 77.97 },
  { name: 'ConvNeXt-T', dice: 82.95 },
  { name: 'Swin-T', dice: 83.27 },
  { name: 'PVTv2-B1', dice: 83.81 },
  { name: 'PVTv2-B2', dice: 84.48 },
]

// Table V: matched 20-epoch SCOPE recipe study, mean Dice (352/448).
export const RECIPES = [
  { name: 'SS ×1', sizes: '352', updates: 1, dice: 85.42 },
  { name: 'SS ×3', sizes: '352, 352, 352', updates: 3, dice: 85.39 },
  { name: 'MS ×3', sizes: '256, 352, 448', updates: 3, dice: 86.5 },
]

// Table VI (352/448): coarse c0 and final c3 of the same networks; SCOPE MS×3 without the RA stages.
export const REFINEMENT = [
  { name: 'PraNet', recipe: 'SS-20', c0: 79.34, c3: 78.67 },
  { name: 'PVT-PraNet', recipe: 'MS-100', c0: 86.53, c3: 86.97 },
  { name: 'SCOPE', recipe: 'MS-100', c0: 87.0, c3: 87.11 },
  { name: 'SCOPE', recipe: 'MS ×3', c0: 86.4, c3: 86.5 },
  { name: 'SCOPE without RA', recipe: 'MS ×3', c0: 84.93, c3: null },
]

// Table VII: mean Dice by polyp size (GT area / image area), 798 test images, two-scale test.
export const SIZES = [
  { bin: '≤1%', n: 114, pvt: { c0: 59.92, c3: 62.44 }, scope: { c0: 65.59, c3: 65.33 } },
  { bin: '1–3%', n: 224, pvt: { c0: 85.25, c3: 85.49 }, scope: { c0: 84.63, c3: 84.77 } },
  { bin: '3–10%', n: 294, pvt: { c0: 89.14, c3: 89.26 }, scope: { c0: 88.19, c3: 88.33 } },
  { bin: '>10%', n: 166, pvt: { c0: 86.07, c3: 85.86 }, scope: { c0: 85.47, c3: 85.72 } },
]

// Table VIII: the same predictions under two evaluators (averaged over the five test sets).
export const EVALUATORS = [
  { model: 'Polyp-PVT', size: '352', thr: '0.5', fg: 85.87, mmseg: 92.74 },
  { model: 'PVT-PraNet', size: '352/448', thr: '0.5', fg: 86.97, mmseg: 92.86 },
  { model: 'SCOPE', size: '352/448', thr: '0.5', fg: 87.11, mmseg: 93.04 },
  { model: 'Polyper', size: '512', thr: '0.5', fg: 79.3, mmseg: 90.89 },
  { model: 'Polyper (authors’ threshold)', size: '512', thr: '0.3', fg: 78.83, mmseg: 90.19 },
]

export const LIMITATIONS = [
  'Most configurations were trained once. Three PraNet seeds span 3.43 points, and one rerun of a PVT model differed by 0.95 points.',
  'Bootstrap intervals cover test sampling only. The test sets were consulted many times during the project, so all comparisons are exploratory.',
  'PraNet on our split uses the single-scale recipe rather than its released multi-scale recipe. Polyper was trained on a different pool with a different recipe.',
  'The comparison with and without reverse attention cannot separate reverse attention from deep supervision.',
]

// Table IV: eight coarse heads on PVTv2-B2, SS-20, seed 42. Mean Dice of the final output, 352/448 test.
// (6) and (8) have the same folded structure (4,609 parameters); they differ only in parameterization and initialization.
export const HEADS = [
  { id: 1, name: 'Linear (PraNet)', detail: '1×1 conv from S', dice: 85.05 },
  { id: 2, name: 'Projection', detail: 'projection only, width 32', dice: 84.9 },
  { id: 3, name: 'Pointwise-res', detail: '1×1, residual, width 32', dice: 84.77 },
  { id: 4, name: 'Spatial', detail: '3×3, no residual, width 32', dice: 85.07 },
  { id: 5, name: 'Spatial-res', detail: '3×3, residual, width 16', dice: 85.08 },
  { id: 6, name: 'Spatial-res', detail: '3×3, residual, width 32', dice: 84.62 },
  { id: 7, name: 'Spatial-res', detail: '3×3, residual, width 64', dice: 85.34 },
  { id: 8, name: 'RSH (SCOPE)', detail: '3×3, residual, width 32, zero low-level branch', dice: 84.93 },
]

// The three questions of the introduction, with the answers from the results sections.
// stats: v = number, l = short name, s = what it is measured on.
export const QUESTIONS = [
  {
    q: 'Q1 · Representation',
    ask: 'Does the gap come from the encoder or from how the decoder builds the coarse map?',
    stats: [
      { v: '+6.38', l: 'Encoder swap', s: 'Res2Net → PVTv2-B2' },
      { v: '−0.17', l: 'Decoder swap', s: 'Polyp-PVT vs PraNet decoder' },
    ],
    verdict: 'The encoder.',
    answer: 'On the same PVTv2-B2 encoder, the Polyp-PVT decoder is no better than the PraNet decoder, and eight coarse heads span only 0.72 points.',
  },
  {
    q: 'Q2 · Training',
    ask: 'Multi-scale training gives more optimizer updates and more input sizes. Which of the two helps?',
    stats: [
      { v: '+1.11', l: 'Three input sizes', s: 'updates matched' },
      { v: '−0.03', l: 'Three updates', s: 'one input size' },
    ],
    verdict: 'Scale diversity.',
    answer: 'Repeating updates at one size adds nothing (Table V, 20 epochs, identical initialization and batch order).',
  },
  {
    q: 'Q3 · Refinement',
    ask: 'What do the reverse-attention stages contribute, if they can lower the coarse score?',
    stats: [
      { v: '< 0.5', l: 'RA at test time', s: 'c0 → c3, PVT models' },
      { v: '−1.47', l: 'Trained without RA', s: 'coarse output c0' },
    ],
    verdict: 'Mostly a training effect.',
    answer: 'At test time RA moves the final output by less than half a point, but it makes the coarse prediction itself stronger.',
  },
]

// Protocol sensitivity (abstract; Table VIII for the evaluator gap).
export const PROTOCOL = [
  { v: '3.43', l: 'Seed range', s: 'three PraNet seeds, mean Dice' },
  { v: '5.9–11.6', l: 'Evaluator gap', s: 'foreground Dice vs MMSeg mDice' },
]
