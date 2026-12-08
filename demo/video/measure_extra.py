"""Exact Dice of SCOPE on the extra tutorial images, against the dataset's own masks.

The app shows no Dice for uploads (they have no ground truth), so the video quotes a Dice measured here,
with the same engine, sizes and post-processing as the server (backend.engines + backend.postprocess).
Also checks that the predicted area matches the area the app displayed during capture.

Run from the repo root, after pick_extra.py and capture_tutorial.mjs:
    python -m demo.video.measure_extra
Writes shots/tutorial/extra/measured.json.
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

import cv2

from demo.backend.config import load_config
from demo.backend.main import build_engine
from demo.backend.postprocess import area_ratio, binarize_gt, dice

HERE = Path(__file__).resolve().parent
EXTRA = HERE / "shots" / "tutorial" / "extra"


def main():
    steps = json.loads((HERE / "shots" / "tutorial" / "steps.json").read_text(encoding="utf-8"))
    items = json.loads((EXTRA / "extra.json").read_text(encoding="utf-8"))
    shown = {v["item"]["file"]: v for k, v in steps.items() if k.startswith("t21_extra_")}
    config = load_config()
    config["engine"] = "torch"
    engine = build_engine(config, ["scope"])
    engine.start()
    try:
        for _ in range(600):
            if engine.model_status("scope") != "loading":
                break
            time.sleep(0.5)
        if engine.model_status("scope") != "ready":
            raise SystemExit(f"SCOPE not ready: {engine.model_status('scope')}")
        out = {}
        for item in items:
            masks, _ = engine.predict(EXTRA / item["file"], "scope", None)
            pred = masks[-1]
            gt = binarize_gt(cv2.imread(str(EXTRA / item["mask"]), cv2.IMREAD_GRAYSCALE))
            app_area = float(re.search(r"([\d.]+)%", shown[item["file"]]["tileText"][2]).group(1))
            row = dict(dice=dice(pred, gt), area=area_ratio(pred) * 100, gt_area=area_ratio(gt) * 100, app_area=app_area)
            if abs(row["area"] - app_area) > 0.006:
                raise SystemExit(f"{item['file']}: area {row['area']:.2f}% differs from app {app_area}%")
            out[item["file"]] = row
            print(item["source"], {k: round(v, 4) for k, v in row.items()})
    finally:
        engine.stop()
    (EXTRA / "measured.json").write_text(json.dumps(out, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
