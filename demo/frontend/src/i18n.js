// Chuỗi giao diện hai ngôn ngữ (design.md mục 4.4). Hai từ điển phải có cùng khoá.
import { createContext, createElement, useCallback, useContext, useEffect, useMemo, useState } from 'react'

const STORAGE_KEY = 'polyp-demo-lang'
export const LANGS = ['vi', 'en']
const STATIC_SITE = import.meta.env.VITE_STATIC === '1'

const vi = {
  'doc.title': 'Demo Polyp Segmentation',
  'doc.titleStatic': 'Closing the Gap from PraNet to Polyp-PVT',
  'lang.switch': 'Ngôn ngữ',

  'nav.aria': 'Màn hình',
  'nav.segment': 'Phân đoạn',
  'nav.compare': 'So sánh model',
  'nav.paper': 'Kết quả paper',

  'status.title': 'Trạng thái',
  'status.lost': 'Mất kết nối',
  'status.lostBody': 'Không gọi được server demo. Đang thử lại…',
  'status.engineMock': 'Engine mô phỏng',
  'status.engineTorch': 'Engine torch',
  'status.noGpu': 'Không có GPU',
  'status.vram': '{used} / {total} GB VRAM',
  'status.vramAria': 'VRAM đã dùng {p}%',
  'status.device': 'Thiết bị: {device}',
  'model.ready': 'Sẵn sàng',
  'model.error': 'Lỗi',
  'model.loading': 'Đang nạp',

  'mock.title': 'Chế độ mô phỏng.',
  'mock.body': 'Viền dự đoán là giả lập (làm méo ground truth), không phải đầu ra của model. Không dùng số liệu hay hình ở chế độ này.',

  'toast.error': 'Lỗi',
  'toast.close': 'Đóng',
  'toast.samplesFailed': 'Không tải được ảnh mẫu',
  'toast.modelFailed': 'Model không chạy được',
  'err.network': 'Không kết nối được server demo.',
  'err.noModel': 'Chưa có model nào sẵn sàng. Đợi model nạp xong rồi thử lại.',
  'err.tooLarge': 'Ảnh vượt quá {mb} MB.',

  'viewer.alt': 'Ảnh nội soi',
  'viewer.empty': 'Chọn một ảnh mẫu hoặc tải ảnh lên',
  'viewer.noRegion': 'Model không khoanh vùng nào ở tầng này',
  'viewer.running': 'Đang chạy model…',
  'legend.pred': 'Dự đoán (nét liền)',
  'legend.gt': 'Ground truth (nét đứt)',
  'legend.gtMissing': ' — không có',

  'toolbar.modelAria': 'Model hiển thị',
  'toolbar.modelNotReady': 'Model chưa sẵn sàng',
  'toolbar.pred': 'Dự đoán',
  'toolbar.gt': 'Ground truth',
  'toolbar.fill': 'Tô mờ',
  'toolbar.noGt': 'Ảnh này không có ground truth',
  'toolbar.opacity': 'Độ đậm',

  'stage.title': 'Tầng coarse-to-fine',
  'stage.keys': 'Phím ← → để đổi tầng',
  'stage.c0': 'Bản đồ thô',
  'stage.c1': 'Reverse attention 1',
  'stage.c2': 'Reverse attention 2',
  'stage.c3': 'Đầu ra cuối',
  'stage.dice': 'Dice {v}',

  'samples.title': 'Ảnh mẫu',
  'samples.seenDesc': 'Cùng miền với dữ liệu train (Kvasir, ClinicDB).',
  'samples.unseenDesc': 'Bộ dữ liệu model chưa từng thấy khi train (CVC-300, ColonDB, ETIS).',
  'samples.empty': 'Chưa có ảnh mẫu trong nhóm này.',
  'upload.title': 'Kéo thả hoặc bấm để tải ảnh lên',
  'upload.hint': 'JPEG, PNG, BMP · tối đa {mb} MB · không có ground truth',

  'tile.dice': 'Dice · {name}',
  'tile.noImage': 'Chưa chọn ảnh',
  'tile.diceSub': 'Tầng {stage} so với ground truth',
  'tile.diceSubFinal': 'Đầu ra cuối so với ground truth',
  'tile.noGt': 'Không có ground truth',
  'tile.time': 'Thời gian suy luận',
  'tile.timeSub': 'Hai kích thước 352 + 448 và hậu xử lý',
  'tile.area': 'Diện tích polyp',
  'tile.areaSub': 'Tỉ lệ so với cả ảnh',
  'tile.areaGt': 'Ground truth: {p}% ảnh',
  'tile.dataset': 'Tập dữ liệu',
  'tile.upload': 'Tải lên',
  'tile.seen': 'Miền seen',
  'tile.unseen': 'Miền unseen',
  'tile.modelNotReady': 'Model chưa sẵn sàng',
  'tile.stageTime': 'Tầng {stage} · {ms} ms',
  'tile.finalTime': 'Đầu ra cuối · {ms} ms',
  'tile.delta': 'Chênh lệch Dice (SCOPE − {name})',
  'tile.points': 'điểm',
  'tile.scopeBetter': 'SCOPE tốt hơn trên ảnh này',
  'tile.baseBetter': '{name} tốt hơn trên ảnh này',

  'segment.viewer': 'Khung xem',
  'segment.paperTitle': 'Dice theo tập (Bảng I)',
  'segment.paperMore': 'Xem cả Polyper →',
  'segment.paperDesc': 'Dice (%) trên toàn bộ tập test, theo paper. Khoảng cách lớn nhất nằm ở miền unseen.',

  'compare.title': 'So sánh model trên cùng một ảnh',
  'compare.baseline': 'So SCOPE với',
  'compare.finalOnly': ' · đầu ra cuối',
  'compare.notReady': ' — chưa sẵn sàng',
  'compare.howTitle': 'Đọc kết quả thế nào',
  'compare.how': [
    '**Viền xanh ngọc** là dự đoán, **viền vàng đứt** là ground truth của bộ dữ liệu.',
    'Chọn model đặt cạnh SCOPE. **PraNet** khác SCOPE ở encoder (Res2Net-50 so với PVTv2-B2), khác biệt rõ nhất ở các tập unseen (ColonDB, ETIS). **PVT-PraNet** chỉ khác SCOPE ở coarse head. **Polyp-PVT** là decoder khác trên cùng encoder, không có tầng c0–c3 nên luôn hiện đầu ra cuối.',
    'Kéo thanh tầng từ c0 tới c3: viền thường chỉ đổi rất ít, khớp kết luận của paper về reverse attention lúc suy luận.',
    'Dice của một ảnh dao động mạnh; kết luận của paper dựa trên trung bình toàn tập (màn hình Kết quả paper).',
  ],

  'chart.stageTitle': 'Coarse-to-fine: Dice theo tầng',
  'chart.stageDesc': 'Dice (%) của ảnh đang xem ở từng tầng. Bấm một tầng để xem viền tương ứng.',
  'chart.stageAria': 'Dice theo tầng c0 đến c3',
  'chart.stageTip': 'Tầng {stage}',
  'chart.stageEmpty': 'Chọn một ảnh để xem Dice từng tầng.',
  'chart.stageNoGt': 'Ảnh tải lên không có ground truth nên không tính được Dice.',
  'chart.model': 'Model',
  'chart.paperAria': 'Dice theo tập test, Bảng I',
  'chart.mean': 'Mean',
  'chart.bestNote': 'Số đậm: cao nhất mỗi cột.',
  'chart.axisFrom': 'Trục bắt đầu từ {v}%',
  'chart.finalOnly': '{name} không có tầng c0–c3 (đánh giá P1 + P2 như code gốc); Dice đầu ra cuối ghi ở cột c3.',

  'paper.factMean': 'Dice trung bình · SCOPE',
  'paper.factMeanSub': 'Cao nhất trong 5 model, trung bình 5 tập test',
  'paper.factGain': 'Hơn PraNet · trung bình',
  'paper.factGainSub': '{from}% → {to}%, điểm Dice',
  'paper.factSeen': 'Hơn PraNet · miền seen',
  'paper.factSeenSub': 'Trung bình Kvasir, ClinicDB',
  'paper.factUnseen': 'Hơn PraNet · miền unseen',
  'paper.chartTitle': 'Bảng I · Dice theo tập test',
  'paper.chartAxis': 'Dice foreground (%)',
  'paper.chartHint': 'Rê chuột lên một nhóm cột để xem số của cả 5 model.',
  'paper.table': 'Bảng số',
  'paper.protocol': 'Giao thức đánh giá',
  'paper.protocolNotes': [
    'Dice foreground (%) trên tập test của từng bộ dữ liệu (Bảng I của paper).',
    'Mỗi ảnh được suy luận ở hai kích thước 352 và 448, trung bình logits rồi lấy ngưỡng xác suất 0.5 (logit ≥ 0).',
    'Kvasir và ClinicDB là miền seen (có ảnh train); CVC-300, ColonDB và ETIS là miền unseen.',
  ],
}

