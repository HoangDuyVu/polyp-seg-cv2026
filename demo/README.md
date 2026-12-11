# Demo Polyp Segmentation

Web demo cho project: chọn hoặc tải ảnh nội soi, xem viền polyp do model của nhóm dự đoán,
so sánh PraNet với SCOPE và xem các tầng coarse-to-fine c0 → c3. Thiết kế và hợp đồng API:
[design.md](design.md).

Trạng thái hiện tại: **backend và frontend chạy với model thật; Dice khớp số nhóm đã ghi cho 12 ca** (xem [plan.md](plan.md)).

## Thành phần

- `backend/` — server FastAPI. Server không cần torch.
- `backend/model_worker.py` — tiến trình con chạy model. Nó dùng **Python và code eval của nhóm**
  trong `C:\Users\Duong\pranet-reproduction` (không sao chép, không viết lại), với đúng checkpoint
  của paper: SCOPE `Honly-best.pt` (epoch 47) và PraNet `stage1-controlled-seed42/r0` (seed 42).
- `samples/` — 12 ảnh test có ground truth (các ca định tính của paper), kèm Dice nhóm đã ghi cho
  từng ca trong `manifest.json`. Ảnh lấy từ CVC-ClinicDB, CVC-ColonDB, CVC-300, ETIS-LaribPolypDB.

## Điều kiện

1. Tài khoản chạy server đọc được `C:\Users\Duong\pranet-reproduction` (code, `.venv`, checkpoint).
   Nếu chạy bằng tài khoản khác Dương, quản trị máy cấp quyền đọc một lần (PowerShell Admin):
   ```powershell
   icacls "C:\Users\Duong\pranet-reproduction" /grant "ADMIN:(OI)(CI)RX" /T /Q
   ```
2. Sửa `config.yaml` nếu đường dẫn `torch.python` (Python của môi trường eval) khác mặc định.
3. Cài thư viện cho server:
   ```bat
   conda activate polyp
   pip install -r demo\requirements.txt
   ```

## Kiểm chứng trước khi tin số trên demo

```bat
python -m demo.tools.verify_models
```
Lệnh nạp bốn model (PraNet, Polyp-PVT, PVT-PraNet, SCOPE) qua đúng đường server dùng, chạy 12 ảnh mẫu và so
Dice của đầu ra cuối với Dice nhóm đã ghi: `results/qualitative-two-scale-v1` (PraNet, Polyp-PVT, SCOPE) và
`results/A-Honly-best-vs-last-2026-11-24/per-image.csv` (PVT-PraNet). Polyp-PVT không có tầng c0–c3: demo
trả một mask cuối (P1 + P2, như code gốc). Phải thấy dòng
`KET QUA: KHOP voi so da ghi cua nhom.` Nếu model không nạp được, xem `demo\logs\worker-<model>.log`.

## Frontend

Cần Node 18+. Build một lần, sau đó FastAPI phục vụ giao diện ở `http://localhost:8000`:
```bat
cd demo\frontend
npm install
npm run build
```
Khi sửa giao diện: để server chạy ở cổng 8000 rồi `npm run dev` trong `demo\frontend`
(cổng 5173, tự proxy `/api` về 8000).

## Chạy server

```bat
python -m uvicorn demo.backend.main:app --host 0.0.0.0 --port 8000
```
Thử nhanh: mở `http://localhost:8000/docs`, hoặc `http://localhost:8000/api/health`.
Bốn model nạp lần lượt trong nền (khoảng một phút); `/api/models` cho biết model nào đã sẵn sàng.
Mỗi lúc chỉ một lượt suy luận chạy trên GPU. Nếu đang có job train, demo có thể báo hết VRAM.

## Chế độ mô phỏng (không cần GPU)

```bat
set DEMO_ENGINE=mock
python -m uvicorn demo.backend.main:app --port 8000
```
Ở chế độ này **viền là giả lập** (làm méo ground truth), chỉ dùng để phát triển giao diện.
Không dùng kết quả của chế độ này cho số liệu hay hình minh hoạ.

## Trang kết quả tĩnh (link đặt trong paper)

Một trang giới thiệu dài, cuộn từ trên xuống, tiếng Anh, theo kiểu project page của các paper: tiêu đề và tác giả,
ảnh so sánh, abstract, ba câu hỏi và câu trả lời, sơ đồ pipeline, các bảng kết quả dạng biểu đồ, phần xem tương tác
12 ảnh (PraNet, Polyp-PVT, PVT-PraNet và SCOPE; từng tầng c0–c3 với các model có tầng), phân tích, hạn chế và BibTeX. Không cần server hay GPU: kết quả ảnh tính
sẵn từ model thật. Dựng lại (server phải đang chạy engine torch):
```bat
python demo\tools\export_static.py
cd demo\frontend
npm run build:static
```
`export_static.py` gọi đúng API của bản demo rồi ghi vào `demo\frontend\static-public\data\` (có commit), nên số
trên trang tĩnh trùng với bản chạy thật; script dừng nếu server đang ở chế độ mô phỏng. Kết quả build ra
`demo\site\` (không commit), đường dẫn tương đối nên đặt ở thư mục con nào cũng chạy, ví dụ GitHub Pages
`https://<user>.github.io/<repo>/`.

Nội dung chữ và số của trang nằm ở `demo\frontend\src\site\paper.js`, chép từ PDF của paper, mỗi bảng ghi rõ nguồn
(Table I–VIII); sửa paper thì sửa file này theo. Cũng trong file đó: `links` (arXiv, PDF, code, video; để trống thì nút
không hiện), `videoEmbed` (link YouTube dạng embed; để trống thì không có mục video) và `bibtex` (bản nháp, thay bằng
BibTeX của arXiv khi có). Bố cục trang ở `demo\frontend\src\site\Site.jsx`.

## Test

```bat
pip install pytest httpx
python -m pytest demo/tests -q
```
Test dùng engine mô phỏng và một worker giả, không cần GPU.

## Video demo dự phòng

Video không lồng tiếng (chữ + nhạc nền nhẹ), dựng từ ảnh chụp giao diện thật. Cần server đang chạy
với engine torch ở cổng 8000, Chrome, ffmpeg và Python có Pillow + numpy:
```bat
node demo\video\capture.mjs
python demo\video\make_video.py
```
Kết quả: `demo\video\out\polyp-demo.mp4` (1920×1080, khoảng 105 giây). Ảnh chụp không commit;
hai video thành phẩm (`polyp-demo.mp4`, `polyp-tutorial-en.mp4`) có commit sẵn dù `video/out/` bị ignore, nên dựng
lại thì git sẽ thấy chúng thay đổi.
Số liệu trên phụ đề được ghi cứng trong `make_video.py`; nếu đổi checkpoint phải sửa lại cho khớp.

Video hướng dẫn sử dụng (tiếng Anh, không có âm thanh), cùng điều kiện như trên:
```bat
python demo\video\pick_extra.py
node demo\video\capture_tutorial.mjs
python -m demo.video.measure_extra
python demo\video\make_tutorial.py
```
Kết quả: `demo\video\out\polyp-tutorial-en.mp4` (1920×1080, 180 giây). Script chụp bấm chuột thật trên giao diện
tiếng Anh, tải lên `demo\video\kvasir_test.png` (ảnh test Kvasir) và ghi chữ trên các ô chỉ số vào `steps.json`;
thời gian suy luận trên phụ đề lấy từ đó nên khớp với lần chụp. Số liệu biểu đồ và Bảng I vẫn ghi cứng.

Bước 12 (khoảng 30 giây) thử thêm 6 ảnh test: `pick_extra.py` chọn ngẫu nhiên với seed cố định một ảnh mỗi
tập test và thêm một ảnh nữa, bỏ qua 12 ảnh mẫu (cần thư mục `dataset\TestDataset` của nhóm). Ảnh tải lên không
có ground truth trong app, nên `measure_extra.py` đo Dice bằng chính engine và hậu xử lý của server rồi so với
mask của bộ dữ liệu; script dừng nếu diện tích polyp lệch với số app đã hiện. Lệnh này chạy bằng Python có
torch như server (env `polyp`), và nạp thêm một bản SCOPE lên GPU trong lúc chạy.
