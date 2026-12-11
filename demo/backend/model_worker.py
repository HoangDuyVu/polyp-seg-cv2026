"""Tiến trình con chạy MỘT model của nhóm cho demo (SCOPE, PVT-PraNet, Polyp-PVT hoặc PraNet).

File này chạy bằng Python của môi trường train/eval của nhóm (venv trong pranet-reproduction),
KHÔNG phải Python của server. Nó không viết lại model hay tiền xử lý: nó gọi đúng các hàm
mà nhóm đã dùng để ra số trong paper (xem helpers/qualitative_cases_two_scale.py):

  pranet: helpers/baseline_two_scale_eval.load('pranet', results/stage1-controlled-seed42/r0)
  scope:  helpers/head_recipe_mechanism.new_official_model('F-honly-zero32', ...)
          + results/A-vs-Honly-long-multiscale-live-2026-11-24/Honly-best.pt (epoch 47)
  pvt-pranet: new_official_model('A-original', ...)  (head tuyến tính của PraNet trên PVTv2-B2, MS-100)
          + results/A-Honly-best-vs-last-2026-11-24/A-best.pt (epoch 94), như helpers/evaluate_AH_best_last.py
  polyp-pvt: helpers/baseline_two_scale_eval.PolypPVTSum (đánh giá P1 + P2 như code gốc)
          + results/polyp-pvt-official-recipe-v1/model_pth/PolypPVT/84PolypPVT-best.pth (MS-100)

Suy luận: resize ảnh về 352 và 448 bằng ManifestDataset của nhóm, forward, resize logits về
kích thước gốc (bilinear, align_corners=False), lấy trung bình logits, ngưỡng logit >= 0.
FP32, tắt TF32. Mỗi model một tiến trình vì hai nhánh code dùng hai bản `polyp_guidance` khác nhau.

Giao thức: mỗi dòng stdin là một JSON, mỗi dòng trả lời trên kênh riêng là một JSON.
  {"id": 1, "image": "<path>", "mask": "<path>|null", "out": "<path>.npy"}
      -> ghi mảng uint8 [K, H, W] (giá trị 0/1) vào `out`: K = 4 (c0..c3) với model có tầng,
         K = 1 (chỉ đầu ra cuối) với Polyp-PVT
  {"cmd": "gpu"}   -> thông tin VRAM
  {"cmd": "quit"}
"""
import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

STAGES = ("c0", "c1", "c2", "c3")
# Một số file của nhóm ghi cứng đường dẫn này (stage2_screen.py, pvt_official_recipe.py).
HARDCODED_ROOT = r"C:\Users\duong\pranet-reproduction"
# Model trên nhánh code PVT của nhóm (head_recipe_mechanism): biến thể head + checkpoint.
RECIPE_MODELS = {
    "scope": ("F-honly-zero32", "results/A-vs-Honly-long-multiscale-live-2026-11-24/Honly-best.pt"),
    "pvt-pranet": ("A-original", "results/A-Honly-best-vs-last-2026-11-24/A-best.pt"),
}
POLYP_PVT_CHECKPOINT = "results/polyp-pvt-official-recipe-v1/model_pth/PolypPVT/84PolypPVT-best.pth"
MODELS = ("scope", "pvt-pranet", "polyp-pvt", "pranet")


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build(kind, root):
    """Trả về (model, Dataset, resize, info). Bám sát build() trong qualitative_cases_two_scale.py."""
    import torch

    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    torch.backends.cudnn.benchmark = False
    sys.path.insert(0, str(root / "helpers"))
    if kind in ("pranet", "polyp-pvt"):
        import baseline_two_scale_eval as b
        from torch.nn.functional import interpolate

        def resize(z, shape):
            return interpolate(z, size=shape, mode="bilinear", align_corners=False)

        if kind == "pranet":
            folder = b.CTRL / "r0"
            model, digest = b.load("pranet", folder)
            done = json.loads((folder / "COMPLETE.json").read_text())
            info = dict(checkpoint=str(folder / "best.pth"), sha256=digest, epoch=done.get("selected_epoch"))
            return model, b.ManifestDataset, resize, info
        # Bám sát build('pvt') trong qualitative_cases_two_scale.py: file là state_dict trần.
        path = root / POLYP_PVT_CHECKPOINT
        model = b.PolypPVTSum()
        model.model.load_state_dict(torch.load(path, map_location="cpu", weights_only=True), strict=True)
        info = dict(checkpoint=str(path), sha256=sha256(path), epoch=84)
        return model.cuda().eval(), b.ManifestDataset, resize, info

    import head_recipe_mechanism as recipe

    variant, checkpoint = RECIPE_MODELS[kind]
    path = root / checkpoint
    ck = torch.load(path, map_location="cpu", weights_only=True)
    model = recipe.new_official_model(variant, recipe.upstream_code())
    model.load_state_dict(ck["model"], strict=True)
    model = model.cuda().eval()
    info = dict(checkpoint=str(path), sha256=sha256(path), epoch=ck["epoch"], validation=ck.get("validation"))
    return model, recipe.study.ManifestDataset, recipe.ablation.screen.resize, info