const en = {
  'doc.title': 'Polyp Segmentation Demo',
  'doc.titleStatic': 'Closing the Gap from PraNet to Polyp-PVT',
  'lang.switch': 'Language',

  'nav.aria': 'Screens',
  'nav.segment': 'Segmentation',
  'nav.compare': 'Compare models',
  'nav.paper': 'Paper results',

  'status.title': 'Status',
  'status.lost': 'Disconnected',
  'status.lostBody': 'Cannot reach the demo server. Retrying…',
  'status.engineMock': 'Mock engine',
  'status.engineTorch': 'Torch engine',
  'status.noGpu': 'No GPU',
  'status.vram': '{used} / {total} GB VRAM',
  'status.vramAria': 'VRAM used {p}%',
  'status.device': 'Device: {device}',
  'model.ready': 'Ready',
  'model.error': 'Error',
  'model.loading': 'Loading',

  'mock.title': 'Mock mode.',
  'mock.body': 'Predicted outlines are simulated (a distorted ground truth), not model output. Do not use numbers or figures from this mode.',

  'toast.error': 'Error',
  'toast.close': 'Close',
  'toast.samplesFailed': 'Could not load sample images',
  'toast.modelFailed': 'The model could not run',
  'err.network': 'Cannot reach the demo server.',
  'err.noModel': 'No model is ready yet. Wait for the models to load and try again.',
  'err.tooLarge': 'The image is larger than {mb} MB.',

  'viewer.alt': 'Endoscopy image',
  'viewer.empty': 'Pick a sample image or upload one',
  'viewer.noRegion': 'The model marks no region at this stage',
  'viewer.running': 'Running the model…',
  'legend.pred': 'Prediction (solid)',
  'legend.gt': 'Ground truth (dashed)',
  'legend.gtMissing': ' — not available',

  'toolbar.modelAria': 'Model shown',
  'toolbar.modelNotReady': 'Model not ready',
  'toolbar.pred': 'Prediction',
  'toolbar.gt': 'Ground truth',
  'toolbar.fill': 'Fill',
  'toolbar.noGt': 'This image has no ground truth',
  'toolbar.opacity': 'Opacity',

  'stage.title': 'Coarse-to-fine stage',
  'stage.keys': 'Use ← → to change stage',
  'stage.c0': 'Coarse map',
  'stage.c1': 'Reverse attention 1',
  'stage.c2': 'Reverse attention 2',
  'stage.c3': 'Final output',
  'stage.dice': 'Dice {v}',

  'samples.title': 'Sample images',
  'samples.seenDesc': 'Same domain as the training data (Kvasir, ClinicDB).',
  'samples.unseenDesc': 'Datasets the model never saw during training (CVC-300, ColonDB, ETIS).',
  'samples.empty': 'No sample images in this group yet.',
  'upload.title': 'Drag and drop, or click to upload',
  'upload.hint': 'JPEG, PNG, BMP · up to {mb} MB · no ground truth',

  'tile.dice': 'Dice · {name}',
  'tile.noImage': 'No image selected',
  'tile.diceSub': 'Stage {stage} vs. ground truth',
  'tile.diceSubFinal': 'Final output vs. ground truth',
  'tile.noGt': 'No ground truth',
  'tile.time': 'Inference time',
  'tile.timeSub': 'Two sizes 352 + 448 plus post-processing',
  'tile.area': 'Polyp area',
  'tile.areaSub': 'Share of the whole image',
  'tile.areaGt': 'Ground truth: {p}% of image',
  'tile.dataset': 'Dataset',
  'tile.upload': 'Upload',
  'tile.seen': 'Seen domain',
  'tile.unseen': 'Unseen domain',
  'tile.modelNotReady': 'Model not ready',
  'tile.stageTime': 'Stage {stage} · {ms} ms',
  'tile.finalTime': 'Final output · {ms} ms',
  'tile.delta': 'Dice difference (SCOPE − {name})',
  'tile.points': 'pts',
  'tile.scopeBetter': 'SCOPE does better on this image',
  'tile.baseBetter': '{name} does better on this image',

  'segment.viewer': 'Viewer',
  'segment.paperTitle': 'Dice by dataset (Table I)',
  'segment.paperMore': 'Including Polyper →',
  'segment.paperDesc': 'Dice (%) over each full test set, from the paper. The largest gap is on the unseen domain.',

  'compare.title': 'Two models on the same image',
  'compare.baseline': 'Compare SCOPE with',
  'compare.finalOnly': ' · final output',
  'compare.notReady': ' — not ready',
  'compare.howTitle': 'How to read this',
  'compare.how': [
    'The **mint solid outline** is the prediction; the **yellow dashed outline** is the dataset ground truth.',
    'Pick the model shown next to SCOPE. **PraNet** differs from SCOPE in the encoder (Res2Net-50 vs PVTv2-B2); the gap is clearest on the unseen sets (ColonDB, ETIS). **PVT-PraNet** differs from SCOPE only in the coarse head. **Polyp-PVT** is a different decoder on the same encoder; it has no c0–c3 stages, so it always shows its final output.',
    'Move the stage slider from c0 to c3: the outline usually changes very little, matching the paper’s finding on reverse attention at inference.',
    'Dice on a single image varies a lot; the paper’s conclusions rest on full-test-set averages (Paper results screen).',
  ],

  'chart.stageTitle': 'Coarse-to-fine: Dice by stage',
  'chart.stageDesc': 'Dice (%) of the current image at each stage. Click a stage to see its outline.',
  'chart.stageAria': 'Dice by stage, c0 to c3',
  'chart.stageTip': 'Stage {stage}',
  'chart.stageEmpty': 'Pick an image to see Dice at each stage.',
  'chart.stageNoGt': 'Uploaded images have no ground truth, so Dice cannot be computed.',
  'chart.model': 'Model',
  'chart.paperAria': 'Dice by test set, Table I',
  'chart.mean': 'Mean',
  'chart.bestNote': 'Bold: best in each column.',
  'chart.axisFrom': 'Axis starts at {v}%',
  'chart.finalOnly': '{name} has no c0–c3 stages (P1 + P2 evaluated, as in the released code); its final Dice is under c3.',

  'paper.factMean': 'Mean Dice · SCOPE',
  'paper.factMeanSub': 'Highest of the 5 models, mean of 5 test sets',
  'paper.factGain': 'Over PraNet · mean',
  'paper.factGainSub': '{from}% → {to}%, Dice points',
  'paper.factSeen': 'Over PraNet · seen domain',
  'paper.factSeenSub': 'Mean of Kvasir, ClinicDB',
  'paper.factUnseen': 'Over PraNet · unseen domain',
  'paper.chartTitle': 'Table I · Dice by test set',
  'paper.chartAxis': 'Foreground Dice (%)',
  'paper.chartHint': 'Hover a group of bars to see all 5 models.',
  'paper.table': 'Numbers',
  'paper.protocol': 'Evaluation protocol',
  'paper.protocolNotes': [
    'Foreground Dice (%) on the test split of each dataset (Table I of the paper).',
    'Each image is run at two sizes, 352 and 448; logits are averaged, then thresholded at probability 0.5 (logit ≥ 0).',
    'Kvasir and ClinicDB are the seen domain (have training images); CVC-300, ColonDB and ETIS are unseen.',
  ],
}

