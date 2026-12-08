# Kế hoạch làm demo Polyp Segmentation

Cập nhật: 08.12.2026. Thiết kế và hợp đồng API nằm ở [design.md](design.md); cách chạy ở [README.md](README.md).
Khi xong một mục, đổi `[ ]` thành `[x]` và ghi ngày.

## 1. Mục tiêu

Một web demo chạy trên máy RTX 5060 cho phép:

1. Chọn ảnh mẫu (seen / unseen) hoặc tải ảnh lên, xem viền polyp do model của nhóm dự đoán.
2. So sánh PraNet với SCOPE trên cùng một ảnh.
3. Xem các tầng coarse-to-fine c0 → c3.
4. Xem lại Bảng I của paper.

Tiêu chí hoàn thành: Dice hiện trên demo **khớp** Dice nhóm đã ghi cho 12 ca định tính của paper,
giao diện chạy được cả ba màn hình, và có video dự phòng.

## 2. Kiến trúc đã chốt

- Frontend: React + Tailwind (Vite), vẽ viền bằng SVG chồng lên ảnh.
- Backend: FastAPI. Server không cần torch.
- Model: mỗi model một tiến trình con (`backend/model_worker.py`), chạy **tại chỗ** bằng Python và
  code eval của nhóm trong `C:\Users\Duong\pranet-reproduction`. Không sao chép, không viết lại model.
- Checkpoint (đúng như paper):
  - SCOPE: `results/A-vs-Honly-long-multiscale-live-2026-11-24/Honly-best.pt` (MS-100, epoch 47)
  - PraNet: `results/stage1-controlled-seed42/r0/best.pth` (SS-20, seed 42, epoch 16)
- Suy luận: test hai kích thước 352/448, trung bình logits, ngưỡng `logit >= 0`, FP32.

## 3. Trạng thái

### Đã xong

- [x] `design.md`: phong cách giao diện, bố cục 3 màn hình, hợp đồng API.
- [x] Backend FastAPI: `/api/health`, `/api/models`, `/api/samples`, `/api/predict`.
- [x] `model_worker.py` + `TorchEngine`: nạp model bằng hàm của nhóm, trả c0..c3.
- [x] Engine mô phỏng (`DEMO_ENGINE=mock`) để phát triển giao diện khi không có GPU.
- [x] 12 ảnh mẫu thật có ground truth trong `samples/`, kèm Dice nhóm đã ghi.
- [x] `tools/verify_models.py`: so Dice của demo với Dice đã ghi.
- [x] 7 test tự động (API với engine mô phỏng, đường truyền server–worker với worker giả).
- [x] Frontend React + Tailwind đủ 3 màn hình, build vào `frontend/dist`, FastAPI phục vụ trên cổng 8000 (08.12).
- [x] Hai ngôn ngữ VI / EN (08.12): nút chuyển ở sidebar, lưu trong `localStorage`; chuỗi ở
      `frontend/src/i18n.js`; nhãn ảnh mẫu tiếng Anh thêm vào `manifest.json` (`label_en`, `note_en`)
      và `/api/samples`; lỗi API dịch theo mã HTTP (design.md mục 4.4). Đã thử cả 3 màn hình ở EN với model thật.

### Chưa xong

- [x] Backend chạy với model thật, Dice khớp số nhóm đã ghi cho cả 24 dòng (08.12, xem Bước 1).
- [ ] Chưa commit `demo/` lên GitHub.
- [ ] Chưa thử khi có job train chiếm GPU, chưa thử qua Tailscale, chưa chuẩn bị trình bày (Bước 3–4).

Ghi chú: `C:\polyp-work\pranet-reproduction` trên máy chỉ là bản sao một phần (không có checkpoint,
không có `.venv`), không dùng cho demo. Demo đọc thẳng `C:\Users\Duong\pranet-reproduction`.

## 4. Các bước tiếp theo

### Bước 1 — Kiểm chứng model thật (Vũ, làm trước tiên)

- [x] Báo Dương, rồi cấp quyền đọc thư mục project cho tài khoản ADMIN (PowerShell Admin):
  ```powershell
  icacls "C:\Users\Duong\pranet-reproduction" /grant "ADMIN:(OI)(CI)RX" /T /Q
  Get-Content "C:\Users\Duong\pranet-reproduction\.venv\pyvenv.cfg"
  ```
