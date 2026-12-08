# Demo Polyp Segmentation — design.md

Tài liệu thiết kế cho demo của project (React + Tailwind + FastAPI). Mọi thay đổi về giao diện
hoặc API phải sửa file này trước, rồi mới sửa code.

## 1. Mục tiêu

Cho người xem thấy tận mắt các kết luận của paper trên ảnh nội soi thật:

1. Model của nhóm (SCOPE) khoanh đúng polyp, kể cả trên tập **unseen** (CVC-300, ColonDB, ETIS).
2. SCOPE tốt hơn PraNet rõ nhất ở các tập unseen (khác biệt chủ yếu đến từ encoder).
3. Các tầng reverse attention c0 → c3 chỉ chỉnh viền rất ít lúc suy luận.

Không làm: video thời gian thực, đăng nhập, lưu lịch sử, triển khai cloud.

## 2. Kiến trúc

```
Trình duyệt (React + Tailwind, Vite)
   │  GET /api/health, /api/models, /api/samples
   │  POST /api/predict  ──►  FastAPI (máy RTX 5060, Python của server, không cần torch)
   │                             ├─ engine torch: mỗi model một tiến trình con model_worker.py,
   │                             │    chạy bằng Python + code eval của nhóm (pranet-reproduction)
   │                             ├─ engine mock: giả lập, chỉ để phát triển giao diện
   │  ◄── JSON: viền đa giác,    ├─ postprocess: mask → đa giác, Dice, diện tích
   │      Dice, thời gian        └─ samples/: ảnh mẫu + mask GT + manifest.json
   ▼
<img> + <svg viewBox="0 0 W H"> vẽ viền
```

Nguyên tắc:

- Backend **không vẽ gì lên ảnh**. Nó trả toạ độ viền theo pixel của ảnh gốc; frontend vẽ bằng SVG.
- Một lần `POST /api/predict` trả đủ 4 tầng c0..c3 của mọi model được chọn. Bật/tắt lớp, đổi tầng,
  đổi độ đậm **không gọi lại API**.
- Engine `torch` không viết lại model hay tiền xử lý. `backend/model_worker.py` gọi đúng các hàm
  nhóm đã dùng cho paper (xem `helpers/qualitative_cases_two_scale.py` trong `pranet-reproduction`):
  `ManifestDataset` ở 352 và 448, forward, resize logits về kích thước gốc (bilinear,
  `align_corners=False`), trung bình logits, ngưỡng `logit >= 0`, FP32, tắt TF32.
- Mỗi model một tiến trình con, vì nhánh PraNet và nhánh SCOPE dùng hai bản `polyp_guidance`
  khác nhau (nhóm cũng chạy "one model per process"). Server và worker trao đổi JSON qua
  stdin/stdout; mask trả về qua file `.npy` tạm.
- Checkpoint đúng như paper: SCOPE = `results/A-vs-Honly-long-multiscale-live-2026-11-24/Honly-best.pt`
  (MS-100, epoch 47); PraNet = `results/stage1-controlled-seed42/r0/best.pth` (SS-20, seed 42, epoch 16).
- `python -m demo.tools.verify_models` so Dice của demo với Dice nhóm đã ghi cho 12 ca định tính.
  Chỉ tin số trên demo sau khi lệnh này báo khớp.
- Engine `mock` chỉ để phát triển giao diện khi chưa có checkpoint. Khi chạy mock, giao diện
  **bắt buộc** hiện băng cảnh báo "Chế độ mô phỏng".

## 3. Hợp đồng API

Tất cả đường dẫn bắt đầu bằng `/api`. Lỗi trả `{ "detail": "<thông báo tiếng Việt>" }`.

### GET /api/health

```json
{
  "status": "ok",
  "engine": "mock",
  "device": "cpu",
  "gpu": { "name": "NVIDIA GeForce RTX 5060", "vram_total_mb": 8151, "vram_used_mb": 1320 },
  "models_loaded": ["scope", "pranet"]
}
```
`engine`: `"mock"` | `"torch"`. `gpu` là `null` khi không có GPU.

### GET /api/models