export const DICTS = { vi, en }

function format(text, vars) {
  if (!vars || typeof text !== 'string') return text
  return text.replace(/\{(\w+)\}/g, (match, key) => (key in vars ? String(vars[key]) : match))
}

function initialLang() {
  try {
    const saved = window.localStorage.getItem(STORAGE_KEY)
    if (LANGS.includes(saved)) return saved
  } catch {
    // localStorage bị chặn: dùng mặc định
  }
  return STATIC_SITE ? 'en' : 'vi'  // trang kết quả tĩnh (link trong paper) mặc định tiếng Anh
}

const I18nContext = createContext(null)

export function I18nProvider({ children }) {
  const [lang, setLangState] = useState(initialLang)
  const setLang = useCallback((next) => {
    if (!LANGS.includes(next)) return
    setLangState(next)
    try { window.localStorage.setItem(STORAGE_KEY, next) } catch { /* bỏ qua */ }
  }, [])
  useEffect(() => {
    document.documentElement.lang = lang
    document.title = DICTS[lang][STATIC_SITE ? 'doc.titleStatic' : 'doc.title']
  }, [lang])
  const value = useMemo(() => ({
    lang,
    setLang,
    t: (key, vars) => format(DICTS[lang][key] ?? DICTS.vi[key] ?? key, vars),
  }), [lang, setLang])
  return createElement(I18nContext.Provider, { value }, children)
}

