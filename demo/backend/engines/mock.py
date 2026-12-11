"""Engine mô phỏng: KHÔNG chạy model. Chỉ dùng để phát triển giao diện khi không có GPU/checkpoint.

Viền trả về là giả: với ảnh mẫu, nó làm méo mask ground truth; với ảnh tải lên, nó khoanh vùng
sáng nhất. Không được dùng kết quả của engine này cho bất kỳ số liệu hay hình minh hoạ nào.
"""
from __future__ import annotations

import hashlib
import time
from pathlib import Path
from typing import Optional

import cv2
import numpy as np

from ..postprocess import binarize_gt
from .base import FINAL_ONLY, STAGES, Engine


class MockEngine(Engine):
    name = "mock"

    def __init__(self, model_ids: list[str], final_only: tuple[str, ...] = ()):
        self.model_ids, self.final_only = model_ids, set(final_only)

    def device(self) -> str:
        return "cpu"

    def model_status(self, model_id: str) -> str:
        return "ready"

    def model_detail(self, model_id: str) -> dict:
        return {"checkpoint": None, "note": "mock"}

    def predict(self, image_path: Path, model_id: str, mask_path: Optional[Path]) -> tuple[np.ndarray, float]:
        start = time.perf_counter()
        seed = int(hashlib.sha256(f"{Path(image_path).name}|{model_id}".encode()).hexdigest()[:8], 16)
        rng = np.random.default_rng(seed)
        if mask_path is not None:
            base = binarize_gt(cv2.imread(str(mask_path), cv2.IMREAD_GRAYSCALE))
        else:
            base = self._bright_blob(cv2.imread(str(image_path), cv2.IMREAD_COLOR))
        height, width = base.shape
        scale = max(2.0, 0.012 * max(height, width)) * (2.2 if model_id == "pranet" else 1.0)
        masks = []
        for index in range(len(STAGES)):
            amount = scale * (len(STAGES) - index) / len(STAGES)  # c0 lệch nhiều nhất
            shift = rng.normal(0, amount, size=2)
            matrix = np.float32([[1, 0, shift[0]], [0, 1, shift[1]]])
            moved = cv2.warpAffine(base.astype(np.uint8), matrix, (width, height))
            kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * int(amount) + 1,) * 2)
            moved = cv2.dilate(moved, kernel) if rng.random() < 0.5 else cv2.erode(moved, kernel)
            masks.append(moved > 0)
        time.sleep(0.2)  # để giao diện kịp hiện trạng thái đang chạy
        if model_id in self.final_only:
            masks = masks[-1:]
        return np.stack(masks), (time.perf_counter() - start) * 1000

    @staticmethod
    def _bright_blob(image: np.ndarray) -> np.ndarray:
        gray = cv2.GaussianBlur(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY), (0, 0), max(3, image.shape[1] / 40))
        mask = (gray >= np.quantile(gray, 0.94)).astype(np.uint8)
        count, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
        if count <= 1:
            return np.zeros(gray.shape, bool)
        return labels == 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