```json
[
  {
    "id": "scope", "name": "SCOPE", "encoder": "PVTv2-B2", "recipe": "MS-100",
    "note": "Checkpoint chọn theo validation (epoch 47)",
    "paper_mean_dice": 87.11, "has_stages": true, "available": true
  }
]
```
`available=false` khi model chưa nạp xong hoặc nạp lỗi (frontend làm mờ lựa chọn đó). Trường thêm:
`status` (`ready` | `loading` | `error`), `checkpoint_sha256`, `checkpoint_epoch`, `error`.

### GET /api/samples

```json
[
  {
    "id": "etis_012", "dataset": "ETIS", "domain": "unseen",
    "width": 1225, "height": 966, "has_gt": true,
    "image_url": "/api/samples/etis_012/image",
    "thumb_url": "/api/samples/etis_012/thumb",
    "note": "Polyp nhỏ, phẳng", "note_en": "Small, flat polyp",
    "label": "Polyp nhỏ", "label_en": "Small polyp"
  }
]
```
`domain`: `"seen"` (Kvasir, ClinicDB) | `"unseen"` (CVC-300, ColonDB, ETIS).
`label`/`note` là tiếng Việt; `label_en`/`note_en` là tiếng Anh (lấy từ `manifest.json`; thiếu thì
trả lại bản tiếng Việt).
`/image` trả file gốc; `/thumb` trả JPEG cạnh dài ≤ 256 px.

### POST /api/predict

`multipart/form-data`:

| Trường | Kiểu | Ghi chú |
| --- | --- | --- |
| `sample_id` | string | Chọn một trong hai: `sample_id` hoặc `file` |
| `file` | ảnh JPEG/PNG/BMP, ≤ 10 MB | Ảnh tải lên |
| `models` | string | Danh sách id cách nhau dấu phẩy, mặc định `scope` |

Trả về:

```json
{
  "source": "sample",
  "sample_id": "etis_012",
  "image": { "width": 1225, "height": 966 },
  "gt": { "contours": [[[412, 300], [415, 298], [420, 301]]], "area_ratio": 0.031 },
  "results": [
    {
      "model": "scope",
      "time_ms": 85.2,
      "final_stage": "c3",
      "stages": {
        "c0": { "contours": [[[410, 302], [416, 297]]], "area_ratio": 0.029, "dice": 0.901 },
        "c1": { "contours": [], "area_ratio": 0.0, "dice": 0.0 },
        "c2": { "contours": [], "area_ratio": 0.0, "dice": 0.0 },
        "c3": { "contours": [[[411, 299], [417, 296]]], "area_ratio": 0.030, "dice": 0.913 }
      }
    }
  ]
}
```

Quy ước:

- `contours`: danh sách đa giác; mỗi đa giác là danh sách `[x, y]` số nguyên theo pixel **ảnh gốc**,
  ngầm hiểu khép kín. Chỉ lấy viền ngoài.
- `area_ratio`: số pixel mask / tổng pixel ảnh (0–1).
- `dice`: Dice foreground của tầng đó so với GT (0–1), theo evaluator của nhóm
  `2·tp / max(1, |pred| + |gt|)`; `null` khi không có GT (ảnh tải lên).
- `gt`: `null` với ảnh tải lên.
- `time_ms`: thời gian suy luận + hậu xử lý của riêng model đó.
- Thứ tự `results` theo thứ tự trong `models`.

Mã lỗi: `400` (thiếu/cả hai `sample_id` và `file`, model không hợp lệ), `404` (không có sample),
`413` (ảnh quá lớn), `415` (không phải ảnh hợp lệ), `503` (model chưa sẵn sàng / hết VRAM).

## 4. Phong cách giao diện

Tham chiếu: dashboard nền sáng, thẻ trắng bo góc, đổ bóng mềm, sidebar trái, số liệu lớn và đậm,
điểm nhấn xanh dương – tím chàm – xanh ngọc – hổ phách.

### 4.1 Token màu (khai báo trong `tailwind.config.js`)

