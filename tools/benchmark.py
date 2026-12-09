"""Parameters, FLOPs and inference speed of the released models.

    python tools/benchmark.py --release scope
    python tools/benchmark.py --model pvt-pranet          # random weights, same cost

Speed: batch 1, FP32 (TF32 disabled), network forward only; 50 warm-up passes, then the
median of 5 rounds of 100 synchronized passes. FLOPs: ``torch.utils.flop_counter``
(convolutions and matrix products; 2 FLOPs per multiply-add) for one pass.
"""
import argparse
import json
import statistics
import sys
import time
from pathlib import Path

import torch
import torch.nn.functional as F

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scope_polyp.checkpoints import from_pretrained  # noqa: E402
from scope_polyp.models import build_model  # noqa: E402


@torch.inference_mode()
def fps(model, sizes, device, rounds=5, n=100, warm=50) -> float:
    xs = [torch.randn(1, 3, s, s, device=device) for s in sizes]

    def once():
        outs = [model(x)[-1] for x in xs]
        shape = outs[-1].shape[-2:]
        return sum(F.interpolate(o, size=shape, mode="bilinear", align_corners=False) for o in outs)

    for _ in range(warm):
        once()
    torch.cuda.synchronize()
    values = []
    for _ in range(rounds):
        t = time.perf_counter()
        for _ in range(n):
            once()
        torch.cuda.synchronize()
        values.append(n / (time.perf_counter() - t))
    return statistics.median(values)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--release", choices=["pvt-pranet", "scope"])
    source.add_argument("--model", choices=["pvt-pranet", "scope"])
    parser.add_argument("--device", default="cuda")
    args = parser.parse_args()
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    model = (from_pretrained(args.release) if args.release else build_model(args.model)).to(args.device).eval()

    from torch.utils.flop_counter import FlopCounterMode
    report = dict(model=args.release or args.model, device=torch.cuda.get_device_name(),
                  parameters=sum(p.numel() for p in model.parameters()),
                  head_parameters=sum(p.numel() for p in model.head.parameters()))
    with torch.inference_mode():
        for size in (352, 448):
            counter = FlopCounterMode(display=False)
            with counter:
                model(torch.randn(1, 3, size, size, device=args.device))
            report[f"gflops_{size}"] = round(counter.get_total_flops() / 1e9, 2)
    report["fps_352"] = round(fps(model, [352], args.device), 1)
    report["fps_352_448"] = round(fps(model, [352, 448], args.device), 1)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
