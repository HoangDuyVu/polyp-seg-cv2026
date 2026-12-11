"""Train PVT-PraNet or SCOPE with the multi-scale recipe.

Examples
--------
    python tools/train.py configs/scope_ms100.yaml
    python tools/train.py configs/pvt_pranet_ms100.yaml --data-root D:/polyp --output-dir runs/a
    python tools/train.py configs/scope_ms100.yaml --epochs 1 --max-batches 2   # smoke test

Training resumes automatically from ``<output_dir>/last.pt``. The selected checkpoint is
``<output_dir>/best.pt``; export it with ``tools/export_checkpoint.py``.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scope_polyp.training import TrainConfig, train  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("config", help="YAML configuration (configs/*.yaml)")
    parser.add_argument("--data-root")
    parser.add_argument("--output-dir")
    parser.add_argument("--imagenet-weights")
    parser.add_argument("--epochs", type=int)
    parser.add_argument("--batch-size", type=int)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--num-workers", type=int)
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--max-batches", type=int, help="limit batches per epoch (smoke tests)")
    parser.add_argument("--no-verify-data", action="store_true", help="skip SHA-256 checks of the training pool")
    args = parser.parse_args()
    cfg = TrainConfig.from_yaml(
        args.config, data_root=args.data_root, output_dir=args.output_dir,
        imagenet_weights=args.imagenet_weights, epochs=args.epochs, batch_size=args.batch_size,
        seed=args.seed, num_workers=args.num_workers,
        verify_data=False if args.no_verify_data else None)
    summary = train(cfg, device=args.device, max_batches=args.max_batches)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