| Token | Hex | Dùng cho |
| --- | --- | --- |
| `page` | `#E9EDF3` | Nền trang |
| `card` | `#FFFFFF` | Nền thẻ |
| `ink` | `#1B2130` | Chữ chính, số liệu |
| `ink-soft` | `#5C6578` | Chữ phụ |
| `ink-mute` | `#98A1B2` | Nhãn nhỏ, trục biểu đồ |
| `line` | `#E6EAF1` | Đường kẻ, viền thẻ rất nhạt |
| `primary` | `#2B5CE6` | Nút chính, mục đang chọn, series SCOPE |
| `primary-soft` | `#EAF0FE` | Nền mục đang chọn, nền chip |
| `indigo` | `#6C6FF2` | Series phụ, vùng biểu đồ |
| `mint` | `#2FCB9B` | Trạng thái tốt, miền "seen" |
| `amber` | `#F5A524` | Cảnh báo, miền "unseen", series PraNet |
| `danger` | `#E5484D` | Lỗi |

Màu vẽ trên ảnh nội soi (nền ảnh đỏ/hồng nên cần màu tương phản, không lấy từ bảng trên):

| Lớp | Màu | Nét |
| --- | --- | --- |
| Viền dự đoán | `#39F0B0` | Liền, 2.5 px |
| Tô mờ dự đoán | `#39F0B0`, opacity theo thanh trượt (mặc định 0.25) | — |
| Viền ground truth | `#FFD84A` | Đứt `6 4`, 2 px |

Mọi viền có một nét lót màu `rgba(0,0,0,0.55)` dày hơn 2 px nằm dưới để luôn đọc được.
Dự đoán và GT phân biệt bằng cả màu lẫn kiểu nét (liền / đứt). Độ dày nét dùng
`vector-effect: non-scaling-stroke` để không đổi theo kích thước ảnh.

### 4.2 Chữ

- Font: **Be Vietnam Pro** (gói `@fontsource/be-vietnam-pro`, đóng gói kèm, không tải từ mạng).
- Số liệu lớn: 30 px / 700, `tabular-nums`. Tiêu đề thẻ: 15 px / 600.
- Nhãn nhỏ: 11 px / 600, chữ hoa, `tracking-wider`, màu `ink-mute`.
- Nội dung: 14 px / 400.

### 4.3 Hình khối

- Thẻ: `rounded-2xl` (16 px), nền trắng, bóng `0 10px 30px rgba(27,39,94,0.07)`, padding 20 px.
- Khoảng cách giữa các thẻ: 20 px. Nền trang có padding 24 px.
- Nút, chip, ô nhập: `rounded-lg`. Mục sidebar đang chọn: nền `primary-soft`, vạch `primary` 3 px
  bên trái, chữ `primary`.
- Không gradient loè loẹt; chỉ dùng gradient rất nhẹ cho vùng dưới đường biểu đồ.
- Vòng focus bàn phím: `ring-2 ring-primary/40`.

### 4.4 Ngôn ngữ (VI / EN)

- Giao diện có hai ngôn ngữ: tiếng Việt (mặc định) và tiếng Anh. Nút chuyển `VI | EN` nằm ở sidebar,
  dưới tên demo. Lựa chọn lưu trong `localStorage` (`polyp-demo-lang`) và đặt `<html lang>`.
- Chuỗi giao diện nằm trong `src/i18n.js` (hai từ điển cùng khoá). Không viết chuỗi hiển thị thẳng
  trong component.
- Nhãn và ghi chú ảnh mẫu lấy từ API (`label`/`label_en`, `note`/`note_en`).
- Thông báo lỗi của API vẫn là tiếng Việt. Ở chế độ EN, frontend dịch theo mã HTTP (400, 404, 413,
  415) và theo loại lỗi 503 (đang nạp model, hết VRAM, quá thời gian chờ); lỗi không nhận ra thì hiện
  câu chung tiếng Anh kèm nguyên văn từ server.
- Đổi ngôn ngữ không gọi lại API và không xoá kết quả đang xem.
- Số liệu dùng dấu chấm thập phân ở cả hai ngôn ngữ (giống paper).

## 5. Bố cục

Màn hình ≥ 1280 px: sidebar cố định 240 px + vùng nội dung lưới 12 cột. Dưới 1024 px: sidebar
thành thanh ngang trên cùng, các thẻ xếp một cột.

