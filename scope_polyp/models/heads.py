"""Coarse heads mapping the 96-channel semantic feature S to the coarse logit map c0."""
from __future__ import annotations

import copy

import torch
from torch import nn

__all__ = ["LinearHead", "ResidualSemanticHead", "FoldedResidualSemanticHead", "conv_bn_relu"]


def conv_bn_relu(in_channels: int, out_channels: int, kernel_size: int = 1,
                 groups: int = 1) -> nn.Sequential:
    return nn.Sequential(
        nn.Conv2d(in_channels, out_channels, kernel_size, padding=kernel_size // 2,
                  groups=groups, bias=False),
        nn.BatchNorm2d(out_channels),
        nn.ReLU())


class LinearHead(nn.Module):
    """The PraNet coarse head: a single 1x1 convolution (97 parameters for 96 channels)."""

    def __init__(self, in_channels: int = 96) -> None:
        super().__init__()
        self.classifier = nn.Conv2d(in_channels, 1, 1)

    def forward(self, s: torch.Tensor) -> torch.Tensor:
        return self.classifier(s)


class ResidualSemanticHead(nn.Module):
    """Residual semantic head (RSH) of SCOPE, in the parameterization used for training.

    ``c0 = q(H + phi([H, 0]))`` with ``H = Pi(S)``. ``Pi`` is a 1x1 projection to ``width``
    channels, ``phi`` a 3x3 depthwise and a 1x1 pointwise convolution over ``2 * width``
    channels (each followed by batch normalization and ReLU), and ``q`` a 1x1 classifier.
    The second half of the input to ``phi`` is a constant zero tensor: RSH is the
    low-level fusion head of the paper with its low-level input removed. Training and the
    released checkpoint use exactly this form. For inference the zero channels can be
    folded into the remaining weights with :meth:`fold`, which gives identical logits.
    """

    def __init__(self, in_channels: int = 96, width: int = 32) -> None:
        super().__init__()
        self.width = width
        self.projection = conv_bn_relu(in_channels, width)
        self.block = nn.Sequential(
            conv_bn_relu(2 * width, 2 * width, 3, groups=2 * width),
            conv_bn_relu(2 * width, width))
        self.classifier = nn.Conv2d(width, 1, 1)

    def forward(self, s: torch.Tensor) -> torch.Tensor:
        h = self.projection(s)
        return self.classifier(h + self.block(torch.cat((h, torch.zeros_like(h)), 1)))

    @torch.no_grad()
    def fold(self) -> "FoldedResidualSemanticHead":
        """Return an equivalent compact head for inference (batch-norm statistics frozen).

        In evaluation mode the depthwise branch of a zero channel outputs the constant
        ``relu(bn(0))``; its contribution through the pointwise convolution is a constant
        per output channel, which is absorbed into the running mean of the following
        batch normalization.
        """
        if self.training:
            raise RuntimeError("fold() requires eval mode (frozen batch-norm statistics)")
        w = self.width
        dw_conv, dw_bn, _ = self.block[0]
        pw_conv, pw_bn, _ = self.block[1]
        zero_out = torch.relu(dw_bn.bias[w:] - dw_bn.running_mean[w:] * dw_bn.weight[w:]
                              / torch.sqrt(dw_bn.running_var[w:] + dw_bn.eps))
        offset = pw_conv.weight[:, w:, 0, 0] @ zero_out

        folded = FoldedResidualSemanticHead(self.projection[0].in_channels, w).to(offset.device)
        folded.projection = copy.deepcopy(self.projection)
        folded.classifier = copy.deepcopy(self.classifier)
        f_dw_conv, f_dw_bn, _ = folded.block[0]
        f_pw_conv, f_pw_bn, _ = folded.block[1]
        f_dw_conv.weight.copy_(dw_conv.weight[:w])
        for name in ("weight", "bias", "running_mean", "running_var"):
            getattr(f_dw_bn, name).copy_(getattr(dw_bn, name)[:w])
            getattr(f_pw_bn, name).copy_(getattr(pw_bn, name))
        f_pw_conv.weight.copy_(pw_conv.weight[:, :w])
        f_pw_bn.running_mean.sub_(offset)
        return folded.eval()


class FoldedResidualSemanticHead(nn.Module):
    """Compact inference form of :class:`ResidualSemanticHead` (4,609 parameters at width 32)."""

    def __init__(self, in_channels: int = 96, width: int = 32) -> None:
        super().__init__()
        self.projection = conv_bn_relu(in_channels, width)
        self.block = nn.Sequential(conv_bn_relu(width, width, 3, groups=width),
                                   conv_bn_relu(width, width))
        self.classifier = nn.Conv2d(width, 1, 1)

    def forward(self, s: torch.Tensor) -> torch.Tensor:
        h = self.projection(s)
        return self.classifier(h + self.block(h))
