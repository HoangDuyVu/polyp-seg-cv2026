"""Pilot GPU: do VRAM dinh va thoi gian/epoch uoc tinh cho segmentation 2D.

Dung du lieu gia lap tren GPU (do thuan compute, khong tinh DataLoader).
Chay:
    python pilot_gpu.py --size 352 --batch-sizes 8 16 32 --n-train 1450
Ket qua in ra bang va luu vao pilot_results.csv.

Muon do model khac: sua ham build_model() (vi du import model cua nhom).
"""
import argparse
import csv
import gc
import time

import torch
import torch.nn as nn
import torch.nn.functional as F


def block(i, o):
    return nn.Sequential(
        nn.Conv2d(i, o, 3, padding=1, bias=False), nn.BatchNorm2d(o), nn.ReLU(inplace=True),
        nn.Conv2d(o, o, 3, padding=1, bias=False), nn.BatchNorm2d(o), nn.ReLU(inplace=True),
    )


class UNet(nn.Module):
    def __init__(self, c=64):
        super().__init__()
        ch = [c, c * 2, c * 4, c * 8, c * 16]
        self.enc = nn.ModuleList([block(3, ch[0])] + [block(ch[i], ch[i + 1]) for i in range(4)])
        self.up = nn.ModuleList([nn.ConvTranspose2d(ch[i + 1], ch[i], 2, stride=2) for i in range(4)])
        self.dec = nn.ModuleList([block(ch[i] * 2, ch[i]) for i in range(4)])
        self.head = nn.Conv2d(ch[0], 1, 1)

    def forward(self, x):
        skips = []
        for i, e in enumerate(self.enc):
            x = e(x)
            if i < 4:
                skips.append(x)
                x = F.max_pool2d(x, 2)
        for i in reversed(range(4)):
            x = self.up[i](x)
            x = self.dec[i](torch.cat([x, skips[i]], 1))
        return self.head(x)


def build_model():
    # Thay bang model that cua nhom (PraNet, Polyp-PVT, ...) khi can.
    return UNet(64)


def loss_fn(logits, y):
    bce = F.binary_cross_entropy_with_logits(logits, y)
    p = torch.sigmoid(logits)
    inter = (p * y).sum((1, 2, 3))
    dice = 1 - (2 * inter + 1) / (p.sum((1, 2, 3)) + y.sum((1, 2, 3)) + 1)
    return bce + dice.mean()


def run(bs, amp, channels_last, size, iters, warmup, n_train):
    dev = "cuda"
    model = build_model().to(dev)
    if channels_last:
        model = model.to(memory_format=torch.channels_last)
    opt = torch.optim.AdamW(model.parameters(), lr=1e-4)
    scaler = torch.amp.GradScaler("cuda", enabled=amp)
    x = torch.randn(bs, 3, size, size, device=dev)
    y = (torch.rand(bs, 1, size, size, device=dev) > 0.5).float()
    if channels_last:
        x = x.contiguous(memory_format=torch.channels_last)

    def step():
        opt.zero_grad(set_to_none=True)
        with torch.autocast("cuda", dtype=torch.float16, enabled=amp):
            loss = loss_fn(model(x).float(), y)
        scaler.scale(loss).backward()
        scaler.step(opt)
        scaler.update()

    torch.cuda.empty_cache()
    torch.cuda.reset_peak_memory_stats()
    for _ in range(warmup):
        step()
    torch.cuda.synchronize()
    t0 = time.perf_counter()
    for _ in range(iters):
        step()
    torch.cuda.synchronize()
    dt = time.perf_counter() - t0

    img_s = bs * iters / dt
    return {
        "batch": bs,
        "amp": amp,
        "channels_last": channels_last,
        "ms_per_iter": round(1000 * dt / iters, 1),
        "img_per_s": round(img_s, 1),
        "peak_alloc_GB": round(torch.cuda.max_memory_allocated() / 1e9, 2),
        "peak_reserved_GB": round(torch.cuda.max_memory_reserved() / 1e9, 2),
        "epoch_s_est": round(n_train / img_s, 1),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--size", type=int, default=352, help="chia het cho 16")
    ap.add_argument("--batch-sizes", type=int, nargs="+", default=[4, 8, 16, 32])
    ap.add_argument("--iters", type=int, default=30)
    ap.add_argument("--warmup", type=int, default=5)
    ap.add_argument("--n-train", type=int, default=1450, help="so anh train de uoc tinh epoch")
    ap.add_argument("--out", default="pilot_results.csv")
    ap.add_argument("--mem-frac", type=float, default=0.9,
                    help="gioi han VRAM PyTorch duoc dung; vuot qua se bao OOM thay vi "
                         "tran sang RAM he thong (Windows sysmem fallback, rat cham)")
    a = ap.parse_args()

    assert torch.cuda.is_available(), "Khong thay GPU (kiem tra driver / PyTorch CUDA)"
    props = torch.cuda.get_device_properties(0)
    print(f"GPU: {props.name} | VRAM {props.total_memory / 1e9:.1f} GB | "
          f"torch {torch.__version__} | CUDA {torch.version.cuda}")
    torch.backends.cudnn.benchmark = True
    torch.cuda.set_per_process_memory_fraction(a.mem_frac, 0)

    rows = []
    for amp, cl in [(False, False), (True, False), (True, True)]:
        for bs in a.batch_sizes:
            print(f"-> dang do batch={bs} amp={amp} channels_last={cl} ...", flush=True)
            try:
                r = run(bs, amp, cl, a.size, a.iters, a.warmup, a.n_train)
            except torch.cuda.OutOfMemoryError:
                r = {"batch": bs, "amp": amp, "channels_last": cl, "ms_per_iter": "OOM",
                     "img_per_s": "OOM", "peak_alloc_GB": "OOM", "peak_reserved_GB": "OOM",
                     "epoch_s_est": "OOM"}
            gc.collect()
            torch.cuda.empty_cache()
            rows.append(r)
            print(r)

    with open(a.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"\nDa luu {a.out}")


if __name__ == "__main__":
    main()