```
┌──────────┬──────────────────────────────────────────────────────────────┐
│ Sidebar  │ [Dice] [Thời gian] [Diện tích polyp] [Tập dữ liệu / miền]    │  hàng chỉ số
│          ├───────────────────────────────────────┬──────────────────────┤
│ • Phân   │ Khung xem ảnh (8 cột)                 │ Ảnh mẫu (4 cột)      │
│   đoạn   │  thanh công cụ: model, lớp, độ đậm    │  tab Seen / Unseen   │
│ • So sánh│  ảnh + SVG viền                       │  lưới thumbnail      │
│ • Kết quả│  thanh trượt tầng c0–c3               │  ô tải ảnh lên       │
│   paper  ├───────────────────────────────────────┼──────────────────────┤
│          │ Coarse-to-fine: Dice theo tầng (6 cột)│ Dice theo tập (6 cột)│
│ [Trạng   │                                       │ (Bảng I của paper)   │
│  thái    │                                       │                      │
│  GPU]    │                                       │                      │
└──────────┴───────────────────────────────────────┴──────────────────────┘
```

### 5.1 Ba màn hình (chọn ở sidebar)

1. **Phân đoạn** (mặc định): một khung xem, model mặc định SCOPE. Bố cục như hình trên.
2. **So sánh model**: hai khung xem cạnh nhau cho cùng một ảnh (trái PraNet, phải SCOPE), mỗi khung
   có Dice riêng; bên dưới là chênh lệch Dice. Thanh trượt tầng và các nút bật/tắt lớp dùng chung.
   Cột ảnh mẫu vẫn ở bên phải.
3. **Kết quả paper**: biểu đồ cột nhóm và bảng số của Bảng I (5 model × 5 tập test + mean), kèm
   ghi chú giao thức đánh giá. Dữ liệu tĩnh trong `src/data/paperTable1.js`.

### 5.2 Thành phần

| Component | Việc làm |
| --- | --- |
| `Sidebar` | Tên demo, 3 mục điều hướng, thẻ trạng thái (engine, GPU, vòng VRAM) |
| `StatTile` | Nhãn nhỏ + số lớn + dòng phụ; có trạng thái trống ("—") |
| `Viewer` | `<img>` + `<svg>` chồng lên; vẽ viền dự đoán, tô mờ, viền GT; chú giải màu |
| `ViewerToolbar` | Chọn model, bật/tắt Dự đoán / Ground truth / Tô mờ, thanh độ đậm |
| `StageSlider` | 4 nấc c0..c3 (mặc định c3), phím ← → đổi nấc, ẩn với model không có tầng |
| `SamplePicker` | Tab Seen/Unseen, lưới thumbnail có nhãn tập dữ liệu, ô kéo-thả tải ảnh |
| `StageDiceChart` | Biểu đồ Dice của c0..c3 cho ảnh hiện tại (SVG tự vẽ) |
| `PaperChart` | Cột nhóm Dice theo tập cho các model (SVG tự vẽ) |
| `MockBanner` | Băng cảnh báo khi `engine = mock` |
| `Toast` | Thông báo lỗi từ API |

Biểu đồ tự vẽ bằng SVG, không thêm thư viện biểu đồ. Trục và lưới màu `line`/`ink-mute`.
Màu series cố định theo model (không đổi khi lọc), đã chạy bộ kiểm tra bảng màu của skill dataviz
(độ sáng, sắc độ, mù màu, tương phản ≥ 3:1 trên nền trắng — đạt cả 5):

| Model | Màu |
| --- | --- |
| PraNet | `#C77800` (amber đậm; `amber` gốc quá sáng cho nét biểu đồ) |
| Polyp-PVT | `#1A9E78` |
| Polyper | `#6C6FF2` (`indigo`) |
| PVT-PraNet | `#C2417A` |
| SCOPE | `#2B5CE6` (`primary`) |

Số liệu và nhãn dùng màu chữ (`ink`, `ink-soft`), không dùng màu series. Mọi biểu đồ có chú giải,
tooltip khi rê chuột và bảng số đi kèm.

### 5.3 Trạng thái

