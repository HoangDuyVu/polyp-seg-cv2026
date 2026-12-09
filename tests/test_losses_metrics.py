import pytest
import numpy as np
import torch
import torch.nn.functional as F

from scope_polyp.evaluation import dice_iou
from scope_polyp.losses import structure_loss


def reference_structure_loss(pred, mask):
    """Released PraNet/Polyp-PVT code, with the legacy ``reduce='none'`` argument spelled out."""
    weit = 1 + 5 * torch.abs(F.avg_pool2d(mask, kernel_size=31, stride=1, padding=15) - mask)
    wbce = F.binary_cross_entropy_with_logits(pred, mask, reduction="mean")  # reduce='none' -> True -> mean
    wbce = (weit * wbce).sum(dim=(2, 3)) / weit.sum(dim=(2, 3))
    pred = torch.sigmoid(pred)
    inter = ((pred * mask) * weit).sum(dim=(2, 3))
    union = ((pred + mask) * weit).sum(dim=(2, 3))
    wiou = 1 - (inter + 1) / (union - inter + 1)
    return (wbce + wiou).mean()


def test_structure_loss_matches_released_code():
    torch.manual_seed(0)
    pred = torch.randn(3, 1, 40, 40)
    mask = (torch.rand(3, 1, 40, 40) > 0.6).float()
    torch.testing.assert_close(structure_loss(pred, mask), reference_structure_loss(pred, mask))


def test_legacy_reduce_argument_means_mean():
    torch.manual_seed(0)
    pred, mask = torch.randn(2, 1, 8, 8), torch.rand(2, 1, 8, 8)
    with pytest.warns(UserWarning):
        legacy = F.binary_cross_entropy_with_logits(pred, mask, reduce="none")
    torch.testing.assert_close(legacy, F.binary_cross_entropy_with_logits(pred, mask))


def test_dice_iou():
    gt = np.zeros((4, 4), bool); gt[:2, :2] = True
    pred = np.zeros((4, 4), bool); pred[:2, :3] = True
    dice, iou, tp, fp, area = dice_iou(pred, gt)
    assert (tp, fp, area) == (4, 2, 4)
    assert dice == 8 / 10 and iou == 4 / 6
    empty = np.zeros((4, 4), bool)
    assert dice_iou(empty, empty)[0] == 0.0
