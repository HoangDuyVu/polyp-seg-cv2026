"""Evaluate a checkpoint on the five test sets with the protocol of the paper.

Examples
--------
    # released checkpoints from the (private) Hugging Face repository
    python tools/evaluate.py --release scope --data-root data --out results/scope
    python tools/evaluate.py --release pvt-pranet --data-root data --out results/pvt-pranet --check

    # a local checkpoint (release .safetensors, or best.pt written by tools/train.py)
    python tools/evaluate.py --checkpoint runs/scope_ms100/best.pt --model scope --data-root data

Writes ``per-image.csv`` and ``summary.json`` to ``--out`` and prints the main table row
(final output, two-scale test 352/448, threshold 0.5). ``--check`` compares a released
checkpoint with the numbers reported in the paper (tolerance 0.01 points).
"""
import argparse
import csv
import json
import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scope_polyp.checkpoints import from_pretrained, load_release  # noqa: E402
from scope_polyp.data import TEST_SETS  # noqa: E402
from scope_polyp.evaluation import evaluate, summarize  # noqa: E402
from scope_polyp.models import build_model  # noqa: E402

# Table I of the paper: final output, 352/448, threshold 0.5 (foreground Dice, %).
PAPER = {
    "pvt-pranet": {"Kvasir": 92.83, "CVC-ClinicDB": 91.44, "CVC-300": 89.82, "CVC-ColonDB": 81.03,
                   "ETIS-LaribPolypDB": 79.73, "mean": 86.97},
    "scope": {"Kvasir": 92.66, "CVC-ClinicDB": 93.25, "CVC-300": 89.80, "CVC-ColonDB": 80.82,
              "ETIS-LaribPolypDB": 79.00, "mean": 87.11},
}


def load(args) -> torch.nn.Module:
    if args.release:
        return from_pretrained(args.release)
    path = Path(args.checkpoint)
    if path.suffix == ".safetensors":
        return load_release(path, args.model)
    if not args.model:
        raise SystemExit("--model is required for a .pt checkpoint")
    model = build_model(args.model)
    model.load_state_dict(torch.load(path, map_location="cpu", weights_only=True)["model"], strict=True)
    return model


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--release", choices=sorted(PAPER), help="released checkpoint on the Hub")
    source.add_argument("--checkpoint", help="local .safetensors or best.pt")
    parser.add_argument("--model", choices=sorted(PAPER), help="architecture of --checkpoint")
    parser.add_argument("--data-root", default="data")
    parser.add_argument("--out", default="results/eval")
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--check", action="store_true", help="compare with the paper (released checkpoints)")
    args = parser.parse_args()

    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    torch.backends.cudnn.benchmark = False
    model = load(args).to(args.device)
    records = evaluate(model, args.data_root, device=args.device, progress=True)
    summary = summarize(records)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "per-image.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    main_row = summary["final/352/448"]
    names = [*TEST_SETS, "mean"]
    print("final output, 352/448, threshold 0.5 (foreground Dice, %)")
    print("  ".join(f"{n:>17s}" for n in names))
    print("  ".join(f"{main_row[n]['dice']:17.2f}" for n in names))
    if args.check:
        name = args.release or args.model or getattr(model, "release_metadata", {}).get("model")
        diffs = {n: round(main_row[n]["dice"] - PAPER[name][n], 4) for n in names}
        ok = all(abs(d) <= 0.01 for d in diffs.values())
        print("paper check:", "PASS" if ok else "FAIL", diffs)
        if not ok:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
