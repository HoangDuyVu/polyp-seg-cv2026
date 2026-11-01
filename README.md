# polyp-seg-cv2026

Polyp Segmentation trên ảnh nội soi đại tràng (2D medical image segmentation).
Project môn Computer Vision của nhóm 3 người, kết thúc bằng paper chuẩn IEEE và source code tái lập được.

## Cài đặt môi trường

Yêu cầu: GPU NVIDIA, driver hỗ trợ CUDA 12.8 (RTX 50-series cần driver 570 trở lên), Miniconda.

```bash
conda env create -f environment.yml
conda activate polyp
python -c "import torch; print(torch.__version__, torch.version.cuda, torch.cuda.is_available())"
```

## Đo pilot GPU (VRAM, thời gian/epoch)

```bash
python scripts/pilot_gpu.py --size 352 --batch-sizes 4 8 16 32 --n-train 1450
```

Kết quả lưu vào `pilot_results.csv`. Script dùng dữ liệu giả lập nên chỉ đo phần tính toán trên GPU.

## Môi trường đã kiểm chứng

| Mục | Giá trị |
| --- | --- |
| GPU | NVIDIA GeForce RTX 5060 (8 GB), Windows |
| Driver | |
| CUDA (PyTorch) | 12.8 |
| PyTorch | 2.11.0+cu128 |
| Python | 3.10 |

## Kết quả pilot GPU (01.11.2026)

U-Net 64 kênh (dựng sẵn trong script), ảnh 352×352, dữ liệu giả lập, ước tính cho 1450 ảnh/epoch.
Chỉ đo phần tính toán trên GPU, chưa tính thời gian đọc ảnh.

| Chế độ | Batch | VRAM reserved (GB) | Ảnh/giây | Giây/epoch |
| --- | --- | --- | --- | --- |
| FP32 | 4 | 6,89 | 19,7 | 73,5 |
| FP32 | 8 | tràn VRAM | — | — |
| FP32 | 16 | OOM | — | — |
| AMP | 4 | 2,90 | 36,4 | 39,8 |
| **AMP** | **8** | **5,04** | **38,2** | **37,9** |
| AMP | 16 | 7,22 | 31,9 | 45,5 |
| AMP + channels_last | 4 / 8 / 16 | 2,61 / 4,95 / 7,22 | 8,8–9,5 | 152–165 |

Kết luận:
- Mặc định dùng **AMP, batch 8** (khoảng 5 GB VRAM, khoảng 38 giây/epoch, tức khoảng 1 giờ cho 100 epoch).
- Không dùng channels_last (chậm khoảng 4 lần trên máy này).
- FP32 chỉ chạy được batch 4. Batch 16 với AMP vừa VRAM nhưng chậm hơn batch 8.
- Backbone lớn (DINOv2/SAM2) cần đóng băng backbone hoặc chạy trên Kaggle T4.

## Truy cập máy GPU của nhóm

Xem [HUONG_DAN_SERVER.md](HUONG_DAN_SERVER.md): vào mạng Tailscale, SSH, VS Code Remote, quy ước dùng GPU.

## Quy ước

- `main` chỉ chứa code đã chạy được; mỗi người làm trên nhánh riêng và mở pull request.
- Không commit dữ liệu, checkpoint, log huấn luyện (xem `.gitignore`).
