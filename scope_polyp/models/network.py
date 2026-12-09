"""PraNet-style coarse-to-fine network with a PVTv2-B2 encoder (PVT-PraNet and SCOPE)."""
from __future__ import annotations

from pathlib import Path

import torch
from torch import nn

from .decoder import RFB, PartialDecoder, ReverseAttention, resize
from .heads import LinearHead, ResidualSemanticHead
from .pvtv2 import pvt_v2_b2

__all__ = ["CoarseToFineNet", "build_model", "MODEL_NAMES"]

MODEL_NAMES = ("pvt-pranet", "scope")
# Channel widths of the Res2Net-50 stages that the PraNet decoder was designed for.
PRANET_CHANNELS = (512, 1024, 2048)


class CoarseToFineNet(nn.Module):
    """Encoder, RFB + partial decoder, coarse head, and three reverse-attention stages.

    The PVTv2-B2 features at strides 8, 16 and 32 (128, 320 and 512 channels) are mapped
    by bias-free 1x1 convolutions to the Res2Net widths (512, 1024, 2048), so the PraNet
    decoder is used unchanged. ``forward`` returns the four logit maps ``(c0, c1, c2, c3)``
    resized to the input resolution; ``c0`` is the coarse and ``c3`` the final prediction.
    """

    def __init__(self, head: str = "linear", channel: int = 32, drop_path_rate: float = 0.1) -> None:
        super().__init__()
        self.encoder = pvt_v2_b2(drop_path_rate=drop_path_rate)
        self.adapters = nn.ModuleList(
            nn.Conv2d(c_in, c_out, 1, bias=False)
            for c_in, c_out in zip(self.encoder.embed_dims[1:], PRANET_CHANNELS))
        self.rfb2 = RFB(PRANET_CHANNELS[0], channel)
        self.rfb3 = RFB(PRANET_CHANNELS[1], channel)
        self.rfb4 = RFB(PRANET_CHANNELS[2], channel)
        self.decoder = PartialDecoder(channel)
        if head == "linear":
            self.head = LinearHead(self.decoder.out_channels)
        elif head == "rsh":
            self.head = ResidualSemanticHead(self.decoder.out_channels, width=32)
        else:
            raise ValueError(f"unknown coarse head {head!r}; expected 'linear' or 'rsh'")
        self.head_type = head
        self.ra4 = ReverseAttention(PRANET_CHANNELS[2], 256, 5, num_hidden=3, out_kernel=1)
        self.ra3 = ReverseAttention(PRANET_CHANNELS[1], 64, 3, num_hidden=2, out_kernel=3)
        self.ra2 = ReverseAttention(PRANET_CHANNELS[0], 64, 3, num_hidden=2, out_kernel=3)

    def forward(self, image: torch.Tensor) -> tuple[torch.Tensor, ...]:
        _, f2, f3, f4 = self.encoder(image)
        x2, x3, x4 = (adapter(f) for adapter, f in zip(self.adapters, (f2, f3, f4)))
        semantic = self.decoder(self.rfb4(x4), self.rfb3(x3), self.rfb2(x2))
        c0 = self.head(semantic)
        c1 = self.ra4(x4, c0)
        c2 = self.ra3(x3, c1)
        c3 = self.ra2(x2, c2)
        size = image.shape[-2:]
        return tuple(resize(c, size) for c in (c0, c1, c2, c3))

    def load_imagenet_encoder(self, path: str | Path) -> None:
        """Initialize the encoder from the ImageNet-1k PVTv2-B2 checkpoint (``pvt_v2_b2.pth``).

        Keys absent from the encoder (the classifier) are ignored, as in Polyp-PVT.
        """
        state = torch.load(path, map_location="cpu", weights_only=True)
        own = self.encoder.state_dict()
        matched = {k: v for k, v in state.items() if k in own}
        missing = sorted(set(own) - set(matched))
        if missing:
            raise KeyError(f"ImageNet checkpoint lacks encoder tensors: {missing[:5]}")
        self.encoder.load_state_dict(matched, strict=True)


def build_model(name: str) -> CoarseToFineNet:
    """``pvt-pranet`` (linear coarse head) or ``scope`` (residual semantic head)."""
    if name == "pvt-pranet":
        return CoarseToFineNet(head="linear")
    if name == "scope":
        return CoarseToFineNet(head="rsh")
    raise ValueError(f"unknown model {name!r}; expected one of {MODEL_NAMES}")