- **Chưa chọn ảnh**: khung xem hiện hướng dẫn "Chọn một ảnh mẫu hoặc tải ảnh lên".
- **Đang chạy**: lớp phủ mờ + vòng quay trên khung xem; các ô chỉ số hiện khung xám nhấp nháy.
- **Lỗi**: toast đỏ với `detail` từ API; giữ nguyên kết quả cũ.
- **Ảnh tải lên**: Dice hiện "—" kèm chú thích "Không có ground truth"; nút GT bị vô hiệu.
- **Backend không phản hồi**: thẻ trạng thái ở sidebar chuyển đỏ "Mất kết nối".

### 5.4 Hành vi

- Bấm ảnh mẫu → gọi `predict` với `models=scope,pranet` (lấy luôn cả hai để chuyển màn hình
  So sánh không phải chờ). Kết quả cache trong bộ nhớ theo `sample_id`.
- Đổi tầng / lớp / độ đậm / model hiển thị: chỉ đổi state, không gọi API.
- Ảnh hiển thị vừa khung (`object-contain`), SVG dùng `viewBox="0 0 W H"` cùng tỉ lệ nên viền
  luôn khớp ảnh.
- Ngôn ngữ giao diện: tiếng Việt (mặc định) hoặc tiếng Anh, xem mục 4.4; ở bản tiếng Việt thuật ngữ
  giữ nguyên tiếng Anh (Dice, checkpoint, ground truth).

## 6. Cấu trúc thư mục

```
demo/
├── design.md
├── README.md
├── config.yaml              # engine, checkpoint, tham số suy luận
├── requirements.txt         # fastapi, uvicorn, python-multipart, pyyaml, opencv, numpy
├── backend/
│   ├── main.py              # FastAPI app, routes, phục vụ frontend/dist
│   ├── config.py            # đọc config.yaml, biến môi trường DEMO_ENGINE / DEMO_CONFIG
│   ├── postprocess.py       # mask → đa giác, Dice, area_ratio
│   ├── samples.py           # manifest, ảnh, thumbnail
│   ├── model_worker.py      # tiến trình con: nạp model bằng code của nhóm, suy luận 352/448
│   └── engines/
│       ├── base.py          # giao diện Engine
│       ├── mock.py          # engine mô phỏng (không chạy model)
│       └── torch_engine.py  # quản lý các worker, giao thức JSON
├── samples/
│   ├── manifest.json
│   ├── images/  masks/
├── tools/
│   └── verify_models.py     # so Dice của demo với Dice nhóm đã ghi
├── tests/
│   ├── test_api.py  test_torch_engine.py  fake_worker.py
└── frontend/                # Vite + React + Tailwind
    ├── package.json  vite.config.js  tailwind.config.js  postcss.config.js  index.html
    └── src/
        ├── main.jsx  App.jsx  index.css  api.js
        ├── data/paperTable1.js
        └── components/…
```

## 7. Chạy

Phát triển (hai cửa sổ lệnh, chạy từ gốc repo):

```bat
python -m uvicorn demo.backend.main:app --port 8000 --reload
cd demo\frontend && npm install && npm run dev
```
Vite (cổng 5173) proxy `/api` về `http://127.0.0.1:8000`.

Trình diễn (một cổng):

```bat
cd demo\frontend && npm run build
cd ..\.. && python -m uvicorn demo.backend.main:app --host 0.0.0.0 --port 8000
```
FastAPI phục vụ `demo/frontend/dist`; nhóm mở `http://polyp-gpu:8000` qua Tailscale.

## 8. Dữ liệu Bảng I (Dice foreground %, test 352/448, ngưỡng 0.5)

| Model | Kvasir | ClinicDB | CVC-300 | ColonDB | ETIS | Mean |
| --- | --- | --- | --- | --- | --- | --- |
| PraNet | 88.43 | 87.45 | 87.97 | 67.79 | 61.71 | 78.67 |
| Polyp-PVT | 91.73 | 93.03 | 89.26 | 78.18 | 79.18 | 86.27 |
| Polyper | 87.34 | 87.51 | 87.20 | 70.77 | 63.70 | 79.30 |
| PVT-PraNet | 92.83 | 91.44 | 89.82 | 81.03 | 79.73 | 86.97 |
| SCOPE (ours) | 92.66 | 93.25 | 89.80 | 80.82 | 79.00 | 87.11 |

Kvasir, ClinicDB là miền seen; CVC-300, ColonDB, ETIS là miền unseen.
