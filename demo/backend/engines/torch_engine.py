"""Engine thật: mỗi model chạy trong một tiến trình con `model_worker.py`.

Server (Python của server) không import torch. Nó khởi động worker bằng Python của môi trường
eval của nhóm (cấu hình `torch.python`) và trao đổi qua stdin/stdout bằng JSON; mask trả về
qua file .npy tạm.
"""
from __future__ import annotations

import json
import os
import queue
import subprocess
import tempfile
import threading
import uuid
from pathlib import Path
from typing import Optional

import numpy as np

from .base import Engine, EngineError, ModelNotReady

WORKER = Path(__file__).resolve().parent.parent / "model_worker.py"


def git_safe_directory_env(team_root: str) -> dict:
    """Cho git trong worker đọc repo `PraNet` của nhóm khi server chạy bằng tài khoản khác chủ repo.

    Code của nhóm kiểm tra commit PraNet bằng `git rev-parse HEAD`; nếu repo thuộc tài khoản khác
    (ví dụ Duong) git báo "dubious ownership" và từ chối. Chỉ mở đúng thư mục PraNet, chỉ trong
    tiến trình worker, không sửa cấu hình git toàn cục. Git so sánh đường dẫn phân biệt hoa thường,
    còn code nhóm viết tên người dùng chữ thường (`C:\\Users\\duong\\...\\PraNet`), nên thêm các
    cách viết: như cấu hình, tên thư mục người dùng chữ thường, và toàn bộ chữ thường.
    """
    root = str(team_root).replace("\\", "/").rstrip("/")
    parts = root.split("/")
    variants = [root, root.lower()]
    if len(parts) > 2 and parts[1].lower() == "users":
        variants.append("/".join(parts[:2] + [parts[2].lower()] + parts[3:]))
    paths = list(dict.fromkeys(f"{v}/PraNet" for v in variants))
    count = int(os.environ.get("GIT_CONFIG_COUNT", "0") or 0)
    extra = {}
    for offset, path in enumerate(paths):
        extra[f"GIT_CONFIG_KEY_{count + offset}"] = "safe.directory"
        extra[f"GIT_CONFIG_VALUE_{count + offset}"] = path
    extra["GIT_CONFIG_COUNT"] = str(count + len(paths))
    return extra


