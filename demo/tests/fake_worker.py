"""Worker giả nói đúng giao thức của model_worker.py, để test TorchEngine mà không cần GPU."""
import argparse
import json
import sys

import cv2
import numpy as np

parser = argparse.ArgumentParser()
parser.add_argument("--model")
parser.add_argument("--team-root")
parser.add_argument("--sizes")
args = parser.parse_args()
print("dòng rác không phải JSON", flush=True)
if args.model == "broken":
    print(json.dumps(dict(event="error", error="ValueError: không nạp được")), flush=True)
    sys.exit(1)
print(json.dumps(dict(event="ready", model=args.model, checkpoint="x.pt", sha256="abc", epoch=47,
                      gpu=dict(name="Fake GPU", vram_total_mb=8000, vram_used_mb=1000))), flush=True)
for line in sys.stdin:
    request = json.loads(line)
    if request.get("cmd") == "quit":
        break
    if request.get("cmd") == "gpu":
        print(json.dumps(dict(event="gpu", gpu=dict(name="Fake GPU", vram_total_mb=8000, vram_used_mb=2000))), flush=True)
        continue
    image = cv2.imread(request["image"])
    if image is None:
        print(json.dumps(dict(id=request["id"], ok=False, oom=False, error="ValueError: ảnh hỏng")), flush=True)
        continue
    masks = np.zeros((4, *image.shape[:2]), np.uint8)
    masks[:, 2:6, 3:9] = 1
    np.save(request["out"], masks)
    print(json.dumps(dict(id=request["id"], ok=True, time_ms=12.5, shape=list(image.shape[:2]))), flush=True)