def gpu_info(torch):
    if not torch.cuda.is_available():
        return None
    free, total = torch.cuda.mem_get_info()
    return dict(name=torch.cuda.get_device_name(0), vram_total_mb=total // 2**20,
                vram_used_mb=(total - free) // 2**20)


def predict(model, Dataset, resize, request, sizes):
    import numpy as np
    import torch
    from PIL import Image

    image = request["image"]
    with Image.open(image) as source:
        shape = (source.height, source.width)
    mask, temporary = request.get("mask"), None
    if not mask:
        # ManifestDataset cần một file mask cùng kích thước; ảnh tải lên không có GT nên tạo mask rỗng.
        temporary = request["out"] + ".mask.png"
        Image.new("L", (shape[1], shape[0]), 0).save(temporary)
        mask = temporary
    try:
        rows = [dict(dataset="demo", image=image, mask=mask, split="val")]
        total = None
        torch.cuda.synchronize()
        start = time.perf_counter()
        with torch.inference_mode():
            for size in sizes:
                x = Dataset(rows, "val", size)[0][0][None].cuda()
                outputs = model(x)
                if not isinstance(outputs, (tuple, list)):
                    outputs = [outputs]  # Polyp-PVT: một bản đồ logits cuối (P1 + P2)
                if len(outputs) not in (1, len(STAGES)):
                    raise ValueError(f"model phải trả 1 hoặc {len(STAGES)} đầu ra, nhận {len(outputs)}")
                maps = [resize(z, shape)[0, 0].float().cpu().numpy() for z in outputs]
                total = maps if total is None else [a + b for a, b in zip(total, maps)]
        torch.cuda.synchronize()
        seconds = time.perf_counter() - start
        logits = [z / len(sizes) for z in total]
        if not all(np.isfinite(z).all() for z in logits):
            raise ValueError("logits không hữu hạn")
        masks = np.stack([z >= 0 for z in logits]).astype(np.uint8)  # xác suất 0.5
        np.save(request["out"], masks)
        return dict(time_ms=seconds * 1000, shape=list(shape), outputs=len(logits))
    finally:
        if temporary and os.path.exists(temporary):
            os.remove(temporary)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True, choices=MODELS)
    parser.add_argument("--team-root", required=True)
    parser.add_argument("--sizes", default="352,448")
    args = parser.parse_args()

    # Kênh giao thức riêng; mọi print của code nhóm chuyển sang stderr để không làm hỏng JSON.
    channel = os.fdopen(os.dup(sys.stdout.fileno()), "w", encoding="utf-8", buffering=1)
    sys.stdout = sys.stderr

    def send(message):
        channel.write(json.dumps(message) + "\n")
        channel.flush()

    try:
        root = Path(args.team_root)
        if root.name != "pranet-reproduction" or not (root / "helpers").is_dir():
            raise ValueError(f"team_root không hợp lệ: {root}")
        if args.model in RECIPE_MODELS and os.path.normcase(str(root)) != os.path.normcase(HARDCODED_ROOT):
            raise ValueError("Code SCOPE của nhóm ghi cứng đường dẫn " + HARDCODED_ROOT +
                             "; team_root phải trỏ đúng thư mục đó.")
        # baseline_two_scale_eval dùng Path.home()/'pranet-reproduction'.
        os.environ["USERPROFILE"] = os.environ["HOME"] = str(root.parent)
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        sizes = [int(s) for s in args.sizes.split(",")]
        import torch

        if not torch.cuda.is_available():
            raise RuntimeError("Không thấy GPU CUDA; code eval của nhóm yêu cầu cuda.")
        model, Dataset, resize, info = build(args.model, root)
    except BaseException as error:  # báo lỗi nạp model cho server rồi thoát
        send(dict(event="error", error=f"{type(error).__name__}: {error}"))
        raise

    send(dict(event="ready", model=args.model, sizes=sizes, gpu=gpu_info(torch), **info))
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        request = json.loads(line)
        if request.get("cmd") == "quit":
            break
        if request.get("cmd") == "gpu":
            send(dict(event="gpu", gpu=gpu_info(torch)))
            continue
        try:
            send(dict(id=request["id"], ok=True, **predict(model, Dataset, resize, request, sizes)))
        except Exception as error:
            oom = isinstance(error, torch.cuda.OutOfMemoryError)
            torch.cuda.empty_cache()
            send(dict(id=request.get("id"), ok=False, oom=oom, error=f"{type(error).__name__}: {error}"))


if __name__ == "__main__":
    main()