class Worker:
    def __init__(self, model_id: str, python: str, team_root: str, sizes: list[int], log_dir: Path, workdir: Path):
        self.model_id, self.workdir = model_id, workdir
        self.status, self.detail, self.gpu = "loading", {}, None
        self.lock = threading.Lock()
        self.messages: "queue.Queue[dict]" = queue.Queue()
        self.counter = 0
        log_dir.mkdir(parents=True, exist_ok=True)
        self.log_path = log_dir / f"worker-{model_id}.log"
        self.log = open(self.log_path, "w", encoding="utf-8", errors="replace")
        environment = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8")
        environment.update(git_safe_directory_env(team_root))
        command = [python, "-u", str(WORKER), "--model", model_id, "--team-root", team_root,
                   "--sizes", ",".join(str(s) for s in sizes)]
        try:
            self.process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                            stderr=self.log, text=True, encoding="utf-8", bufsize=1,
                                            env=environment)
        except OSError as error:
            self.process = None
            self.status, self.detail = "error", {"error": f"Không khởi động được worker: {error}"}
            return
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self) -> None:
        for line in self.process.stdout:
            try:
                message = json.loads(line)
            except ValueError:
                continue
            event = message.get("event")
            if event == "ready":
                self.gpu = message.pop("gpu", None)
                self.detail = {k: message[k] for k in ("checkpoint", "sha256", "epoch", "validation") if k in message}
                self.status = "ready"
            elif event == "error":
                self.status, self.detail = "error", {"error": message.get("error")}
            else:
                self.messages.put(message)
        if self.status != "error":
            self.status = "error"
            self.detail = {"error": f"Tiến trình model đã dừng. Xem log: {self.log_path}"}
        self.messages.put({"event": "closed"})

    def _ask(self, request: dict, timeout: float) -> dict:
        self.process.stdin.write(json.dumps(request) + "\n")
        self.process.stdin.flush()
        try:
            return self.messages.get(timeout=timeout)
        except queue.Empty:
            raise EngineError("Model không phản hồi kịp thời gian chờ.")

    def predict(self, image_path: Path, mask_path: Optional[Path]) -> tuple[np.ndarray, float]:
        if self.status != "ready":
            raise ModelNotReady(self.detail.get("error") or "Model đang được nạp, thử lại sau ít giây.")
        with self.lock:
            self.counter += 1
            out = self.workdir / f"{uuid.uuid4().hex}-{self.model_id}.npy"
            try:
                reply = self._ask({"id": self.counter, "image": str(image_path),
                                   "mask": str(mask_path) if mask_path else None, "out": str(out)}, 120)
                if reply.get("event") == "closed":
                    raise ModelNotReady(self.detail.get("error") or "Tiến trình model đã dừng.")
                if not reply.get("ok"):
                    if reply.get("oom"):
                        raise EngineError("GPU hết bộ nhớ (có thể đang có job train). Thử lại sau.")
                    raise EngineError(f"Lỗi suy luận: {reply.get('error')}")
                return np.load(out).astype(bool), float(reply["time_ms"])
            finally:
                if out.exists():
                    out.unlink()

    def refresh_gpu(self) -> Optional[dict]:
        if self.status != "ready" or not self.lock.acquire(blocking=False):
            return self.gpu
        try:
            reply = self._ask({"cmd": "gpu"}, 5)
            if reply.get("event") == "gpu":
                self.gpu = reply.get("gpu")
        except (EngineError, OSError):
            pass
        finally:
            self.lock.release()
        return self.gpu

    def stop(self) -> None:
        if self.process and self.process.poll() is None:
            try:
                self.process.stdin.write(json.dumps({"cmd": "quit"}) + "\n")
                self.process.stdin.flush()
                self.process.wait(timeout=10)
            except (OSError, subprocess.TimeoutExpired):
                self.process.kill()
        self.log.close()


class TorchEngine(Engine):
    name = "torch"

    def __init__(self, model_ids: list[str], python: str, team_root: str, sizes: list[int], log_dir: Path):
        self.model_ids, self.python, self.team_root = model_ids, python, team_root
        self.sizes, self.log_dir = sizes, log_dir
        self.workdir = Path(tempfile.mkdtemp(prefix="polyp-demo-"))
        self.workers: dict[str, Worker] = {}

    def start(self) -> None:
        # Nạp lần lượt từng model trong luồng nền để server lên ngay.
        def launch():
            for model_id in self.model_ids:
                worker = Worker(model_id, self.python, self.team_root, self.sizes, self.log_dir, self.workdir)
                self.workers[model_id] = worker
                while worker.status == "loading":
                    threading.Event().wait(0.5)

        threading.Thread(target=launch, daemon=True).start()

    def stop(self) -> None:
        for worker in self.workers.values():
            worker.stop()

    def device(self) -> str:
        return "cuda"

    def gpu_info(self) -> Optional[dict]:
        for worker in self.workers.values():
            info = worker.refresh_gpu()
            if info:
                return info
        return None

    def model_status(self, model_id: str) -> str:
        worker = self.workers.get(model_id)
        return worker.status if worker else "loading"

    def model_detail(self, model_id: str) -> dict:
        worker = self.workers.get(model_id)
        return dict(worker.detail) if worker else {}

    def predict(self, image_path: Path, model_id: str, mask_path: Optional[Path]) -> tuple[np.ndarray, float]:
        worker = self.workers.get(model_id)
        if worker is None:
            raise ModelNotReady("Model đang được nạp, thử lại sau ít giây.")
        return worker.predict(Path(image_path), mask_path)