export function useI18n() {
  const value = useContext(I18nContext)
  if (!value) throw new Error('useI18n must be used inside I18nProvider')
  return value
}

/** Nhãn / ghi chú ảnh mẫu theo ngôn ngữ (API trả cả hai bản). */
export const sampleLabel = (sample, lang) => (lang === 'en' ? sample.label_en || sample.label : sample.label) || ''
export const sampleNote = (sample, lang) => (lang === 'en' ? sample.note_en || sample.note : sample.note) || ''

/**
 * Thông báo cho lỗi từ api.js. API trả `detail` tiếng Việt; bản EN dịch theo mã HTTP và loại lỗi 503
 * (design.md mục 4.4). Lỗi không nhận ra: câu chung kèm nguyên văn từ server.
 */
export function errorText(error, lang, uploadMaxMb = 10) {
  const detail = error?.message || ''
  if (lang !== 'en') return error?.status === 0 ? vi['err.network'] : detail
  switch (error?.status) {
    case 0: return en['err.network']
    case 400: return `Invalid request. (server: ${detail})`
    case 404: return 'Sample image not found.'
    case 413: return format(en['err.tooLarge'], { mb: uploadMaxMb })
    case 415: return 'The uploaded file is not a valid image (JPEG, PNG, BMP).'
    case 503:
      if (detail.includes('GPU hết bộ nhớ')) return 'The GPU is out of memory (a training job may be running). Try again later.'
      if (detail.includes('đang được nạp')) return 'The model is still loading. Try again in a few seconds.'
      if (detail.includes('không phản hồi')) return 'The model did not respond in time.'
      return `The model could not run. (server: ${detail})`
    default:
      return `Error ${error?.status ?? ''}: ${detail}`.trim()
  }
}
