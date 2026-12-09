"""PraNet decoder components: RFB, parallel partial decoder and reverse attention.

Adapted from PraNet (D.-P. Fan et al., "PraNet: Parallel Reverse Attention Network for
Polyp Segmentation", MICCAI 2020; https://github.com/DengPingFan/PraNet). Layer
definitions and the order of operations follow the released code; the partial decoder
returns the 96-channel semantic feature S so that the coarse head can be exchanged.
"""
from __future__ import annotations

import torch
import torch.nn.functional as F
from torch import nn

__all__ = ["BasicConv2d", "RFB", "PartialDecoder", "ReverseAttention", "resize"]


def resize(x: torch.Tensor, size) -> torch.Tensor:
    """Bilinear resize with ``align_corners=False`` (used for every logit map)."""
    return F.interpolate(x, size=tuple(size), mode="bilinear", align_corners=False)


class BasicConv2d(nn.Module):
    """Convolution followed by batch normalization (no activation, as in PraNet)."""

    def __init__(self, in_planes: int, out_planes: int, kernel_size, stride=1, padding=0,
                 dilation=1) -> None:
        super().__init__()
        self.conv = nn.Conv2d(in_planes, out_planes, kernel_size, stride=stride,
                              padding=padding, dilation=dilation, bias=False)
        self.bn = nn.BatchNorm2d(out_planes)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.bn(self.conv(x))


class RFB(nn.Module):
    """Receptive field block (``RFB_modified`` in PraNet)."""

    def __init__(self, in_channel: int, out_channel: int) -> None:
        super().__init__()
        self.relu = nn.ReLU(True)

        def branch(k: int, d: int) -> nn.Sequential:
            return nn.Sequential(
                BasicConv2d(in_channel, out_channel, 1),
                BasicConv2d(out_channel, out_channel, (1, k), padding=(0, k // 2)),
                BasicConv2d(out_channel, out_channel, (k, 1), padding=(k // 2, 0)),
                BasicConv2d(out_channel, out_channel, 3, padding=d, dilation=d))

        self.branch0 = nn.Sequential(BasicConv2d(in_channel, out_channel, 1))
        self.branch1 = branch(3, 3)
        self.branch2 = branch(5, 5)
        self.branch3 = branch(7, 7)
        self.conv_cat = BasicConv2d(4 * out_channel, out_channel, 3, padding=1)
        self.conv_res = BasicConv2d(in_channel, out_channel, 1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x_cat = self.conv_cat(torch.cat(
            (self.branch0(x), self.branch1(x), self.branch2(x), self.branch3(x)), 1))
        return self.relu(x_cat + self.conv_res(x))


class PartialDecoder(nn.Module):
    """Parallel partial decoder (``aggregation`` in PraNet) without its final 1x1 classifier.

    Takes the RFB outputs at strides 32, 16 and 8 and returns the 3*channel semantic
    feature S at stride 8.
    """

    def __init__(self, channel: int = 32) -> None:
        super().__init__()
        self.upsample = nn.Upsample(scale_factor=2, mode="bilinear", align_corners=True)
        self.conv_upsample1 = BasicConv2d(channel, channel, 3, padding=1)
        self.conv_upsample2 = BasicConv2d(channel, channel, 3, padding=1)
        self.conv_upsample3 = BasicConv2d(channel, channel, 3, padding=1)
        self.conv_upsample4 = BasicConv2d(channel, channel, 3, padding=1)
        self.conv_upsample5 = BasicConv2d(2 * channel, 2 * channel, 3, padding=1)
        self.conv_concat2 = BasicConv2d(2 * channel, 2 * channel, 3, padding=1)
        self.conv_concat3 = BasicConv2d(3 * channel, 3 * channel, 3, padding=1)
        self.conv4 = BasicConv2d(3 * channel, 3 * channel, 3, padding=1)
        self.out_channels = 3 * channel

    def forward(self, x1: torch.Tensor, x2: torch.Tensor, x3: torch.Tensor) -> torch.Tensor:
        up = self.upsample
        x2_1 = self.conv_upsample1(up(x1)) * x2
        x3_1 = self.conv_upsample2(up(up(x1))) * self.conv_upsample3(up(x2)) * x3
        x2_2 = self.conv_concat2(torch.cat((x2_1, self.conv_upsample4(up(x1))), 1))
        x3_2 = self.conv_concat3(torch.cat((x3_1, self.conv_upsample5(up(x2_2))), 1))
        return self.conv4(x3_2)


class ReverseAttention(nn.Module):
    """One reverse-attention refinement stage.

    ``c_next = c_prev + h(X * (1 - sigmoid(c_prev)))`` where ``c_prev`` is resized to the
    resolution of the encoder feature ``X``. ``h`` is a 1x1 projection, ``num_hidden``
    convolutions with ReLU, and a final convolution to one logit. PraNet uses
    (256 channels, three 5x5, 1x1 output) at stride 32 and (64 channels, two 3x3,
    3x3 output) at strides 16 and 8.
    """

    def __init__(self, in_channels: int, hidden: int, kernel_size: int, num_hidden: int,
                 out_kernel: int) -> None:
        super().__init__()
        layers = [BasicConv2d(in_channels, hidden, 1)]
        layers += [BasicConv2d(hidden, hidden, kernel_size, padding=kernel_size // 2)
                   for _ in range(num_hidden)]
        layers.append(BasicConv2d(hidden, 1, out_kernel, padding=out_kernel // 2))
        self.layers = nn.ModuleList(layers)

    def forward(self, feature: torch.Tensor, previous: torch.Tensor) -> torch.Tensor:
        crop = resize(previous, feature.shape[-2:])
        x = self.layers[0]((1 - crop.sigmoid()) * feature)
        for layer in self.layers[1:-1]:
            x = F.relu(layer(x))
        return self.layers[-1](x) + crop
