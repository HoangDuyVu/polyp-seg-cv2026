# Hướng dẫn truy cập máy GPU của nhóm

Máy train chung của nhóm là máy Windows có GPU **NVIDIA GeForce RTX 5060 (8 GB)**, tên trong mạng là `polyp-gpu`.
Mọi người kết nối vào máy qua **Tailscale** (mạng riêng) và **SSH**, rồi chạy code trong thư mục của mình.

> Không ghi mật khẩu vào file này hay bất kỳ đâu trong repo. Mật khẩu được gửi riêng cho từng người.

---

## 1. Thiết lập lần đầu (mỗi thành viên)

### 1.1. Vào mạng Tailscale của nhóm
1. Mở email mời từ Tailscale, bấm link, đăng nhập bằng Google hoặc GitHub.
2. Tải Tailscale tại https://tailscale.com/download, cài đặt và đăng nhập **đúng tài khoản vừa nhận lời mời**.
3. Kiểm tra mạng (cmd trên Windows hoặc Terminal trên macOS):
   ```
   ping polyp-gpu
   ```
   Có dòng `Reply from 100.x.y.z` là đã thông.

### 1.2. Đăng nhập SSH
```
ssh <ten-tai-khoan>@polyp-gpu
```
- Lần đầu máy hỏi `Are you sure you want to continue connecting?` thì gõ `yes`.
- Khi gõ mật khẩu, màn hình không hiện ký tự nào; đó là bình thường.
- Vào được sẽ thấy dấu nhắc `C:\Users\<ten-tai-khoan>>`.

### 1.3. Lấy code và kiểm tra môi trường
Cần chấp nhận lời mời collaborator trên GitHub trước.
```
git clone https://github.com/HoangDuyVu/polyp-seg-cv2026.git
cd polyp-seg-cv2026
C:\Users\ADMIN\anaconda3\Scripts\activate.bat polyp
python -c "import torch; print(torch.__version__, torch.cuda.is_available())"
```
Dòng cuối phải in ra `True`.

### 1.4. (Nên dùng) VS Code Remote - SSH
1. Cài extension **Remote - SSH** trong VS Code.
2. Bấm `F1` → **Remote-SSH: Connect to Host…** → nhập `<ten-tai-khoan>@polyp-gpu`.
3. Nếu được hỏi hệ điều hành của máy kia, chọn **Windows**, rồi nhập mật khẩu.
4. **File → Open Folder** → `C:\Users\<ten-tai-khoan>\polyp-seg-cv2026`.

Từ đây có thể sửa code và mở terminal trên máy GPU như máy của mình.

---

## 2. Quy trình làm việc hằng ngày

```
viết code (laptop hoặc VS Code Remote) → push lên GitHub
   → SSH vào polyp-gpu → git pull → kích hoạt môi trường → chạy
```

Mỗi lần vào máy:
```
ssh <ten-tai-khoan>@polyp-gpu
cd polyp-seg-cv2026
git pull
C:\Users\ADMIN\anaconda3\Scripts\activate.bat polyp
```

Làm việc trên nhánh riêng (ví dụ `feat/<ten>-<viec>`), mở pull request để gộp vào `main`.

---

## 3. Quy ước dùng GPU

- Máy chỉ có **1 GPU 8 GB**, nên **mỗi lúc chỉ chạy một job train**.
- Trước khi chạy, kiểm tra GPU có rảnh không:
  ```
  nvidia-smi
  ```
  Nếu đã có `python.exe` chiếm vài GB VRAM thì có người đang train, phải chờ.
- Ghi vào bảng **Lịch GPU** trên Notion trước khi chạy (người, giờ bắt đầu, dự kiến xong, run ID).
- Cấu hình mặc định theo kết quả pilot: **AMP bật, batch 8** (khoảng 5 GB VRAM, khoảng 38 giây/epoch với U-Net 352×352). Xem chi tiết trong `README.md`.
- **Không tắt cửa sổ SSH khi đang train**: trên Windows, mất kết nối có thể làm job dừng theo. (Sắp tới nhóm sẽ chuyển sang WSL2 + tmux để chạy nền.)
- Không cài thêm thư viện vào môi trường `polyp` (chỉ có quyền đọc). Cần thư viện mới thì báo Vũ để cài và cập nhật `environment.yml`.
- Dữ liệu, checkpoint và log để trong thư mục của mình, **không commit lên git** (đã có `.gitignore`).

---

## 4. Xử lý lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `Could not resolve hostname polyp-gpu` | Chưa vào Tailscale hoặc Tailscale đang tắt | Mở Tailscale, kiểm tra đã đăng nhập. Thử dùng IP `100.x.y.z` thay cho tên |
| `Connection timed out` | Máy GPU đang tắt, sleep hoặc mất mạng | Báo Vũ |
| `Permission denied` | Sai tên tài khoản hoặc mật khẩu | Kiểm tra lại, phân biệt chữ hoa/thường |
| `Access is denied` khi kích hoạt môi trường | Chưa được cấp quyền đọc `anaconda3` | Báo Vũ |
| `torch.cuda.is_available()` ra `False` | Đang dùng nhầm Python, không phải môi trường `polyp` | Chạy lại lệnh `activate.bat polyp` |
| `CUDA out of memory` | Có người khác đang dùng GPU, hoặc batch quá lớn | Kiểm tra `nvidia-smi`, giảm batch, bật AMP |

---

## 5. Dành cho quản trị máy (Vũ)

### Điều kiện để máy luôn truy cập được
- Power: Sleep = **Never** khi cắm điện (laptop: gập nắp = **Do nothing**).
- Tailscale: bật **Run unattended**; trên trang admin đã **Disable key expiry** cho `polyp-gpu`.
- Dịch vụ `sshd` đặt **Automatic** (tự chạy khi khởi động, kể cả khi chưa đăng nhập Windows).
- Windows Update: đặt **Active hours** rộng hoặc tạm dừng cập nhật trong tuần train nhiều.

### Thêm thành viên mới (PowerShell, Run as administrator)
```powershell
$p = Read-Host -AsSecureString "Mat khau"
New-LocalUser -Name "<ten>" -Password $p -PasswordNeverExpires
Add-LocalGroupMember -Group "Users" -Member "<ten>"
```
Đổi mật khẩu: `net user <ten> *`. Sau đó mời người đó vào Tailscale (**Users → Invite users**) và GitHub (**Settings → Collaborators**).

### Cấp quyền dùng chung môi trường `polyp`
```powershell
icacls "C:\Users\ADMIN\anaconda3" /grant "Users:(OI)(CI)RX" /T /Q
```

### Kiểm tra nhanh
```powershell
Get-Service sshd                       # phải là Running
Get-NetFirewallRule -Name *OpenSSH*    # Enabled = True
```
