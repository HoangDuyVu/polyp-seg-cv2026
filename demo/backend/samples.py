"""Ảnh mẫu của demo: samples/manifest.json + images/ + masks/."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Optional

import cv2

ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")


class SampleStore:
    def __init__(self, folder: Path):
        self.folder = Path(folder)
        self.items: dict[str, dict] = {}
        self.thumbs: dict[str, bytes] = {}
        manifest = self.folder / "manifest.json"
        if not manifest.exists():
            return
        for entry in json.loads(manifest.read_text(encoding="utf-8")):
            if not ID_PATTERN.match(entry["id"]):
                raise ValueError(f"id ảnh mẫu không hợp lệ: {entry['id']}")
            image = self.folder / entry["image"]
            mask = self.folder / entry["mask"] if entry.get("mask") else None
            picture = cv2.imread(str(image), cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
            if picture is None:
                raise ValueError(f"không đọc được ảnh mẫu: {image}")
            self.items[entry["id"]] = dict(entry, image_path=image, mask_path=mask,
                                           height=picture.shape[0], width=picture.shape[1])

    def get(self, sample_id: str) -> Optional[dict]:
        return self.items.get(sample_id) if ID_PATTERN.match(sample_id or "") else None

    def public(self) -> list[dict]:
        return [dict(id=key, dataset=item["dataset"], domain=item["domain"], width=item["width"],
                     height=item["height"], has_gt=item["mask_path"] is not None,
                     image_url=f"/api/samples/{key}/image", thumb_url=f"/api/samples/{key}/thumb",
                     note=item.get("note", ""), label=item.get("label", ""),
                     note_en=item.get("note_en") or item.get("note", ""),
                     label_en=item.get("label_en") or item.get("label", ""),
                     placeholder=bool(item.get("placeholder", False)))
                for key, item in self.items.items()]

    def thumb(self, sample_id: str) -> bytes:
        if sample_id not in self.thumbs:
            picture = cv2.imread(str(self.items[sample_id]["image_path"]),
                                 cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
            scale = 256 / max(picture.shape[:2])
            if scale < 1:
                picture = cv2.resize(picture, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
            self.thumbs[sample_id] = cv2.imencode(".jpg", picture, [cv2.IMWRITE_JPEG_QUALITY, 85])[1].tobytes()
        return self.thumbs[sample_id]
