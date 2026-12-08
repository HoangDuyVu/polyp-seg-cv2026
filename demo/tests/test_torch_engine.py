"""Test phần ống dẫn của TorchEngine (tiến trình con, giao thức JSON) bằng worker giả."""
import sys
import time
from pathlib import Path

import cv2
import numpy as np
import pytest

from demo.backend.engines import torch_engine
from demo.backend.engines.base import EngineError, ModelNotReady


def wait(engine, model_id):
    deadline = time.time() + 20
    while time.time() < deadline and engine.model_status(model_id) == "loading":
        time.sleep(0.05)
    return engine.model_status(model_id)


def test_worker_protocol(tmp_path, monkeypatch):
    monkeypatch.setattr(torch_engine, "WORKER", Path(__file__).parent / "fake_worker.py")
    engine = torch_engine.TorchEngine(["scope", "broken"], sys.executable, "unused", [352, 448], tmp_path / "logs")
    engine.start()
    try:
        assert wait(engine, "scope") == "ready"
        assert engine.model_detail("scope")["epoch"] == 47
        image = tmp_path / "a.png"
        cv2.imwrite(str(image), np.zeros((20, 30, 3), np.uint8))
        masks, time_ms = engine.predict(image, "scope", None)
        assert masks.shape == (4, 20, 30) and masks.dtype == bool and masks.sum() == 4 * 24 and time_ms == 12.5
        assert engine.gpu_info()["vram_used_mb"] == 2000
        with pytest.raises(EngineError):
            engine.predict(tmp_path / "missing.png", "scope", None)
        assert not list(engine.workdir.glob("*.npy"))  # file tạm đã được dọn
        assert wait(engine, "broken") == "error"
        assert "không nạp được" in engine.model_detail("broken")["error"]
        with pytest.raises(ModelNotReady):
            engine.predict(image, "broken", None)
    finally:
        engine.stop()
