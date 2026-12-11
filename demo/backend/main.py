"""FastAPI của demo. Hợp đồng API: demo/design.md mục 3.

Chạy từ gốc repo:  python -m uvicorn demo.backend.main:app --port 8000
"""
from __future__ import annotations

import shutil
import tempfile
import threading
import uuid
from collections import OrderedDict
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

import cv2
import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response

from .config import DEMO_DIR, load_config
from .engines.base import FINAL_ONLY, STAGES, Engine, EngineError, ModelNotReady
from .postprocess import area_ratio, binarize_gt, dice, mask_to_contours
from .samples import SampleStore

DIST = DEMO_DIR / "frontend" / "dist"
CACHE_SIZE = 64


class State:
    config: dict
    engine: Engine
    samples: SampleStore
    models: "OrderedDict[str, dict]"
    cache: "OrderedDict[tuple, dict]"
    uploads: Path
    lock = threading.Lock()


state = State()


def build_engine(config: dict, model_ids: list[str]) -> Engine:
    if config["engine"] == "mock":
        from .engines.mock import MockEngine
        final_only = tuple(m["id"] for m in config["models"] if m.get("has_stages", True) is False)
        return MockEngine(model_ids, final_only)
    from .engines.torch_engine import TorchEngine
    torch_config = config.get("torch") or {}
    for key in ("python", "team_root"):
        if not torch_config.get(key):
            raise ValueError(f"config.yaml thiếu torch.{key}")
    return TorchEngine(model_ids, torch_config["python"], torch_config["team_root"],
                       list(torch_config.get("sizes", [352, 448])), config["log_dir"])


@asynccontextmanager
async def lifespan(app: FastAPI):
    state.config = load_config()
    state.models = OrderedDict((m["id"], m) for m in state.config["models"])
    state.samples = SampleStore(state.config["samples_dir"])
    state.cache = OrderedDict()
    state.uploads = Path(tempfile.mkdtemp(prefix="polyp-demo-upload-"))
    state.engine = build_engine(state.config, list(state.models))
    state.engine.start()
    yield
    state.engine.stop()
    shutil.rmtree(state.uploads, ignore_errors=True)


app = FastAPI(title="Polyp Segmentation Demo", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["*"], allow_headers=["*"])


@app.get("/api/health")
def health():
    engine = state.engine
    return dict(status="ok", engine=engine.name, device=engine.device(), gpu=engine.gpu_info(),
                models_loaded=[m for m in state.models if engine.model_status(m) == "ready"])


@app.get("/api/models")
def models():
    result = []
    for model_id, model in state.models.items():
        status, detail = state.engine.model_status(model_id), state.engine.model_detail(model_id)
        result.append(dict(id=model_id, name=model["name"], encoder=model.get("encoder", ""),
                           recipe=model.get("recipe", ""), note=model.get("note", ""),
                           paper_mean_dice=model.get("paper_mean_dice"),
                           has_stages=bool(model.get("has_stages", True)),
                           available=status == "ready", status=status,
                           checkpoint_sha256=detail.get("sha256"), checkpoint_epoch=detail.get("epoch"),
                           error=detail.get("error")))
    return result


@app.get("/api/samples")
def samples():
    return state.samples.public()


def sample_or_404(sample_id: str) -> dict:
    item = state.samples.get(sample_id)
    if item is None:
        raise HTTPException(404, "Không tìm thấy ảnh mẫu.")
    return item


@app.get("/api/samples/{sample_id}/image")
def sample_image(sample_id: str):
    return FileResponse(sample_or_404(sample_id)["image_path"])


@app.get("/api/samples/{sample_id}/thumb")
def sample_thumb(sample_id: str):
    sample_or_404(sample_id)
    return Response(state.samples.thumb(sample_id), media_type="image/jpeg")


def parse_models(text: str) -> list[str]:
    ids = list(OrderedDict.fromkeys(part.strip() for part in text.split(",") if part.strip()))
    if not ids:
        raise HTTPException(400, "Chưa chọn model.")
    for model_id in ids:
        if model_id not in state.models:
            raise HTTPException(400, f"Model không hợp lệ: {model_id}")
    return ids


