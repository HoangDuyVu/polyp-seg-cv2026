"""Evaluation protocol of the paper and the validation routine used for checkpoint selection.

Test protocol (``evaluate``): every test image is resized to one or more square sizes;
each logit map is resized bilinearly to the native ground-truth size, logits are
averaged over sizes, and the prediction is ``logit >= 0`` (probability 0.5). The metric
is the foreground Dice ``2|P n G| / (|P| + |G|)`` per image, averaged per dataset; the
*mean Dice* is the unweighted mean over the five test sets. No flipping or other
test-time augmentation is used.

Validation routine (``polyp_pvt_validation``): the released Polyp-PVT ``test()``
function, which scores a min-max normalized probability map with a smoothed soft Dice
at 352 x 352. It is used unchanged on the internal validation split for checkpoint
selection so that the selected epochs are those of the paper.
"""
from __future__ import annotations

from collections import defaultdict

import numpy as np
import torch

from .data import TEST_SETS, EvaluationSet, ValidationSet, load_image
from .models.decoder import resize

__all__ = ["POLICIES", "STAGES", "dice_iou", "evaluate", "summarize", "polyp_pvt_validation"]

POLICIES = {"352": (352,), "352/448": (352, 448), "256/352/448": (256, 352, 448)}
STAGES = {"coarse": 0, "final": -1}


def dice_iou(pred: np.ndarray, gt: np.ndarray) -> tuple[float, float, int, int, int]:
    tp = int((pred & gt).sum())
    fp = int((pred & ~gt).sum())
    area = int(gt.sum())
    return 2 * tp / max(1, area + tp + fp), tp / max(1, area + fp), tp, fp, area


@torch.inference_mode()
def evaluate(model: torch.nn.Module, data_root, device: str = "cuda",
             policies: dict = POLICIES, stages: dict = STAGES, datasets=tuple(TEST_SETS),
             progress: bool = False) -> list[dict]:
    """Per-image Dice and IoU for every (stage, policy) on the five test sets."""
    model.eval()
    sizes = sorted({s for p in policies.values() for s in p})
    records = []
    data = EvaluationSet(data_root, datasets)
    for index, (dataset, name, image_path, gt) in enumerate(data):
        maps = {}
        for size in sizes:
            outputs = model(load_image(image_path, size)[None].to(device))
            for stage, k in stages.items():
                maps[stage, size] = resize(outputs[k].float(), gt.shape)[0, 0].cpu().numpy()
        for stage in stages:
            for mode, combo in policies.items():
                logits = sum(maps[stage, s] for s in combo) / len(combo)
                if not np.isfinite(logits).all():
                    raise FloatingPointError(f"non-finite logits for {dataset}/{name}")
                dice, iou, tp, fp, area = dice_iou(logits >= 0, gt)
                records.append(dict(dataset=dataset, image=name, stage=stage, policy=mode,
                                    dice=dice, iou=iou, tp=tp, fp=fp, area=area, pixels=gt.size))
        if progress and (index + 1) % 100 == 0:
            print(f"evaluated {index + 1}/{len(data)} images", flush=True)
    return records


def summarize(records: list[dict]) -> dict:
    """Per-dataset mean Dice/IoU (%) and their unweighted mean over datasets, per stage and policy."""
    groups: dict = defaultdict(lambda: defaultdict(list))
    for r in records:
        groups[r["stage"], r["policy"]][r["dataset"]].append((r["dice"], r["iou"]))
    summary = {}
    for (stage, policy), per_dataset in groups.items():
        entry = {}
        for dataset in TEST_SETS:
            if dataset in per_dataset:
                values = np.asarray(per_dataset[dataset])
                entry[dataset] = dict(dice=100 * values[:, 0].mean(), iou=100 * values[:, 1].mean(),
                                      images=len(values))
        entry["mean"] = dict(dice=float(np.mean([v["dice"] for v in entry.values()])),
                             iou=float(np.mean([v["iou"] for v in entry.values()])))
        summary[f"{stage}/{policy}"] = entry
    return summary


@torch.inference_mode()
def polyp_pvt_validation(model: torch.nn.Module, validation: ValidationSet, device: str = "cuda") -> float:
    """Mean validation score of the released Polyp-PVT ``test()`` routine (final output c3).

    Per image: sigmoid of the logits resized to the ground-truth size, min-max
    normalized; soft Dice with smoothing 1 against the ground truth scaled to [0, 1];
    each score rounded to four decimals, as in the released code.
    """
    model.eval()
    total = 0.0
    for image, gt in validation:
        logits = resize(model(image.to(device))[-1], gt.shape)
        res = logits.sigmoid().cpu().numpy().squeeze()
        res = (res - res.min()) / (res.max() - res.min() + 1e-8)
        dice = (2 * (res * gt).sum() + 1) / (res.sum() + gt.sum() + 1)
        total += float(f"{dice:.4f}")
    return total / len(validation)
