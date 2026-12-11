"""Kiểm chứng engine thật: Dice của demo phải khớp Dice nhóm đã ghi cho các ca định tính của paper.

Chạy từ gốc repo, trên máy có GPU và checkpoint:
    python -m demo.tools.verify_models

Với mỗi ảnh mẫu có `recorded_dice_352_448` trong samples/manifest.json, script chạy model qua đúng đường mà server dùng
(TorchEngine -> model_worker.py) và so Dice của đầu ra cuối c3 với giá trị đã ghi.

Nguồn số đã ghi (đầu ra cuối, test 352/448, ngưỡng 0.5):
  scope, pranet, polyp-pvt: results/qualitative-two-scale-v1/{,v2/}<model>.json (cùng đường code với Hình 3)
  pvt-pranet: results/A-Honly-best-vs-last-2026-11-24/per-image.csv (A-best, final, 352/448, 0.5)
"""
from __future__ import annotations

import json
import sys
import time

import cv2

from demo.backend.config import load_config
from demo.backend.engines.base import STAGES
from demo.backend.engines.torch_engine import TorchEngine
from demo.backend.postprocess import binarize_gt, dice

TOLERANCE = 1e-4


def main() -> int:
    # Console Windows mặc định cp1252, không in được tiếng Việt có dấu.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    config = load_config()
    torch_config = config["torch"]
    model_ids = [m["id"] for m in config["models"]]
    engine = TorchEngine(model_ids, torch_config["python"], torch_config["team_root"],
                         list(torch_config.get("sizes", [352, 448])), config["log_dir"])
    engine.start()
    failures = 0
    try:
        deadline = time.time() + 600
        while time.time() < deadline and any(engine.model_status(m) == "loading" for m in model_ids):
            time.sleep(1)
        for model_id in model_ids:
            print(f"[{model_id}] {engine.model_status(model_id)} {json.dumps(engine.model_detail(model_id))}")
        folder = config["samples_dir"]
        entries = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
        print(f"\n{'model':8}{'sample':16}{'recorded':>10}{'demo c3':>10}{'diff':>10}   c0..c3 (demo)   ms")
        for model_id in model_ids:
            if engine.model_status(model_id) != "ready":
                print(f"{model_id}: KHÔNG NẠP ĐƯỢC, xem demo/logs/worker-{model_id}.log")
                failures += 1
                continue
            for entry in entries:
                recorded = (entry.get("recorded_dice_352_448") or {}).get(model_id)
                if recorded is None or not entry.get("mask"):
                    continue
                gt = binarize_gt(cv2.imread(str(folder / entry["mask"]), cv2.IMREAD_GRAYSCALE))
                masks, time_ms = engine.predict(folder / entry["image"], model_id, folder / entry["mask"])
                scores = [dice(mask, gt) for mask in masks]
                difference = scores[-1] - recorded
                ok = abs(difference) <= TOLERANCE
                failures += not ok
                stages = " ".join(f"{s:.4f}" for s in scores)
                print(f"{model_id:8}{entry['id']:16}{recorded:10.6f}{scores[-1]:10.6f}{difference:+10.6f}   "
                      f"{stages}   {time_ms:6.0f}  {'OK' if ok else 'LECH'}")
    finally:
        engine.stop()
    print("\nKET QUA:", "KHOP voi so da ghi cua nhom." if not failures else f"{failures} muc KHONG khop.")
    assert len(STAGES) == 4
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
