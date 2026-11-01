# polyp-seg-cv2026

Polyp Segmentation trên ảnh nội soi đại tràng (2D medical image segmentation).
Project môn Computer Vision của nhóm 3 người, kết thúc bằng paper chuẩn IEEE và source code tái lập được.

## Cấu trúc repo

```
polyp-seg-cv2026/
├── configs/          # file yaml cho từng thí nghiệm
├── data/             # chỉ chứa hướng dẫn/script tải dữ liệu (KHÔNG commit ảnh)
├── datasets/         # Dataset, augmentation
├── models/           # baseline và model của nhóm
├── utils/            # loss, metric (Dice, mIoU), logger
├── splits/           # danh sách train/val/test (commit để cả nhóm dùng chung)
├── scripts/          # pilot_gpu.py, train.sh, eval.sh
├── environment.yml   # môi trường conda
└── README.md
```

## Cài đặt môi trường

```bash
conda env create -f environment.yml
conda activate polyp
python -c "import torch; print(torch.__version__, torch.version.cuda, torch.cuda.is_available())"
```

Mặc định `environment.yml` dùng wheel PyTorch CUDA 12.8 (`cu128`), cần cho GPU RTX 50-series
(Blackwell, vd. RTX 5060; thường đòi driver NVIDIA 570 trở lên) và vẫn chạy được trên T4 (Kaggle).
Nếu cần bản khác, đổi `cu128` cho phù hợp (xem https://pytorch.org/get-started/locally/).

## Đo pilot GPU (VRAM, thời gian/epoch)

```bash
python scripts/pilot_gpu.py --size 352 --batch-sizes 4 8 16 32 --n-train 1450
```

Kết quả lưu vào `pilot_results.csv`. Script dùng dữ liệu giả lập nên chỉ đo phần tính toán trên GPU.

## Tái lập kết quả

Điền vào mục này khi chốt môi trường server:

| Mục | Giá trị |
| --- | --- |
| GPU | |
| Driver | |
| CUDA (PyTorch) | |
| PyTorch | |
| Python | |
| Seed | |

## Quy ước làm việc

- `main` chỉ chứa code đã chạy được. Mỗi người làm trên nhánh riêng (ví dụ `feat/<tên>-<việc>`), mở pull request để nhóm xem trước khi gộp.
- Không commit dữ liệu, checkpoint, log huấn luyện (đã có trong `.gitignore`).
- Mọi thí nghiệm có một file cấu hình trong `configs/` và ghi lại seed.

## Thành viên

| Thành viên | Vai trò |
| --- | --- |
| Hoàng Duy Vũ | Hạ tầng, training pipeline, demo |
| | |
| | |
