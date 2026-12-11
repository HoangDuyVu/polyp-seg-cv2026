"""Giao diện chung của engine suy luận."""
from __future__ import annotations

from pathlib import Path
from typing import Optional

import numpy as np

STAGES = ("c0", "c1", "c2", "c3")
# Model không có tầng trung gian (Polyp-PVT) chỉ trả một mask: đầu ra cuối.
FINAL_ONLY = ("final",)


class ModelNotReady(Exception):
    """Model đang nạp, chưa cấu hình, hoặc tiến trình model đã dừng (HTTP 503)."""


class EngineError(Exception):
    """Lỗi khi suy luận, ví dụ hết VRAM (HTTP 503)."""


class Engine:
    name = "base"

    def start(self) -> None:
        pass

    def stop(self) -> None:
        pass

    def device(self) -> str:
        raise NotImplementedError

    def gpu_info(self) -> Optional[dict]:
        return None

    def model_status(self, model_id: str) -> str:
        """'ready' | 'loading' | 'error'."""
        raise NotImplementedError

    def model_detail(self, model_id: str) -> dict:
        """Thông tin thêm: checkpoint, sha256, epoch, lỗi nạp (nếu có)."""
        return {}

    def predict(self, image_path: Path, model_id: str, mask_path: Optional[Path]) -> tuple[np.ndarray, float]:
        """Trả (masks bool [K, H, W], thời gian suy luận ms). K = 4 (c0..c3) hoặc 1 (chỉ đầu ra cuối)."""
        raise NotImplementedError