- [x] Cài thư viện server và chạy kiểm chứng (Anaconda Prompt, tại gốc repo):
  ```bat
  conda activate polyp
  pip install -r demo\requirements.txt
  python -m demo.tools.verify_models
  ```
- [x] Kết quả đạt: dòng `KET QUA: KHOP voi so da ghi cua nhom.` cho cả 24 dòng (12 ảnh × 2 model).
- [x] Nếu không đạt: xem `demo\logs\worker-<model>.log`, sửa rồi chạy lại.

Bước 1 xong 08.12. Lần chạy đầu cả hai worker lỗi: code nhóm gọi `git rev-parse HEAD` trên repo
`PraNet` để kiểm tra commit, mà repo thuộc tài khoản Duong nên git báo "dubious ownership".
Đã sửa trong `torch_engine.py`: worker được thêm `safe.directory` cho **đúng** thư mục `PraNet`, chỉ trong
tiến trình worker (biến môi trường `GIT_CONFIG_*`), không sửa cấu hình git toàn cục; phép kiểm tra commit
của nhóm vẫn chạy (commit `95f12bd`). Sửa thêm: `verify_models` in được tiếng Việt trên console Windows.
Sau khi sửa: hai model nạp đúng checkpoint (SCOPE sha256 `fa54e1d8…`, epoch 47; PraNet sha256 `5ec0d68b…`,
epoch 16), Dice c3 lệch 0.000000 ở cả 24 dòng.

### Bước 2 — Frontend (làm song song với Bước 1)

Phát triển với `DEMO_ENGINE=mock`, không cần GPU.

- [x] Khởi tạo Vite + React + Tailwind, token màu và font theo `design.md` mục 4.
- [x] `api.js`: `getHealth`, `getModels`, `getSamples`, `predict`.
- [x] Sidebar + thẻ trạng thái (engine, GPU, VRAM), băng cảnh báo khi `engine = mock`.
- [x] Chọn ảnh: tab Seen / Unseen, lưới thumbnail, ô tải ảnh.
- [x] Khung xem: ảnh + SVG viền (dự đoán nét liền, ground truth nét đứt), tô mờ, chú giải.
- [x] Thanh công cụ và thanh trượt c0–c3 (không gọi lại API khi đổi tầng).
- [x] Hàng chỉ số: Dice, thời gian, diện tích polyp, tập dữ liệu.
- [x] Màn hình So sánh model (PraNet trái, SCOPE phải, chênh lệch Dice).
- [x] Biểu đồ Dice theo tầng và màn hình Kết quả paper (Bảng I).
- [x] Các trạng thái: chưa chọn ảnh, đang chạy, lỗi, ảnh tải lên không có ground truth, mất kết nối.
- [x] `npm run build` thành công; FastAPI phục vụ `frontend/dist` trên một cổng.

Bước 2 xong 08.12. Đã thử trên trình duyệt với engine mock: cả 3 màn hình, chọn ảnh mẫu, phím ← →,
tải ảnh PNG (Dice "—", nút GT khoá), tải file .txt (toast lỗi 415), mất kết nối rồi tự nối lại,
bố cục hẹp 768 px. Màu biểu đồ đổi so với bản đầu của design.md (amber gốc quá sáng cho nét biểu đồ,
xám không đủ sắc độ để làm series); bảng màu mới ghi ở design.md mục 5.2.

### Bước 3 — Ghép nối trên máy GPU

- [x] Chạy server với engine thật, mở `http://localhost:8000`, thử cả 12 ảnh mẫu (08.12: cả 12 ảnh × 2 model
      qua `/api/predict` cho Dice c3 trùng bảng Bước 1; khoảng 60–140 ms mỗi model, lượt đầu ~450 ms).
- [ ] Đối chiếu bằng mắt: viền trên giao diện khớp ảnh; Dice trên giao diện khớp bảng của Bước 1.
      08.12: mới xem kỹ ETIS 149 ở màn hình So sánh (PraNet 35.32%, SCOPE 93.28%, viền đúng chỗ polyp).
      Còn 11 ảnh cần xem bằng mắt.
- [x] Thử tải một ảnh bất kỳ lên (ảnh dọc, ảnh lớn gần 10 MB, file không phải ảnh). 08.12: ảnh dọc
      966×1225 và PNG 9.6 MB chạy bình thường; PNG 19 MB → 413; file giả → 415; viền ảnh dọc đúng chỗ.
