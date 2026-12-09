"""Segment one image or a folder of images with a released model.

    python tools/predict.py --release scope --input path/to/image.png --out predictions/

Writes one binary PNG mask per image at the input resolution (two-scale test 352/448,
threshold 0.5, final output c3).
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import torch
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scope_polyp.checkpoints import from_pretrained, load_release  # noqa: E402
from scope_polyp.data import load_image  # noqa: E402
from scope_polyp.models.decoder import resize  # noqa: E402


@torch.inference_mode()
def segment(model, path: Path, device: str, sizes=(352, 448)) -> np.ndarray:
    with Image.open(path) as image:
        shape = image.size[::-1]
    logits = sum(resize(model(load_image(path, s)[None].to(device))[-1], shape) for s in sizes) / len(sizes)
    return (logits[0, 0] >= 0).cpu().numpy()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--release", choices=["pvt-pranet", "scope"])
    source.add_argument("--checkpoint", help="release .safetensors file")
    parser.add_argument("--input", required=True, help="image file or folder")
    parser.add_argument("--out", default="predictions")
    parser.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    args = parser.parse_args()
    model = from_pretrained(args.release) if args.release else load_release(args.checkpoint)
    model.to(args.device).eval()
    inputs = Path(args.input)
    files = sorted(p for p in inputs.iterdir() if p.suffix.lower() in (".png", ".jpg", ".jpeg")) \
        if inputs.is_dir() else [inputs]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for path in files:
        mask = segment(model, path, args.device)
        Image.fromarray(mask.astype(np.uint8) * 255).save(out / f"{path.stem}.png")
        print(f"{path.name}: polyp area {100 * mask.mean():.2f}%")


if __name__ == "__main__":
    main()
