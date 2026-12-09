"""Export a training checkpoint to the release format (safetensors with metadata).

Examples
--------
    # best.pt written by tools/train.py
    python tools/export_checkpoint.py runs/scope_ms100/best.pt --model scope --out release/scope/model.safetensors

    # checkpoint of the original experiment scripts (key layout of the research code base)
    python tools/export_checkpoint.py Honly-best.pt --model scope --research --out release/scope/model.safetensors

``--research`` maps the research key layout to this package and drops only the documented
dead tensors (the unused stride-4 adapter and, for SCOPE, the zeroed low-level branch).
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scope_polyp.checkpoints import convert_research_state_dict, save_release  # noqa: E402
from scope_polyp.models import build_model  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("checkpoint")
    parser.add_argument("--model", required=True, choices=["pvt-pranet", "scope"])
    parser.add_argument("--out", required=True)
    parser.add_argument("--research", action="store_true", help="input uses the research key layout")
    args = parser.parse_args()

    source = Path(args.checkpoint)
    ck = torch.load(source, map_location="cpu", weights_only=True)
    state = ck["model"]
    dropped = []
    if args.research:
        state, dropped = convert_research_state_dict(state)
    model = build_model(args.model)
    model.load_state_dict(state, strict=True)
    metadata = dict(model=args.model, epoch=int(ck["epoch"]), validation=float(ck["validation"]),
                    source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                    format="scope_polyp/1")
    save_release(model, args.out, metadata)
    print(json.dumps(dict(out=args.out, parameters=sum(p.numel() for p in model.parameters()),
                          dropped_tensors=len(dropped), **metadata), indent=2))


if __name__ == "__main__":
    main()
