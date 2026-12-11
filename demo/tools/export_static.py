"""Export the real results of the 12 samples for the static results site (no server, no GPU needed to view).

Needs the demo server running with the torch engine:
    python -m uvicorn demo.backend.main:app --port 8000
Then:
    python demo/tools/export_static.py [--server http://127.0.0.1:8000]

Writes demo/frontend/static-public/data/: health.json, models.json, samples.json, predict/<id>.json,
images/<id>.jpg, thumbs/<id>.jpg. Every number on the static site comes from these files, i.e. from the
same API the live demo uses, so the two show identical Dice.
"""
from __future__ import annotations

import argparse
import io
import json
import shutil
import urllib.request
from datetime import date
from pathlib import Path

from PIL import Image

OUT = Path(__file__).resolve().parents[1] / "frontend" / "static-public" / "data"


def get(server: str, path: str, data: bytes | None = None, headers: dict | None = None) -> bytes:
    request = urllib.request.Request(server + path, data=data, headers=headers or {})
    with urllib.request.urlopen(request, timeout=300) as response:
        return response.read()


def get_json(server, path, **kw):
    return json.loads(get(server, path, **kw).decode("utf-8"))


def form(fields: dict) -> tuple[bytes, dict]:
    boundary = "----static-export"
    body = b"".join(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
                    for k, v in fields.items()) + f"--{boundary}--\r\n".encode()
    return body, {"Content-Type": f"multipart/form-data; boundary={boundary}"}


def save_jpeg(raw: bytes, path: Path, quality: int):
    Image.open(io.BytesIO(raw)).convert("RGB").save(path, "JPEG", quality=quality, optimize=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--server", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    server = args.server.rstrip("/")

    health = get_json(server, "/api/health")
    if health.get("engine") != "torch":
        raise SystemExit(f"Server engine is {health.get('engine')!r}; the static site must use real models (torch).")
    models = get_json(server, "/api/models")
    if not all(m["available"] for m in models):
        raise SystemExit("Not every model is ready yet; wait and retry.")
    samples = get_json(server, "/api/samples")

    if OUT.exists():
        shutil.rmtree(OUT)
    for sub in ("predict", "images", "thumbs"):
        (OUT / sub).mkdir(parents=True)

    ids = ",".join(m["id"] for m in models)
    for sample in samples:
        sid = sample["id"]
        save_jpeg(get(server, sample["image_url"]), OUT / "images" / f"{sid}.jpg", 92)
        save_jpeg(get(server, sample["thumb_url"]), OUT / "thumbs" / f"{sid}.jpg", 85)
        body, headers = form({"sample_id": sid, "models": ids})
        result = get_json(server, "/api/predict", data=body, headers=headers)
        (OUT / "predict" / f"{sid}.json").write_text(json.dumps(result, separators=(",", ":")), encoding="utf-8")
        sample["image_url"] = f"data/images/{sid}.jpg"
        sample["thumb_url"] = f"data/thumbs/{sid}.jpg"
        dice = {r["model"]: r["stages"][r["final_stage"]]["dice"] for r in result["results"]}
        print(sid, {k: round(v, 4) for k, v in dice.items()})

    static_health = dict(status="ok", engine="static", device=health.get("device"),
                         gpu={"name": (health.get("gpu") or {}).get("name")}, generated=date.today().isoformat(),
                         models_loaded=health.get("models_loaded", []))
    (OUT / "health.json").write_text(json.dumps(static_health, indent=1), encoding="utf-8")
    (OUT / "models.json").write_text(json.dumps(models, indent=1, ensure_ascii=False), encoding="utf-8")
    (OUT / "samples.json").write_text(json.dumps(samples, indent=1, ensure_ascii=False), encoding="utf-8")
    size = sum(p.stat().st_size for p in OUT.rglob("*") if p.is_file())
    print(f"wrote {OUT} ({size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