- [ ] Thử khi đang có job train chiếm GPU: giao diện phải báo lỗi rõ ràng, không treo.
- [ ] Nhân và Dương mở `http://polyp-gpu:8000` qua Tailscale.

### Bước 4 — Chuẩn bị trình bày

- [ ] Chọn thứ tự ảnh sẽ trình diễn (gợi ý: một ca seen, một ca polyp rất nhỏ, một ca ETIS,
      một ca PraNet tốt hơn, một ca SCOPE dự đoán sai).
  08.12: video dự phòng đang dùng thứ tự đề xuất: ETIS (mở đầu) → ClinicDB #429 (seen) → ColonDB #356
  (polyp rất nhỏ) → ETIS #149 so sánh → CVC-300 #152 (PraNet tốt hơn) → ColonDB #379 (SCOPE sai)
  → tầng c0–c3 (ColonDB #206) → Bảng I. Chờ Nhân, Dương góp ý.
- [x] Quay video dự phòng 1–2 phút (08.12): `demo/video/out/polyp-demo.mp4`, 105 s, 1920×1080, 10.7 MB,
      không lồng tiếng (chữ + nhạc nền nhẹ), dựng từ ảnh chụp giao diện chạy model thật. Cách dựng lại: README.
- [x] Video hướng dẫn sử dụng tiếng Anh (08.12): `demo/video/out/polyp-tutorial-en.mp4`, 180 s, không có âm
      thanh. 12 bước có con trỏ và hiệu ứng click: tải ảnh lên, đọc kết quả, Fill/Opacity, đổi model, tầng c0–c3,
      ảnh mẫu và ground truth, biểu đồ Dice theo tầng, So sánh model, Kết quả paper, đổi ngôn ngữ, và 30 s thử
      thêm 6 ảnh test chọn ngẫu nhiên (seed 2026). Dice SCOPE đo ngoài app so với mask: Kvasir 67.73, ClinicDB
      94.13, CVC-300 96.63, ColonDB 73.67, ETIS 76.89, ClinicDB 95.91; trung bình 84.16%.
- [ ] Viết 5–6 câu thuyết minh nối từng ảnh với kết luận của paper.
- [ ] Commit và push `demo/` (không commit `logs/`, `node_modules/`, `dist/`).

## 5. Rủi ro và cách xử lý

| Rủi ro | Dấu hiệu | Cách xử lý |
| --- | --- | --- |
| `.venv` của Dương trỏ tới bản Python mà ADMIN không đọc được | Worker không khởi động, log báo không tìm thấy python | Xem `pyvenv.cfg`, cấp quyền đọc cho thư mục Python gốc, hoặc chạy server bằng tài khoản Dương |
| Dice của demo lệch số đã ghi | `verify_models` in `LECH` | So lại checkpoint (sha256 in ở đầu output) và thứ tự đầu ra c0..c3 trong `model_worker.py` |
| Hết VRAM khi demo | API trả 503 "GPU hết bộ nhớ" | Không train trong lúc trình bày; ghi vào lịch GPU của nhóm |
| Máy GPU hoặc mạng hỏng lúc trình bày | Không mở được trang | Dùng video dự phòng |
| Code của nhóm đổi đường dẫn hoặc tên file | Worker báo lỗi import | Sửa `team_root` trong `config.yaml`; phần còn lại không phụ thuộc đường dẫn |

## 6. Phân công

| Việc | Người |
| --- | --- |
| Kiểm chứng model, backend, frontend, ghép nối | Vũ |
| Đồng ý cho đọc `pranet-reproduction`, xác nhận 2 checkpoint đúng là bản trong paper | Dương |
| Xem thử demo qua Tailscale, góp ý thứ tự ảnh trình bày | Nhân, Dương |

## 7. Việc còn bỏ ngỏ

- Chưa có ảnh mẫu Kvasir (12 ca định tính của paper không có ca nào thuộc Kvasir). Có nên thêm 1–2 ảnh?
- Có đưa Polyp-PVT hoặc PVT-PraNet vào demo không? Hiện chỉ có SCOPE và PraNet.
- Hạn nộp và hình thức nộp demo (chạy trực tiếp, video, hay link) chưa ghi ở đây.
