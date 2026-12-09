"""Verify the dataset layout and checksums, and fetch the ImageNet-1k PVTv2-B2 weights.

Examples
--------
    python tools/prepare_data.py --data-root data              # check data only
    python tools/prepare_data.py --data-root data --weights    # also download pretrained/pvt_v2_b2.pth

The data are the training and test sets released with PraNet (see README). Every
training-pool file is checked against ``splits/development_v1.csv`` and every test file
against ``splits/test_v1.csv``.
"""
import argparse
import csv
import hashlib
import shutil
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scope_polyp.checkpoints import HF_REPO_ID, IMAGENET_FILE  # noqa: E402
from scope_polyp.data import TEST_SETS, read_split, verify_split  # noqa: E402

IMAGENET_SHA256 = "80711cd1b37ffba12bec6c7a2a7c54efe2315ed635e6d2055fd51c3e909ede4d"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_test(data_root: Path) -> None:
    with open(ROOT / "splits" / "test_v1.csv", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    counts = Counter(r["dataset"] for r in rows)
    if dict(counts) != TEST_SETS:
        raise ValueError(f"test manifest counts {dict(counts)} differ from {TEST_SETS}")
    for r in rows:
        for key in ("image", "mask"):
            path = data_root / "TestDataset" / r["dataset"] / f"{key}s" / r[key]
            if not path.is_file():
                raise FileNotFoundError(path)
            if sha256(path) != r[f"{key}_sha256"]:
                raise ValueError(f"checksum mismatch: {path}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data-root", default="data")
    parser.add_argument("--weights", action="store_true", help="download the ImageNet PVTv2-B2 weights")
    args = parser.parse_args()
    data_root = Path(args.data_root)

    rows = read_split(data_root)
    verify_split(rows)
    print(f"training pool OK: {Counter(r.split for r in rows)}")
    check_test(data_root)
    print(f"test sets OK: {TEST_SETS}")

    if args.weights:
        from huggingface_hub import hf_hub_download
        target = ROOT / "pretrained" / "pvt_v2_b2.pth"
        target.parent.mkdir(exist_ok=True)
        shutil.copyfile(hf_hub_download(HF_REPO_ID, IMAGENET_FILE), target)
        if sha256(target) != IMAGENET_SHA256:
            raise ValueError("pvt_v2_b2.pth checksum mismatch")
        print(f"ImageNet weights OK: {target}")


if __name__ == "__main__":
    main()
