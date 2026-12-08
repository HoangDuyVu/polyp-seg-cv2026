"""Đọc demo/config.yaml. Biến môi trường: DEMO_CONFIG (đường dẫn yaml khác), DEMO_ENGINE (mock|torch)."""
from __future__ import annotations

import os
from pathlib import Path

import yaml

DEMO_DIR = Path(__file__).resolve().parent.parent


def load_config() -> dict:
    path = Path(os.environ.get("DEMO_CONFIG") or DEMO_DIR / "config.yaml")
    with open(path, encoding="utf-8") as stream:
        config = yaml.safe_load(stream)
    config["engine"] = os.environ.get("DEMO_ENGINE") or config.get("engine", "mock")
    if config["engine"] not in ("mock", "torch"):
        raise ValueError(f"engine không hợp lệ: {config['engine']}")
    base = path.parent
    samples = Path(config.get("samples_dir", "samples"))
    config["samples_dir"] = samples if samples.is_absolute() else base / samples
    config["log_dir"] = base / "logs"
    config.setdefault("upload_max_mb", 10)
    return config