def save_upload(file: UploadFile) -> tuple[Path, int, int]:
    limit = int(state.config["upload_max_mb"] * 1024 * 1024)
    data = file.file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, f"Ảnh vượt quá {state.config['upload_max_mb']} MB.")
    # Giải mã (áp dụng hướng EXIF như trình duyệt) rồi lưu PNG không mất mát cho worker đọc.
    picture = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR) if data else None
    if picture is None:
        raise HTTPException(415, "File tải lên không phải ảnh hợp lệ (JPEG, PNG, BMP).")
    path = state.uploads / f"{uuid.uuid4().hex}.png"
    cv2.imwrite(str(path), picture)
    return path, picture.shape[1], picture.shape[0]


def stage_blocks(names: tuple, masks: np.ndarray, gt: Optional[np.ndarray]) -> dict:
    return {stage: dict(contours=mask_to_contours(mask), area_ratio=area_ratio(mask),
                        dice=dice(mask, gt) if gt is not None else None)
            for stage, mask in zip(names, masks)}


def run_model(model_id: str, image_path: Path, mask_path: Optional[Path], gt: Optional[np.ndarray],
              shape: tuple[int, int]) -> dict:
    try:
        with state.lock:  # mỗi lúc chỉ một lượt suy luận trên GPU
            masks, time_ms = state.engine.predict(image_path, model_id, mask_path)
    except (ModelNotReady, EngineError) as error:
        raise HTTPException(503, str(error))
    # Model có tầng trả c0..c3; model không có tầng (has_stages: false) chỉ trả đầu ra cuối.
    names = STAGES if state.models[model_id].get("has_stages", True) else FINAL_ONLY
    if masks.shape != (len(names), *shape):
        raise HTTPException(503, f"Kích thước mask không khớp: {masks.shape}, cần {(len(names), *shape)}")
    return dict(model=model_id, time_ms=round(time_ms, 1), final_stage=names[-1],
                stages=stage_blocks(names, masks, gt))


@app.post("/api/predict")
def predict(sample_id: Optional[str] = Form(None), file: Optional[UploadFile] = File(None),
            models: str = Form("scope")):
    if (sample_id is None) == (file is None):
        raise HTTPException(400, "Cần đúng một trong hai: sample_id hoặc file.")
    model_ids = parse_models(models)
    if sample_id is not None:
        item = sample_or_404(sample_id)
        image_path, mask_path = item["image_path"], item["mask_path"]
        width, height = item["width"], item["height"]
        gt = None
        if mask_path is not None:
            gt = binarize_gt(cv2.imread(str(mask_path), cv2.IMREAD_GRAYSCALE))
        results = []
        for model_id in model_ids:
            key = (sample_id, model_id)
            if key not in state.cache:
                block = run_model(model_id, image_path, mask_path, gt, (height, width))
                state.cache[key] = block
                while len(state.cache) > CACHE_SIZE:
                    state.cache.popitem(last=False)
            state.cache.move_to_end(key)
            results.append(state.cache[key])
        gt_block = None if gt is None else dict(contours=mask_to_contours(gt), area_ratio=area_ratio(gt))
        return dict(source="sample", sample_id=sample_id, image=dict(width=width, height=height),
                    gt=gt_block, results=results)
    image_path, width, height = save_upload(file)
    try:
        results = [run_model(model_id, image_path, None, None, (height, width)) for model_id in model_ids]
    finally:
        image_path.unlink(missing_ok=True)
    return dict(source="upload", sample_id=None, image=dict(width=width, height=height),
                gt=None, results=results)


@app.api_route("/api/{rest:path}", methods=["GET", "POST", "PUT", "DELETE"])
def api_not_found(rest: str):
    return JSONResponse({"detail": "Không có đường dẫn API này."}, status_code=404)


@app.get("/{path:path}")
def frontend(path: str):
    """Phục vụ bản build của React (demo/frontend/dist) nếu có."""
    if not (DIST / "index.html").exists():
        return JSONResponse({"detail": "Chưa build frontend. Chạy: cd demo/frontend && npm install && npm run build"})
    target = (DIST / path).resolve()
    if path and target.is_file() and DIST.resolve() in target.parents:
        return FileResponse(target)
    return FileResponse(DIST / "index.html")
