"""Test API với engine mô phỏng và bộ ảnh mẫu giả sinh trong thư mục tạm.

Chạy từ gốc repo:  python -m pytest demo/tests -q
"""
import json

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from demo.backend import postprocess


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    root = tmp_path_factory.mktemp("demo")
    samples = root / "samples"
    (samples / "images").mkdir(parents=True)
    (samples / "masks").mkdir()
    manifest = []
    rng = np.random.default_rng(0)
    for index, (dataset, domain, size) in enumerate([("ClinicDB", "seen", (288, 384)), ("ETIS", "unseen", (966, 1225))]):
        height, width = size
        image = rng.integers(60, 200, (height, width, 3), dtype=np.uint8)
        mask = np.zeros((height, width), np.uint8)
        cv2.ellipse(mask, (width // 2, height // 2), (width // 6, height // 8), 20, 0, 360, 255, -1)
        sample_id = f"s{index}"
        cv2.imwrite(str(samples / "images" / f"{sample_id}.png"), image)
        cv2.imwrite(str(samples / "masks" / f"{sample_id}.png"), mask)
        manifest.append(dict(id=sample_id, dataset=dataset, domain=domain, image=f"images/{sample_id}.png",
                             mask=f"masks/{sample_id}.png", note="test"))
    (samples / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    config = root / "config.yaml"
    config.write_text("engine: mock\nupload_max_mb: 1\nsamples_dir: samples\nmodels:\n"
                      "  - {id: scope, name: SCOPE, paper_mean_dice: 87.11}\n"
                      "  - {id: pranet, name: PraNet, paper_mean_dice: 78.67}\n"
                      "  - {id: polyp-pvt, name: Polyp-PVT, paper_mean_dice: 86.27, has_stages: false}\n",
                      encoding="utf-8")
    import os
    os.environ["DEMO_CONFIG"], os.environ["DEMO_ENGINE"] = str(config), "mock"
    from demo.backend.main import app
    with TestClient(app) as test_client:
        yield test_client


def test_health_models_samples(client):
    health = client.get("/api/health").json()
    assert health["status"] == "ok" and health["engine"] == "mock"
    assert health["models_loaded"] == ["scope", "pranet", "polyp-pvt"]
    models = client.get("/api/models").json()
    assert [m["id"] for m in models] == ["scope", "pranet", "polyp-pvt"] and all(m["available"] for m in models)
    samples = client.get("/api/samples").json()
    assert {s["domain"] for s in samples} == {"seen", "unseen"}
    assert samples[1]["width"] == 1225 and samples[1]["height"] == 966 and samples[1]["has_gt"]


def test_sample_files(client):
    assert client.get("/api/samples/s0/image").headers["content-type"] == "image/png"
    thumb = client.get("/api/samples/s1/thumb")
    assert thumb.headers["content-type"] == "image/jpeg"
    picture = cv2.imdecode(np.frombuffer(thumb.content, np.uint8), cv2.IMREAD_COLOR)
    assert max(picture.shape[:2]) == 256
    assert client.get("/api/samples/nope/image").status_code == 404
    assert client.get("/api/samples/..%2Fconfig/image").status_code == 404


def test_predict_final_only_model(client):
    """Model không có tầng (Polyp-PVT) chỉ trả đầu ra cuối, dưới khoá "final"."""
    models = {m["id"]: m for m in client.get("/api/models").json()}
    assert models["polyp-pvt"]["has_stages"] is False and models["scope"]["has_stages"] is True
    body = client.post("/api/predict", data={"sample_id": "s0", "models": "polyp-pvt,scope"}).json()
    pvt, scope = body["results"]
    assert list(pvt["stages"]) == ["final"] and pvt["final_stage"] == "final"
    assert 0 <= pvt["stages"]["final"]["dice"] <= 1
    assert list(scope["stages"]) == ["c0", "c1", "c2", "c3"]


def test_predict_sample(client):
    body = client.post("/api/predict", data={"sample_id": "s1", "models": "pranet,scope,pranet"}).json()
    assert body["source"] == "sample" and body["image"] == {"width": 1225, "height": 966}
    assert [r["model"] for r in body["results"]] == ["pranet", "scope"]
    assert body["gt"]["contours"] and 0 < body["gt"]["area_ratio"] < 1
    for result in body["results"]:
        assert list(result["stages"]) == ["c0", "c1", "c2", "c3"] and result["final_stage"] == "c3"
        for stage in result["stages"].values():
            assert 0 <= stage["dice"] <= 1 and 0 <= stage["area_ratio"] <= 1
            for polygon in stage["contours"]:
                assert len(polygon) >= 3
                assert all(isinstance(x, int) and isinstance(y, int) and 0 <= x < 1225 and 0 <= y < 966
                           for x, y in polygon)


def test_predict_upload(client):
    image = np.full((120, 160, 3), 90, np.uint8)
    cv2.circle(image, (80, 60), 25, (250, 250, 250), -1)
    data = cv2.imencode(".png", image)[1].tobytes()
    body = client.post("/api/predict", files={"file": ("a.png", data, "image/png")}).json()
    assert body["source"] == "upload" and body["gt"] is None and body["sample_id"] is None
    assert body["image"] == {"width": 160, "height": 120}
    assert [r["model"] for r in body["results"]] == ["scope"]
    assert all(stage["dice"] is None for stage in body["results"][0]["stages"].values())


def test_errors(client):
    png = cv2.imencode(".png", np.zeros((8, 8, 3), np.uint8))[1].tobytes()
    assert client.post("/api/predict", data={}).status_code == 400
    both = client.post("/api/predict", data={"sample_id": "s0"}, files={"file": ("a.png", png, "image/png")})
    assert both.status_code == 400
    assert client.post("/api/predict", data={"sample_id": "s0", "models": "unet"}).status_code == 400
    assert client.post("/api/predict", data={"sample_id": "zzz"}).status_code == 404
    assert client.post("/api/predict", files={"file": ("a.txt", b"hello", "text/plain")}).status_code == 415
    big = client.post("/api/predict", files={"file": ("a.png", b"\x89PNG" + b"0" * (1024 * 1024 + 10), "image/png")})
    assert big.status_code == 413
    missing = client.get("/api/unknown")
    assert missing.status_code == 404 and "detail" in missing.json()


def test_postprocess():
    gt = np.zeros((50, 80), bool)
    gt[10:30, 20:60] = True
    assert postprocess.dice(gt, gt) == 1.0
    assert postprocess.dice(np.zeros_like(gt), gt) == 0.0
    assert postprocess.dice(np.zeros_like(gt), np.zeros_like(gt)) == 0.0  # quy ước của evaluator nhóm
    half = gt.copy()
    half[:, 40:] = False
    assert abs(postprocess.dice(half, gt) - 2 * 400 / (400 + 800)) < 1e-12
    (polygon,) = postprocess.mask_to_contours(gt)
    xs, ys = [p[0] for p in polygon], [p[1] for p in polygon]
    assert (min(xs), max(xs), min(ys), max(ys)) == (20, 59, 10, 29)
    assert postprocess.area_ratio(gt) == 800 / 4000
    assert postprocess.binarize_gt(np.array([[0, 1]], np.uint8)).tolist() == [[False, True]]
    assert postprocess.binarize_gt(np.array([[0, 128, 255]], np.uint8)).tolist() == [[False, False, True]]
