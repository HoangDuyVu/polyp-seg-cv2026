"""Datasets, splits and preprocessing.

Expected layout (the training and test sets released with PraNet)::

    <data_root>/TrainDataset/{images,masks}/            1,450 images (Kvasir-SEG + CVC-ClinicDB)
    <data_root>/TestDataset/<name>/{images,masks}/     Kvasir, CVC-ClinicDB, CVC-ColonDB,
                                                       ETIS-LaribPolypDB, CVC-300

The training pool is split at image level by ``splits/development_v1.csv`` into 1,305
training and 145 internal validation images. Test images are never used for training,
checkpoint selection or tuning.
"""
from __future__ import annotations

import csv
import hashlib
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from torch.utils.data import Dataset

__all__ = ["TEST_SETS", "IMAGENET_MEAN", "IMAGENET_STD", "SplitRow", "read_split",
           "test_pairs", "load_image", "TrainingSet", "ValidationSet", "EvaluationSet",
           "verify_split", "REPO_ROOT"]

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SPLIT = REPO_ROOT / "splits" / "development_v1.csv"
TEST_SETS = {"Kvasir": 100, "CVC-ClinicDB": 62, "CVC-300": 60, "CVC-ColonDB": 380,
             "ETIS-LaribPolypDB": 196}
IMAGENET_MEAN = torch.tensor([0.485, 0.456, 0.406])[:, None, None]
IMAGENET_STD = torch.tensor([0.229, 0.224, 0.225])[:, None, None]


@dataclass(frozen=True)
class SplitRow:
    image: Path
    mask: Path
    dataset: str
    split: str
    image_sha256: str
    mask_sha256: str


def read_split(data_root: str | Path, split_file: str | Path = DEFAULT_SPLIT) -> list[SplitRow]:
    """Read the development split; file names are relative to ``TrainDataset``."""
    root = Path(data_root) / "TrainDataset"
    with open(split_file, encoding="utf-8", newline="") as f:
        return [SplitRow(root / "images" / r["image"], root / "masks" / r["mask"], r["dataset"],
                         r["split"], r["image_sha256"], r["mask_sha256"]) for r in csv.DictReader(f)]


def verify_split(rows: list[SplitRow]) -> None:
    """Check that every file exists and matches the SHA-256 recorded in the split."""
    for row in rows:
        for path, expected in ((row.image, row.image_sha256), (row.mask, row.mask_sha256)):
            if not path.is_file():
                raise FileNotFoundError(path)
            if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                raise ValueError(f"checksum mismatch: {path}")


def test_pairs(data_root: str | Path, dataset: str) -> list[tuple[Path, Path]]:
    """Sorted (image, mask) pairs of one test set; basenames must match."""
    folder = Path(data_root) / "TestDataset" / dataset
    images = sorted(p for p in (folder / "images").iterdir() if p.suffix.lower() in (".png", ".jpg"))
    masks = sorted(p for p in (folder / "masks").iterdir() if p.suffix.lower() in (".png", ".tif"))
    if len(images) != TEST_SETS[dataset] or len(masks) != len(images):
        raise ValueError(f"{dataset}: expected {TEST_SETS[dataset]} image/mask pairs, "
                         f"found {len(images)} images and {len(masks)} masks")
    for image, mask in zip(images, masks):
        if image.stem != mask.stem:
            raise ValueError(f"{dataset}: unpaired files {image.name} / {mask.name}")
    return list(zip(images, masks))


def load_image(path: Path, size: int) -> torch.Tensor:
    """RGB image -> bilinear resize to ``size`` x ``size`` (PIL) -> ImageNet normalization."""
    with Image.open(path) as source:
        image = source.convert("RGB").resize((size, size), Image.Resampling.BILINEAR)
    x = torch.from_numpy(np.asarray(image, dtype=np.float32).copy()).permute(2, 0, 1) / 255
    return (x - IMAGENET_MEAN) / IMAGENET_STD


def _load_mask(path: Path) -> np.ndarray:
    with Image.open(path) as source:
        return np.asarray(source.convert("L"))


class TrainingSet(Dataset):
    """Training images at ``size`` (default 352), as in the released Polyp-PVT loader.

    No data augmentation. Masks are resized bilinearly and kept as soft values in [0, 1],
    exactly as the torchvision ``Resize`` + ``ToTensor`` pipeline of Polyp-PVT.
    """

    def __init__(self, rows: list[SplitRow], size: int = 352) -> None:
        self.rows = [r for r in rows if r.split == "train"]
        self.size = size

    def __len__(self) -> int:
        return len(self.rows)

    def __getitem__(self, index: int):
        row = self.rows[index]
        with Image.open(row.image) as image, Image.open(row.mask) as source:
            if image.size != source.size:
                raise ValueError(f"image/mask size mismatch: {row.image}")
            mask = source.convert("L").resize((self.size, self.size), Image.Resampling.BILINEAR)
        y = torch.from_numpy(np.asarray(mask, dtype=np.float32).copy())[None] / 255
        return load_image(row.image, self.size), y


class ValidationSet:
    """The 145 internal validation images for the Polyp-PVT validation routine."""

    def __init__(self, rows: list[SplitRow], size: int = 352) -> None:
        self.rows = [r for r in rows if r.split == "val"]
        self.size = size

    def __len__(self) -> int:
        return len(self.rows)

    def __iter__(self):
        for row in self.rows:
            gt = _load_mask(row.mask).astype(np.float32)
            yield load_image(row.image, self.size)[None], gt / (gt.max() + 1e-8)


class EvaluationSet:
    """Test images at several input sizes with binary ground truth at native resolution."""

    def __init__(self, data_root: str | Path, datasets=tuple(TEST_SETS)) -> None:
        self.items = [(name, image, mask) for name in datasets
                      for image, mask in test_pairs(data_root, name)]

    def __len__(self) -> int:
        return len(self.items)

    def __iter__(self):
        for name, image, mask in self.items:
            raw = _load_mask(mask)
            yield name, image.name, image, raw > (0 if raw.max() <= 1 else 128)
