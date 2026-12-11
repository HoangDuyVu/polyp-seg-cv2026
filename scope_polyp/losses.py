"""Structure loss of PraNet / Polyp-PVT."""
from __future__ import annotations

import torch
import torch.nn.functional as F

__all__ = ["structure_loss", "deep_supervision_loss"]


def structure_loss(pred: torch.Tensor, mask: torch.Tensor) -> torch.Tensor:
    """PraNet structure loss: boundary-weighted BCE plus weighted IoU (paper, Section III-C).

    The weighting of the BCE term has no effect in the released PraNet and Polyp-PVT code,
    which every run of the paper used: it calls
    ``binary_cross_entropy_with_logits(..., reduce='none')``.
    PyTorch interprets the legacy ``reduce`` argument as a boolean, so this evaluates to the
    *mean* (unweighted) BCE; the subsequent weighting by ``weit`` therefore leaves it
    unchanged. We reproduce that behaviour explicitly and keep the same arithmetic, so
    the loss values are identical to the original code.
    """
    weit = 1 + 5 * torch.abs(F.avg_pool2d(mask, kernel_size=31, stride=1, padding=15) - mask)
    bce = F.binary_cross_entropy_with_logits(pred, mask, reduction="mean")
    wbce = (weit * bce).sum(dim=(2, 3)) / weit.sum(dim=(2, 3))
    prob = torch.sigmoid(pred)
    inter = ((prob * mask) * weit).sum(dim=(2, 3))
    union = ((prob + mask) * weit).sum(dim=(2, 3))
    wiou = 1 - (inter + 1) / (union - inter + 1)
    return (wbce + wiou).mean()


def deep_supervision_loss(outputs, mask: torch.Tensor) -> torch.Tensor:
    """Unweighted sum of the structure loss over all predictions ``c0 .. c3``."""
    return sum(structure_loss(z, mask) for z in outputs)
