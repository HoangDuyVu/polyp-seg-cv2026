"""Hậu xử lý: mask -> viền đa giác, Dice, diện tích.

Dice và cách nhị phân hoá ground truth viết đúng theo evaluator của nhóm
(helpers/qualitative_cases_two_scale.py): gt = raw > (0 nếu max <= 1, ngược lại 128);
dice = 2*tp / max(1, |pred| + |gt|).
"""
from __future__ import annotations

import cv2
import numpy as np


def binarize_gt(raw: np.ndarray) -> np.ndarray:
    return raw > (0 if raw.max() <= 1 else 128)


def dice(pred: np.ndarray, gt: np.ndarray) -> float:
    tp = int((pred & gt).sum())
    return 2 * tp / max(1, int(pred.sum()) + int(gt.sum()))


def area_ratio(mask: np.ndarray) -> float:
    return float(mask.sum()) / mask.size


def mask_to_contours(mask: np.ndarray) -> list[list[list[int]]]:
    """Viền ngoài của từng vùng, toạ độ [x, y] theo pixel ảnh gốc, đã giản lược nhẹ."""
    contours, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    polygons = []
    for contour in contours:
        epsilon = max(0.5, 0.0015 * cv2.arcLength(contour, True))
        points = cv2.approxPolyDP(contour, epsilon, True).reshape(-1, 2)
        if len(points) >= 3:
            polygons.append([[int(x), int(y)] for x, y in points])
    return polygons
