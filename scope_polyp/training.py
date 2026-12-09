"""Multi-scale training recipe (MS-n) of the released Polyp-PVT code, used for PVT-PraNet and SCOPE.

Per batch of 16 images at 352 x 352, the batch is presented at 256, 352 and 448 pixels
(0.75, 1 and 1.25 times 352, rounded to multiples of 32; images and masks resized
bilinearly with ``align_corners=True``) with one AdamW update per size. The loss is the
unweighted sum of the structure loss over ``c0 .. c3``. Gradients are clamped element-wise
to [-0.5, 0.5]. The learning rate is constant (the released schedule decays only at epoch
200). There is no data augmentation. After every epoch the model is scored on the 145
internal validation images and the checkpoint with the strictly highest score is kept.
"""
from __future__ import annotations

import json
import random
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
import yaml
from torch.utils.data import DataLoader

from .data import TrainingSet, ValidationSet, read_split, verify_split
from .evaluation import polyp_pvt_validation
from .losses import deep_supervision_loss
from .models import build_model

__all__ = ["TrainConfig", "train", "seed_everything"]


@dataclass
class TrainConfig:
    model: str
    epochs: int
    data_root: str = "data"
    output_dir: str = "runs/experiment"
    imagenet_weights: str = "pretrained/pvt_v2_b2.pth"
    split_file: str = "splits/development_v1.csv"
    batch_size: int = 16
    train_size: int = 352
    scales: list = field(default_factory=lambda: [256, 352, 448])
    lr: float = 1e-4
    weight_decay: float = 1e-4
    grad_clip: float = 0.5
    seed: int = 42
    num_workers: int = 4
    cudnn_allow_tf32: bool = False
    matmul_allow_tf32: bool = False
    verify_data: bool = True

    @classmethod
    def from_yaml(cls, path: str | Path, **overrides) -> "TrainConfig":
        with open(path, encoding="utf-8") as f:
            values = yaml.safe_load(f)
        values.update({k: v for k, v in overrides.items() if v is not None})
        return cls(**values)


def seed_everything(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)


def _clamp_gradients(model: torch.nn.Module, value: float) -> None:
    for p in model.parameters():
        if p.grad is not None:
            p.grad.data.clamp_(-value, value)


def _save(path: Path, obj) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    torch.save(obj, tmp)
    tmp.replace(path)


def train(cfg: TrainConfig, device: str = "cuda", max_batches: int | None = None) -> dict:
    """Train ``cfg.model`` and return the training summary.

    Resumes automatically from ``<output_dir>/last.pt``. ``max_batches`` limits every epoch
    to that many batches (for smoke tests only).
    """
    out = Path(cfg.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "config.yaml").write_text(yaml.safe_dump(asdict(cfg), sort_keys=False), encoding="utf-8")
    torch.backends.cuda.matmul.allow_tf32 = cfg.matmul_allow_tf32
    torch.backends.cudnn.allow_tf32 = cfg.cudnn_allow_tf32
    seed_everything(cfg.seed)

    rows = read_split(cfg.data_root, cfg.split_file)
    if cfg.verify_data:
        verify_split(rows)
    train_set, val_set = TrainingSet(rows, cfg.train_size), ValidationSet(rows)
    if (len(train_set), len(val_set)) != (1305, 145):
        raise ValueError(f"unexpected split sizes {len(train_set)}/{len(val_set)}")
    loader = DataLoader(train_set, batch_size=cfg.batch_size, shuffle=True,
                        num_workers=cfg.num_workers, pin_memory=True,
                        generator=torch.Generator().manual_seed(cfg.seed))

    model = build_model(cfg.model)
    model.load_imagenet_encoder(cfg.imagenet_weights)
    model.to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=cfg.lr, weight_decay=cfg.weight_decay)

    history, best, start = [], -1.0, 1
    last = out / "last.pt"
    if last.exists():
        state = torch.load(last, map_location="cpu", weights_only=False)
        model.load_state_dict(state["model"])
        optimizer.load_state_dict(state["optimizer"])
        history, best, start = state["history"], state["best"], state["epoch"] + 1
        torch.set_rng_state(state["rng_cpu"])
        if torch.cuda.is_available() and state.get("rng_cuda") is not None:
            torch.cuda.set_rng_state_all(state["rng_cuda"])
        loader.generator.set_state(state["rng_loader"])
        print(f"resumed after epoch {state['epoch']} (best validation {best:.4f})", flush=True)

    for epoch in range(start, cfg.epochs + 1):
        model.train()
        t0, totals, n = time.time(), np.zeros(len(cfg.scales)), 0
        for batch, (images, masks) in enumerate(loader, 1):
            images, masks = images.to(device), masks.to(device)
            losses = []
            for size in cfg.scales:
                optimizer.zero_grad()
                if size == cfg.train_size:
                    x, y = images, masks
                else:
                    x, y = (F.interpolate(t, size=(size, size), mode="bilinear", align_corners=True)
                            for t in (images, masks))
                loss = deep_supervision_loss(model(x), y)
                if not torch.isfinite(loss):
                    raise FloatingPointError(f"non-finite loss at epoch {epoch}, batch {batch}, size {size}")
                loss.backward()
                _clamp_gradients(model, cfg.grad_clip)
                optimizer.step()
                losses.append(float(loss.detach()))
            totals += losses
            n += 1
            if batch == 1 or batch % 20 == 0 or batch == len(loader):
                print(f"epoch {epoch:3d}/{cfg.epochs} batch {batch:3d}/{len(loader)} "
                      f"loss {np.round(totals / n, 4).tolist()}", flush=True)
            if max_batches is not None and batch >= max_batches:
                break
        score = polyp_pvt_validation(model, val_set, device)
        record = dict(epoch=epoch, train_loss=(totals / n).tolist(), validation=score,
                      seconds=round(time.time() - t0, 1))
        history.append(record)
        if score > best:
            best = score
            _save(out / "best.pt", dict(model=model.state_dict(), epoch=epoch, validation=score,
                                        model_name=cfg.model))
        _save(last, dict(model=model.state_dict(), optimizer=optimizer.state_dict(), epoch=epoch,
                         history=history, best=best, rng_cpu=torch.get_rng_state(),
                         rng_cuda=torch.cuda.get_rng_state_all() if torch.cuda.is_available() else None,
                         rng_loader=loader.generator.get_state()))
        (out / "history.json").write_text(json.dumps(history, indent=2), encoding="utf-8")
        print(f"epoch {epoch:3d} validation {score:.4f} (best {best:.4f})", flush=True)

    selected = max(history, key=lambda r: r["validation"])  # earliest among ties, like the strict '>'
    summary = dict(model=cfg.model, epochs=cfg.epochs, selected_epoch=selected["epoch"],
                   validation=selected["validation"])
    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary
