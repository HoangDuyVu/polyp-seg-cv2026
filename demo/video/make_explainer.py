"""Video demo dạng explainer: ~20 s trang dự án (trang tĩnh) rồi ~2 phút web demo, không hiệu ứng âm thanh.

Bước 1: node demo/video/capture_explainer.mjs   (backend :8000 với 4 model thật, trang tĩnh ở :8090)
Bước 2: python demo/video/make_explainer.py      -> demo/video/out/polyp-demo.mp4
        python demo/video/make_explainer.py seen small   (chỉ xuất ảnh xem thử của vài cảnh, vẫn dựng cả video)
Bản tiếng Anh: DEMO_LANG=en node demo/video/capture_explainer.mjs
               DEMO_LANG=en python demo/video/make_explainer.py   -> demo/video/out/polyp-demo-en.mp4

Cùng phong cách với make_video.py (skill cppro-explainer-video): nền whiteboard, khung ảnh chụp giao diện thật,
camera zoom/pan vào từng vùng, khoanh vùng + làm tối phần xung quanh, nhãn số liệu, phụ đề hai dòng.
Animation xong trong 78% đầu mỗi cảnh (CONTENT_HOLD) để cuối cảnh đứng yên.
Âm thanh: chỉ một lớp pad nhẹ, không SFX.
Mọi hộp toạ độ đọc từ shots/explainer/shots.json (do capture_explainer.mjs đo trên trang thật);
mọi số trên phụ đề được kiểm tra lại với số trong shots.json trước khi dựng (check_numbers).
"""
from __future__ import annotations

import json
import math
import os
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from make_video import (AMBER, BOARD, BOARD_PLAIN, CONTENT_HOLD, DANGER, F_BIG, F_MID, F_PILL, F_SMALL, F_SUB, F_TITLE,
                        INK, INK_SOFT, OUT, PANEL_MASK, PH, PRIMARY, PW, PX, PY, CAP_Y, SR, FPS, H, W, alpha_layer, ease,
                        lerp, text_size, wrap, write_wav)

LANG = "en" if os.environ.get("DEMO_LANG") == "en" else "vi"
SHOTS = Path(__file__).resolve().parent / "shots" / ("explainer-en" if LANG == "en" else "explainer")
META = json.loads((SHOTS / "shots.json").read_text(encoding="utf-8"))
TARGET_TOTAL = 140.0
FADE_IN = 0.4

# màu series cố định theo model, giống frontend/src/colors.js
SERIES = {"pranet": (199, 120, 0), "polyp-pvt": (26, 158, 120), "pvt-pranet": (194, 65, 122), "scope": (43, 92, 230)}
GT_COL = (214, 160, 0)
GREEN = (19, 134, 95)
PAGE_BG = (240, 242, 247)
KICKER = {"site": ("TRANG DỰ ÁN" if LANG == "vi" else "PROJECT PAGE", PRIMARY), "demo": ("WEB DEMO", GREEN)}


# ---------------------------------------------------------------- hộp toạ độ (px CSS của trang)

def m(shot):
    return META[shot]


def box(shot, key):
    b = m(shot)["boxes"][key]
    if b is None:
        raise KeyError(f"{shot}: thiếu hộp {key}")
    return b


def viewer(shot, i=0):
    return m(shot)["viewers"][i]


def union(*bs):
    bs = [b for b in bs if b]
    return [min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs)]


def grow(b, pad):
    return [b[0] - pad, b[1] - pad, b[2] + pad, b[3] + pad]


def frame16(b, pad=24):
    """Hộp -> khung camera 16:9 (x, y, w, h) bao trọn hộp, có lề."""
    x0, y0, x1, y1 = grow(b, pad)
    w, h = x1 - x0, y1 - y0
    if w / h > PW / PH:
        h2 = w * PH / PW
        y0 -= (h2 - h) / 2
        h = h2
    else:
        w2 = h * PW / PH
        x0 -= (w2 - w) / 2
        w = w2
    return (x0, y0, w, h)


FULL = (0, 0, 1920, 1080)


def cols(b, n):
    """Chia hộp thành n cột bằng nhau (nút trên thanh tầng)."""
    w = (b[2] - b[0]) / n
    return [[b[0] + i * w, b[1], b[0] + (i + 1) * w, b[3]] for i in range(n)]


def tile(shot, i):
    return box(shot, "tiles")[i]


def above(b, dy=34):
    return ((b[0] + b[2]) / 2, b[1] - dy)


def below(b, dy=34):
    return ((b[0] + b[2]) / 2, b[3] + dy)


# ---------------------------------------------------------------- kiểm tra số liệu trên phụ đề

def tiles_text(shot):
    return " | ".join(m(shot)["values"].get("tiles", []))


def check_numbers():
    """Số trên phụ đề phải xuất hiện đúng trong chữ mà trang thật hiển thị."""
    need = {
        "d02_seen": ["95.59%"], "d05_stage_c0": ["90.52%"], "d05_stage_c1": ["82.21%"], "d05_stage_c2": ["86.36%"],
        "d05_stage_c3": ["89.23%"], "d06_small_pranet": ["0.00%", "0.46%"], "d06_small_polyp-pvt": ["3.31%"],
        "d06_small_pvt-pranet": ["25.86%"], "d06_small_scope": ["79.15%"], "d07_upload": ["6.29%"],
        "d08_cmp_etis_pranet": ["35.32%", "93.28%", "+57.95"], "d08_cmp_etis_pvt-pranet": ["80.40%", "+12.87"],
        "d08_cmp_etis_polyp-pvt": ["18.28%", "+74.99"], "d09_cmp_152_pranet": ["93.59%", "71.28%", "−22.31"],
        "d10_cmp_379_pvt-pranet": ["75.24%", "9.84%", "−65.41"], "d11_paper": ["87.11%", "+8.44", "+10.72", "ETIS +17.29"],
    }
    bad = [(s, v) for s, vs in need.items() for v in vs if v not in tiles_text(s)]
    chart = m("d06_small_scope")["values"]["chart"]
    for v in ["SCOPE\t75.10", "79.15", "PVT-PraNet\t16.29", "25.86", "PraNet\t0.00\t0.00\t0.00\t0.00"]:
        if v not in chart:
            bad.append(("chart", v))
    site = " ".join(m("s01_site")["values"]["teaser"] + m("s01_site")["values"]["explorer"])
    for v in ["35.32%", "93.28%", "18.28%", "80.40%"]:
        if v not in site:
            bad.append(("site", v))
    if bad:
        raise SystemExit(f"số trên phụ đề không khớp trang: {bad}")


# ---------------------------------------------------------------- cảnh

class Scene:
    def __init__(self, name, base, part, shots, camera, captions, highlights=(), pills=(), bg=PAGE_BG, outro=False):
        self.name, self.base, self.part = name, base, part
        self.shots, self.camera, self.captions = shots, camera, captions
        self.highlights, self.pills, self.bg, self.outro = highlights, pills, bg, outro


# highlights: (p0, p1, hộp, màu, làm_tối_xung_quanh)
# pills: (p0, p1, điểm neo (x, y) theo px trang, hoặc ("panel", x, y) theo toạ độ trong khung, chữ, màu)
S = "s01_site"
site_v = m(S)["viewers"]          # 0-1: ảnh mở đầu; 2-5: lưới Examples (PraNet, Polyp-PVT, PVT-PraNet, SCOPE)
SEEN, CMP = "d02_seen", "d08_cmp_etis_pranet"
UPLOAD_MS = re.search(r"(\d+)ms", m("d07_upload")["values"]["tiles"][1]).group(1)  # thời gian chạy đổi theo lần chụp
CMP_VIEW = frame16([264, 20, 1500, 700], 10)  # gồm cả ô chênh lệch Dice ở cột 3


def stage_scene():
    shots = [f"d05_stage_{s}" for s in ("c0", "c1", "c2", "c3")]
    v = viewer(shots[0])
    polyp = union(v["gt"], v["pred"])
    btn = cols(box(shots[0], "slider"), 4)
    dice = ["90.52", "82.21", "86.36", "89.23"]
    hl, pl = [(0.02, 1.0, grow(polyp, 16), PRIMARY, False)], []
    for i in range(4):
        p0, p1 = i * 0.25, (i + 1) * 0.25 if i < 3 else 1.0
        hl.append((p0 + 0.01, p1, btn[i], PRIMARY, False))
        pl.append((p0 + 0.03, p1, above(grow(polyp, 16), 30), f"c{i} · Dice {dice[i]}%", PRIMARY))
    return Scene("stages", 12, "demo", [(i * 0.25, s) for i, s in enumerate(shots)],
                 camera=[(0.0, frame16(union(box(shots[0], "viewerCard")), 8)), (0.12, frame16([284, 400, 1325, 900], 10))],
                 captions=[(0.0, 1.0, "Xem từng tầng coarse-to-fine: c0 → c3",
                            "Một lần chạy trả đủ 4 tầng, đổi tầng không gọi lại model. "
                            "ColonDB #206, SCOPE: 90.52 → 82.21 → 86.36 → 89.23 (Dice %).")],
                 highlights=hl, pills=pl)


def small_scene():
    order = [("pranet", "PraNet", "0%"), ("polyp-pvt", "Polyp-PVT", "3.31%"), ("pvt-pranet", "PVT-PraNet", "25.86%"),
             ("scope", "SCOPE", "79.15%")]
    shots = [f"d06_small_{k}" for k, _, _ in order]
    gt = viewer(shots[0])["gt"]
    hl = [(0.10, 1.0, grow(gt, 10), GT_COL, False)]
    pl = [(0.12, 1.0, below(grow(gt, 10), 30), "Polyp thật · 0.46% ảnh", (154, 110, 0))]
    for i, (key, name, dice) in enumerate(order):
        p0, p1 = i * 0.25, (i + 1) * 0.25 if i < 3 else 1.0
        hl.append((p0 + 0.04, p1, grow(viewer(shots[i])["pred"], 8), SERIES[key], False))
        pl.append((p0 + 0.02, p1, ("panel", 30, 30), f"{name} · Dice {dice}", SERIES[key]))
    return Scene("small", 16, "demo", [(i * 0.25, s) for i, s in enumerate(shots)],
                 camera=[(0.0, frame16(box(shots[0], "viewerCard"), 8)), (0.08, frame16([560, 290, 1060, 625], 0))],
                 captions=[(0.0, 0.25, "Polyp rất nhỏ: ColonDB #356 (miền unseen)",
                            "Viền vàng đứt là polyp thật, chỉ 0.46% bức ảnh. PraNet khoanh một chỗ khác: Dice 0%."),
                           (0.25, 0.5, "Polyp-PVT: Dice 3.31%",
                            "Vùng dự đoán rộng, phần lớn nằm ngoài polyp. Polyp-PVT chỉ có một đầu ra cuối."),
                           (0.5, 0.75, "PVT-PraNet: Dice 25.86%",
                            "Có phủ lên polyp nhưng khoanh rộng hơn nhiều."),
                           (0.75, 1.0, "SCOPE: Dice 79.15%",
                            "Khoanh đúng vùng polyp. Đổi model chỉ đổi kết quả đang xem, không chạy lại.")],
                 highlights=hl, pills=pl, bg=(17, 21, 31))


def compare_scene():
    runs = [("pranet", "PraNet", "35.32%", "+57.95"), ("pvt-pranet", "PVT-PraNet", "80.40%", "+12.87"),
            ("polyp-pvt", "Polyp-PVT", "18.28%", "+74.99")]
    shots = [f"d08_cmp_etis_{k}" for k, *_ in runs]
    starts = [0.0, 0.36, 0.68]
    hl = [(0.12, 0.34, box(CMP, "baseline"), PRIMARY, True)]
    pl = [(0.14, 0.34, below(box(CMP, "baseline"), 30), "Chọn baseline để so", PRIMARY)]
    scope_v = viewer(CMP, 1)
    for i, (key, name, dice, delta) in enumerate(runs):
        p0, p1 = starts[i], starts[i + 1] if i < 2 else 1.0
        v = viewer(shots[i], 0)
        hl.append((p0 + 0.03 if i else 0.36, p1, grow(v["pred"], 8), SERIES[key], False))
        hl.append((p0 + 0.05 if i else 0.40, p1, tile(shots[i], 2), GREEN, False))
        pl.append((p0 + 0.04 if i else 0.38, p1, below(grow(v["pred"], 8), 28), f"{name} · {dice}", SERIES[key]))
    hl.append((0.38, 1.0, grow(scope_v["pred"], 8), SERIES["scope"], False))
    pl.append((0.40, 1.0, below(grow(scope_v["pred"], 8), 28), "SCOPE · 93.28%", SERIES["scope"]))
    return Scene("compare", 14, "demo", list(zip(starts, shots)),
                 camera=[(0.0, FULL), (0.12, CMP_VIEW)],
                 captions=[(0.0, 0.36, "So SCOPE với từng baseline trên cùng một ảnh",
                            "ETIS #149 (miền unseen): PraNet 35.32%, SCOPE 93.28%, chênh 57.95 điểm Dice."),
                           (0.36, 0.68, "PVT-PraNet: 80.40%, kém SCOPE 12.87 điểm",
                            "PVT-PraNet dùng cùng encoder PVTv2-B2 với SCOPE, nên khoảng cách nhỏ hơn nhiều so với PraNet."),
                           (0.68, 1.0, "Polyp-PVT: 18.28%, kém SCOPE 74.99 điểm",
                            "Cùng encoder nhưng decoder khác; ở ảnh này Polyp-PVT khoanh lệch khỏi polyp.")],
                 highlights=hl, pills=pl)


def honest_scene():
    a, b = "d09_cmp_152_pranet", "d10_cmp_379_pvt-pranet"
    return Scene("honest", 12, "demo", [(0.0, a), (0.5, b)],
                 camera=[(0.0, CMP_VIEW)],
                 captions=[(0.0, 0.5, "Không phải ca nào SCOPE cũng thắng",
                            "CVC-300 #152: PraNet 93.59%, SCOPE 71.28%. SCOPE khoanh rộng hơn polyp."),
                           (0.5, 1.0, "Có ca SCOPE gần như trượt",
                            "ColonDB #379: PVT-PraNet 75.24%, SCOPE 9.84%. Demo giữ các ca này để không chọn lọc kết quả.")],
                 highlights=[(0.06, 0.5, tile(a, 2), DANGER, True), (0.16, 0.5, grow(viewer(a, 1)["pred"], 8), DANGER, False),
                             (0.56, 1.0, tile(b, 2), DANGER, True), (0.66, 1.0, grow(viewer(b, 1)["pred"], 8), DANGER, False)],
                 pills=[(0.08, 0.5, below(tile(a, 2), 30), "−22.31 điểm", DANGER),
                        (0.58, 1.0, below(tile(b, 2), 30), "−65.41 điểm", DANGER)])


SCENES = [
    # ------------------------------------------------ trang tĩnh (~20 s)
    Scene("site_hero", 5.5, "site", [(0.0, S)],
          camera=[(0.0, FULL), (0.30, frame16([448, 110, 1472, 760], 20))],
          captions=[(0.0, 1.0, "Trang dự án đi kèm paper",
                     "Closing the Gap from PraNet to Polyp-PVT. Ảnh mở đầu: ETIS #149, polyp chỉ chiếm khoảng 1.2% bức ảnh.")],
          highlights=[(0.40, 1.0, grow(site_v[0]["box"], 6), SERIES["pranet"], False),
                      (0.52, 1.0, grow(site_v[1]["box"], 6), SERIES["scope"], False)],
          pills=[(0.42, 1.0, below(site_v[0]["box"], 34), "PraNet · Dice 35.32%", SERIES["pranet"]),
                 (0.54, 1.0, below(site_v[1]["box"], 34), "SCOPE · Dice 93.28%", SERIES["scope"])]),
    Scene("site_questions", 5, "site", [(0.0, S)],
          camera=[(0.0, frame16(box(S, "qcards"), 30)), (0.40, frame16(box(S, "q1"), 30))],
          captions=[(0.0, 1.0, "Ba câu hỏi, mỗi câu một thí nghiệm có kiểm soát",
                     "Đổi encoder sang PVTv2-B2: +6.38 điểm Dice. Đổi decoder: −0.17. Phần lớn khoảng cách đến từ encoder.")],
          highlights=[(0.50, 1.0, box(S, "q1Stats"), PRIMARY, True)],
          pills=[(0.55, 1.0, below(box(S, "q1Stats"), 32), "Encoder: +6.38 điểm", PRIMARY)]),
    Scene("site_gap", 4.5, "site", [(0.0, S)],
          camera=[(0.0, frame16(box(S, "gap"), 20))],
          captions=[(0.0, 1.0, "Thu hẹp khoảng cách, từng bước một",
                     "Mỗi hàng đổi đúng một yếu tố so với hàng trên. Bước đổi encoder là bước lớn nhất.")],
          highlights=[(0.20, 1.0, grow(box(S, "gapEncoder"), 4), PRIMARY, True)]),
    Scene("site_examples", 5, "site", [(0.0, S)],
          camera=[(0.0, frame16(union(box(S, "thumbs"), box(S, "explorerGrid")), 20)),
                  (0.25, frame16(box(S, "explorerGrid"), 16))],
          captions=[(0.0, 1.0, "Ví dụ tương tác: dự đoán thật của 4 model",
                     "Cùng ảnh ETIS #149: PraNet 35.32%, Polyp-PVT 18.28%, PVT-PraNet 80.40%, SCOPE 93.28%.")],
          highlights=[(0.30 + 0.1 * i, 1.0, grow(site_v[2 + i]["box"], 4), SERIES[k], False)
                      for i, k in enumerate(["pranet", "polyp-pvt", "pvt-pranet", "scope"])],
          pills=[(0.32 + 0.1 * i, 1.0, (site_v[2 + i]["box"][2] - 150, site_v[2 + i]["box"][3] - 36), t, SERIES[k])
                 for i, (k, t) in enumerate([("pranet", "PraNet · 35.32%"), ("polyp-pvt", "Polyp-PVT · 18.28%"),
                                             ("pvt-pranet", "PVT-PraNet · 80.40%"), ("scope", "SCOPE · 93.28%")])]),
    # ------------------------------------------------ web demo (~2 phút)
    Scene("app", 9, "demo", [(0.0, "d01_home")],
          camera=[(0.0, FULL)],
          captions=[(0.0, 1.0, "Web demo chạy 4 model thật của nhóm",
                     "PraNet, Polyp-PVT, PVT-PraNet và SCOPE chạy trên RTX 5060, đúng checkpoint dùng trong paper.")],
          highlights=[(0.08, 0.38, box("d01_home", "nav"), PRIMARY, True),
                      (0.38, 0.68, box("d01_home", "status"), GREEN, True),
                      (0.68, 1.0, box("d01_home", "picker"), AMBER, True)],
          pills=[(0.10, 0.38, (420, 207), "3 màn hình", PRIMARY),
                 (0.40, 0.68, (560, 930), "4 model sẵn sàng trên GPU", GREEN),
                 (0.70, 1.0, (1630, 960), "12 ca định tính của paper", (154, 93, 0))]),
    Scene("seen", 9, "demo", [(0.0, SEEN)],
          camera=[(0.0, FULL), (0.30, frame16(box(SEEN, "viewerCard"), 10))],
          captions=[(0.0, 1.0, "Ca điển hình: ClinicDB (miền seen)",
                     "Viền xanh liền là dự đoán, viền vàng đứt là ground truth. SCOPE đạt Dice 95.59%.")],
          highlights=[(0.08, 0.30, tile(SEEN, 0), PRIMARY, True),
                      (0.40, 1.0, grow(union(viewer(SEEN)["gt"], viewer(SEEN)["pred"]), 14), PRIMARY, False)],
          pills=[(0.10, 0.30, below(tile(SEEN, 0), 30), "Dice 95.59%", PRIMARY),
                 (0.46, 1.0, below(grow(union(viewer(SEEN)["gt"], viewer(SEEN)["pred"]), 14), 30), "SCOPE · Dice 95.59%",
                  PRIMARY)]),
    Scene("layers", 9, "demo", [(0.0, SEEN), (0.33, "d03_fill"), (0.66, "d04_gt_off")],
          camera=[(0.0, frame16([600, 215, 1300, 610], 4))],
          captions=[(0.0, 0.33, "Ba lớp hiển thị bật tắt được",
                     "Dự đoán (viền xanh), ground truth (viền vàng đứt) và Tô mờ vùng dự đoán."),
                    (0.33, 0.66, "Bật Tô mờ để thấy rõ vùng model chọn", "Độ mờ chỉnh bằng thanh trượt bên phải."),
                    (0.66, 1.0, "Tắt ground truth để nhìn riêng dự đoán",
                     "Ở ca này viền dự đoán gần như trùng viền ground truth.")],
          highlights=[(0.04, 0.33, box(SEEN, "predButton"), PRIMARY, False),
                      (0.36, 0.66, box(SEEN, "fillButton"), PRIMARY, False),
                      (0.69, 1.0, box(SEEN, "gtButton"), PRIMARY, False)]),
    stage_scene(),
    small_scene(),
    Scene("stagechart", 8, "demo", [(0.0, "d06_small_scope")],
          camera=[(0.0, FULL), (0.25, frame16(box("d06_small_scope", "stageChart"), 16))],
          captions=[(0.0, 1.0, "Dice từng tầng của cả 4 model trên ảnh này",
                     "SCOPE 75.10 → 79.15, PVT-PraNet 16.29 → 25.86, PraNet 0 ở mọi tầng. "
                     "Polyp-PVT chỉ có đầu ra cuối nên ghi ở bảng.")],
          highlights=[(0.32, 1.0, box("d06_small_scope", "stageChart"), PRIMARY, True)]),
    Scene("upload", 8, "demo", [(0.0, "d07_upload")],
          camera=[(0.0, FULL), (0.42, frame16(box("d07_upload", "viewerCard"), 10))],
          captions=[(0.0, 1.0, "Tải ảnh của bạn lên",
                     "Ảnh tải lên không có ground truth nên không có Dice; demo vẫn khoanh vùng polyp "
                     f"(6.29% bức ảnh) trong {UPLOAD_MS} ms.")],
          highlights=[(0.06, 0.40, box("d07_upload", "drop"), AMBER, True),
                      (0.20, 0.40, tile("d07_upload", 3), AMBER, False),
                      (0.50, 1.0, grow(viewer("d07_upload")["pred"], 12), PRIMARY, False)],
          pills=[(0.08, 0.40, below(box("d07_upload", "drop"), 30), "Kéo thả hoặc bấm để chọn ảnh", (154, 93, 0)),
                 (0.54, 1.0, below(grow(viewer("d07_upload")["pred"], 12), 30), "SCOPE · 6.29% bức ảnh", PRIMARY)]),
    compare_scene(),
    honest_scene(),
    Scene("paper", 10, "demo", [(0.0, "d11_paper")],
          camera=[(0.0, FULL), (0.50, frame16(box("d11_paper", "paperChart"), 12))],
          captions=[(0.0, 0.5, "Trên toàn bộ tập test: Bảng I của paper",
                     "SCOPE đạt Dice trung bình 87.11%, hơn PraNet 8.44 điểm; ở miền unseen hơn 10.72 điểm (ETIS +17.29)."),
                    (0.5, 1.0, "Biểu đồ Dice theo từng tập test",
                     "Trục bắt đầu từ 50% để thấy rõ chênh lệch; rê chuột lên một nhóm cột để xem số của cả 5 model.")],
          highlights=[(0.08, 0.48, tile("d11_paper", 0), PRIMARY, False),
                      (0.22, 0.48, tile("d11_paper", 3), AMBER, False),
                      (0.58, 1.0, box("d11_paper", "paperChart"), PRIMARY, True)],
          pills=[(0.10, 0.48, below(tile("d11_paper", 0), 30), "Trung bình 87.11%", PRIMARY),
                 (0.24, 0.48, below(tile("d11_paper", 3), 30), "Miền unseen +10.72", (154, 93, 0))]),
    Scene("english", 6, "demo", [(0.0, CMP), (0.45, "d12_cmp_etis_en" if LANG == "vi" else "d12_cmp_etis_vi")],
          camera=[(0.0, FULL)],
          captions=[(0.0, 1.0, "Giao diện tiếng Việt và tiếng Anh",
                     "Nút VI / EN ở góc trái; đổi ngôn ngữ không chạy lại model.")],
          highlights=[(0.20, 1.0, box(CMP, "lang"), PRIMARY, True)],
          pills=[(0.24, 1.0, (330, 101), "VI / EN", PRIMARY)]),
    Scene("outro", 6, "demo", [], camera=[], captions=[], outro=True),
]

# ---------------------------------------------------------------- bản tiếng Anh: dịch lúc vẽ
# Khoá là đúng chữ tiếng Việt ở trên; chữ không có tiếng Việt (tên model, số) giữ nguyên.
EN = {
    "Trang dự án đi kèm paper": "The project page that goes with the paper",
    "Closing the Gap from PraNet to Polyp-PVT. Ảnh mở đầu: ETIS #149, polyp chỉ chiếm khoảng 1.2% bức ảnh.":
        "Closing the Gap from PraNet to Polyp-PVT. Opening figure: ETIS #149, where the polyp covers only about 1.2% "
        "of the image.",
    "Ba câu hỏi, mỗi câu một thí nghiệm có kiểm soát": "Three questions, each answered by a controlled experiment",
    "Đổi encoder sang PVTv2-B2: +6.38 điểm Dice. Đổi decoder: −0.17. Phần lớn khoảng cách đến từ encoder.":
        "Swapping the encoder to PVTv2-B2: +6.38 Dice points. Swapping the decoder: −0.17. "
        "Most of the gap comes from the encoder.",
    "Encoder: +6.38 điểm": "Encoder: +6.38 pts",
    "Thu hẹp khoảng cách, từng bước một": "Closing the gap, one step at a time",
    "Mỗi hàng đổi đúng một yếu tố so với hàng trên. Bước đổi encoder là bước lớn nhất.":
        "Each row changes exactly one factor from the row above. The encoder swap is the biggest step.",
    "Ví dụ tương tác: dự đoán thật của 4 model": "Interactive examples: real predictions from all 4 models",
    "Cùng ảnh ETIS #149: PraNet 35.32%, Polyp-PVT 18.28%, PVT-PraNet 80.40%, SCOPE 93.28%.":
        "Same image, ETIS #149: PraNet 35.32%, Polyp-PVT 18.28%, PVT-PraNet 80.40%, SCOPE 93.28%.",
    "Web demo chạy 4 model thật của nhóm": "The web demo runs the team's 4 real models",
    "PraNet, Polyp-PVT, PVT-PraNet và SCOPE chạy trên RTX 5060, đúng checkpoint dùng trong paper.":
        "PraNet, Polyp-PVT, PVT-PraNet and SCOPE run on an RTX 5060, with the same checkpoints used in the paper.",
    "3 màn hình": "3 screens",
    "4 model sẵn sàng trên GPU": "4 models ready on the GPU",
    "12 ca định tính của paper": "12 qualitative cases from the paper",
    "Ca điển hình: ClinicDB (miền seen)": "A typical case: ClinicDB (seen domain)",
    "Viền xanh liền là dự đoán, viền vàng đứt là ground truth. SCOPE đạt Dice 95.59%.":
        "The solid green outline is the prediction, the dashed yellow one is the ground truth. SCOPE reaches 95.59% Dice.",
    "Ba lớp hiển thị bật tắt được": "Three display layers you can toggle",
    "Dự đoán (viền xanh), ground truth (viền vàng đứt) và Tô mờ vùng dự đoán.":
        "Prediction (green outline), ground truth (dashed yellow outline) and Fill for the predicted region.",
    "Bật Tô mờ để thấy rõ vùng model chọn": "Turn on Fill to see the region the model picked",
    "Độ mờ chỉnh bằng thanh trượt bên phải.": "The Opacity slider on the right sets how strong the fill is.",
    "Tắt ground truth để nhìn riêng dự đoán": "Turn off ground truth to see the prediction alone",
    "Ở ca này viền dự đoán gần như trùng viền ground truth.":
        "In this case the prediction outline almost matches the ground truth.",
    "Xem từng tầng coarse-to-fine: c0 → c3": "Step through the coarse-to-fine stages: c0 → c3",
    "Một lần chạy trả đủ 4 tầng, đổi tầng không gọi lại model. "
    "ColonDB #206, SCOPE: 90.52 → 82.21 → 86.36 → 89.23 (Dice %).":
        "One run returns all 4 stages, so switching stage does not call the model again. "
        "ColonDB #206, SCOPE: 90.52 → 82.21 → 86.36 → 89.23 (Dice %).",
    "Polyp rất nhỏ: ColonDB #356 (miền unseen)": "A very small polyp: ColonDB #356 (unseen domain)",
    "Viền vàng đứt là polyp thật, chỉ 0.46% bức ảnh. PraNet khoanh một chỗ khác: Dice 0%.":
        "The dashed yellow outline is the real polyp, only 0.46% of the image. PraNet outlines another spot: 0% Dice.",
    "Vùng dự đoán rộng, phần lớn nằm ngoài polyp. Polyp-PVT chỉ có một đầu ra cuối.":
        "A wide predicted region, mostly outside the polyp. Polyp-PVT has only one final output.",
    "Có phủ lên polyp nhưng khoanh rộng hơn nhiều.": "It covers the polyp but outlines a much larger area.",
    "Khoanh đúng vùng polyp. Đổi model chỉ đổi kết quả đang xem, không chạy lại.":
        "It outlines the polyp itself. Switching model only changes the result shown; nothing reruns.",
    "Polyp thật · 0.46% ảnh": "Real polyp · 0.46% of image",
    "Dice từng tầng của cả 4 model trên ảnh này": "Dice at each stage for all 4 models on this image",
    "SCOPE 75.10 → 79.15, PVT-PraNet 16.29 → 25.86, PraNet 0 ở mọi tầng. "
    "Polyp-PVT chỉ có đầu ra cuối nên ghi ở bảng.":
        "SCOPE 75.10 → 79.15, PVT-PraNet 16.29 → 25.86, PraNet 0 at every stage. "
        "Polyp-PVT has only a final output, so it is listed in the table.",
    "Tải ảnh của bạn lên": "Upload your own image",
    f"Ảnh tải lên không có ground truth nên không có Dice; demo vẫn khoanh vùng polyp (6.29% bức ảnh) trong {UPLOAD_MS} ms.":
        f"An uploaded image has no ground truth, so there is no Dice; the demo still outlines the polyp "
        f"(6.29% of the image) in {UPLOAD_MS} ms.",
    "Kéo thả hoặc bấm để chọn ảnh": "Drag and drop, or click to pick an image",
    "SCOPE · 6.29% bức ảnh": "SCOPE · 6.29% of the image",
    "So SCOPE với từng baseline trên cùng một ảnh": "SCOPE against each baseline on the same image",
    "ETIS #149 (miền unseen): PraNet 35.32%, SCOPE 93.28%, chênh 57.95 điểm Dice.":
        "ETIS #149 (unseen domain): PraNet 35.32%, SCOPE 93.28%, a gap of 57.95 Dice points.",
    "Chọn baseline để so": "Pick the baseline to compare",
    "PVT-PraNet: 80.40%, kém SCOPE 12.87 điểm": "PVT-PraNet: 80.40%, 12.87 points below SCOPE",
    "PVT-PraNet dùng cùng encoder PVTv2-B2 với SCOPE, nên khoảng cách nhỏ hơn nhiều so với PraNet.":
        "PVT-PraNet uses the same PVTv2-B2 encoder as SCOPE, so the gap is much smaller than with PraNet.",
    "Polyp-PVT: 18.28%, kém SCOPE 74.99 điểm": "Polyp-PVT: 18.28%, 74.99 points below SCOPE",
    "Cùng encoder nhưng decoder khác; ở ảnh này Polyp-PVT khoanh lệch khỏi polyp.":
        "Same encoder, different decoder; on this image Polyp-PVT outlines a region off the polyp.",
    "Không phải ca nào SCOPE cũng thắng": "SCOPE does not win every case",
    "CVC-300 #152: PraNet 93.59%, SCOPE 71.28%. SCOPE khoanh rộng hơn polyp.":
        "CVC-300 #152: PraNet 93.59%, SCOPE 71.28%. SCOPE outlines more than the polyp.",
    "Có ca SCOPE gần như trượt": "In some cases SCOPE almost misses",
    "ColonDB #379: PVT-PraNet 75.24%, SCOPE 9.84%. Demo giữ các ca này để không chọn lọc kết quả.":
        "ColonDB #379: PVT-PraNet 75.24%, SCOPE 9.84%. The demo keeps these cases so the results are not cherry-picked.",
    "−22.31 điểm": "−22.31 pts",
    "−65.41 điểm": "−65.41 pts",
    "Trên toàn bộ tập test: Bảng I của paper": "Across the full test sets: Table I of the paper",
    "SCOPE đạt Dice trung bình 87.11%, hơn PraNet 8.44 điểm; ở miền unseen hơn 10.72 điểm (ETIS +17.29).":
        "SCOPE reaches 87.11% mean Dice, 8.44 points above PraNet; on the unseen domain it leads by 10.72 points "
        "(ETIS +17.29).",
    "Biểu đồ Dice theo từng tập test": "Dice chart for each test set",
    "Trục bắt đầu từ 50% để thấy rõ chênh lệch; rê chuột lên một nhóm cột để xem số của cả 5 model.":
        "The axis starts at 50% so the differences show; hover over a group of bars to see the numbers of all 5 models.",
    "Trung bình 87.11%": "Mean 87.11%",
    "Miền unseen +10.72": "Unseen domain +10.72",
    "Giao diện tiếng Việt và tiếng Anh": "English and Vietnamese interface",
    "Nút VI / EN ở góc trái; đổi ngôn ngữ không chạy lại model.":
        "The VI / EN switch sits at the top left; changing language does not rerun the models.",
    "Trang dự án và web demo chạy 4 model thật trên RTX 5060":
        "Project page and web demo running 4 real models on an RTX 5060",
    "Dice khớp số nhóm đã ghi · So sánh với 3 baseline · Bảng I của paper":
        "Dice matches the team's recorded numbers · Comparison with 3 baselines · Table I of the paper",
}
OUTRO_TEXT = ["Trang dự án và web demo chạy 4 model thật trên RTX 5060",
              "Dice khớp số nhóm đã ghi · So sánh với 3 baseline · Bảng I của paper"]


def tr(text):
    return EN.get(text, text) if LANG == "en" else text


def check_text():
    """Bản tiếng Anh: mọi chữ có dấu tiếng Việt phải có bản dịch; phụ đề phải vừa 2 dòng, tiêu đề vừa 1 dòng."""
    texts = OUTRO_TEXT[:]
    for sc in SCENES:
        texts += [t for c in sc.captions for t in c[2:4]] + [pl[3] for pl in sc.pills]
    if LANG == "en":
        missing = [t for t in texts if t not in EN and any(ord(ch) > 127 and ch.isalpha() for ch in t)]
        if missing:
            raise SystemExit(f"thiếu bản dịch: {missing}")
    _, d = alpha_layer()
    for sc in SCENES:
        kw = text_size(d, KICKER[sc.part][0], F_SMALL)[0] + 46
        for _, _, title, sub in sc.captions:
            if text_size(d, tr(title), F_TITLE)[0] > PW - kw or len(wrap(d, tr(sub), F_SUB, PW)) > 2:
                raise SystemExit(f"phụ đề quá dài ({sc.name}): {tr(title)} / {tr(sub)}")


SCALE = TARGET_TOTAL / sum(s.base for s in SCENES)
for s in SCENES:
    s.dur = s.base * SCALE


# ---------------------------------------------------------------- vẽ

_img: dict[str, Image.Image] = {}


def shot_img(name):
    if name not in _img:
        _img[name] = Image.open(SHOTS / f"{name}.png").convert("RGB")
    return _img[name]


def camera_at(keys, p):
    if p <= keys[0][0]:
        return keys[0][1]
    for (p0, r0), (p1, r1) in zip(keys, keys[1:]):
        if p <= p1:
            return tuple(lerp(r0, r1, ease((p - p0) / max(p1 - p0, 1e-6))))
    return keys[-1][1]


def clamp_rect(name, rect):
    """Giữ khung camera nằm trong ảnh chụp (đẩy vào trong, không méo tỉ lệ)."""
    cw, ch = m(name)["size"]
    x, y, w, h = rect
    if w > cw:
        w, h = cw, cw * h / w
    if h > ch:
        h, w = ch, ch * w / h
    x = min(max(x, 0), cw - w)
    y = min(max(y, 0), ch - h)
    return (x, y, w, h)


_panel_cache: dict = {}


def render_panel(name, rect, bg):
    rect = clamp_rect(name, rect)
    key = (name, tuple(round(v, 1) for v in rect))
    if key in _panel_cache:
        return _panel_cache[key]
    x, y, w, h = rect
    dpr = m(name).get("dpr", 1)
    scale = min(PW / w, PH / h)
    dw, dh = int(round(w * scale)), int(round(h * scale))
    ox, oy = (PW - dw) // 2, (PH - dh) // 2
    panel = Image.new("RGB", (PW, PH), bg)
    part = shot_img(name).resize((dw, dh), Image.LANCZOS, box=(x * dpr, y * dpr, (x + w) * dpr, (y + h) * dpr))
    panel.paste(part, (ox, oy))
    out = (panel, (x, y, scale, PX + ox, PY + oy))
    if len(_panel_cache) > 64:
        _panel_cache.clear()
    _panel_cache[key] = out
    return out


def to_canvas(tf, sx, sy):
    x, y, scale, cx, cy = tf
    return cx + (sx - x) * scale, cy + (sy - y) * scale


def visible(p, p0, p1):
    if p < p0 or p > p1 + 1e-9:
        return 0.0
    return ease((p - p0) / 0.04)


def outline(d, b, color, g):
    x0, y0, x1, y1 = b
    pad = 8 + 18 * (1 - g)
    a = int(255 * g)
    d.rounded_rectangle((x0 - pad, y0 - pad, x1 + pad, y1 + pad), 14, outline=(255, 255, 255, int(200 * g)), width=10)
    d.rounded_rectangle((x0 - pad, y0 - pad, x1 + pad, y1 + pad), 14, outline=color + (a,), width=6)


def pill(d, x, y, text, color, g):
    text = tr(text)
    tw, th, top = text_size(d, text, F_PILL)
    pw, ph = tw + 40, th + 26
    x0 = min(max(x - pw / 2, PX + 14), PX + PW - pw - 14)
    y0 = min(max(y - ph / 2, PY + 14), PY + PH - ph - 14)
    a = int(255 * g)
    d.rounded_rectangle((x0 + 3, y0 + 5, x0 + pw + 3, y0 + ph + 5), 14, fill=(0, 0, 0, int(60 * g)))
    d.rounded_rectangle((x0, y0, x0 + pw, y0 + ph), 14, fill=color + (a,))
    d.text((x0 + 20, y0 + 13 - top), text, font=F_PILL, fill=(255, 255, 255, a))


def caption(d, part, title, sub, alpha):
    a = int(255 * alpha)
    title, sub = tr(title), tr(sub)
    label, color = KICKER[part]
    kw, kh, ktop = text_size(d, label, F_SMALL)
    d.rounded_rectangle((PX, CAP_Y + 2, PX + kw + 28, CAP_Y + 44), 10, fill=color + (a,))
    d.text((PX + 14, CAP_Y + 23 - kh / 2 - ktop), label, font=F_SMALL, fill=(255, 255, 255, a))
    tx = PX + kw + 28 + 18
    d.text((tx, CAP_Y - 8), title, font=F_TITLE, fill=INK + (a,))
    for i, line in enumerate(wrap(d, sub, F_SUB, PW)[:2]):
        d.text((PX, CAP_Y + 52 + i * 40), line, font=F_SUB, fill=INK_SOFT + (a,))


def draw_outro(canvas, tt):
    layer, d = alpha_layer()
    a1, a2, a3 = ease(tt / 0.25), ease((tt - 0.2) / 0.25), ease((tt - 0.4) / 0.25)
    for text, f, y, a, color in [("SCOPE · Polyp Segmentation", F_BIG, 300, a1, INK),
                                 ("Trang dự án và web demo chạy 4 model thật trên RTX 5060", F_MID, 420, a2, INK_SOFT),
                                 ("Dice khớp số nhóm đã ghi · So sánh với 3 baseline · Bảng I của paper", F_SUB, 490, a2,
                                  INK_SOFT),
                                 ("CV 2026", F_TITLE, 610, a3, PRIMARY)]:
        text = tr(text)
        tw = text_size(d, text, f)[0]
        d.text(((W - tw) / 2, y), text, font=f, fill=color + (int(255 * a),))
    chips = [("PraNet", "pranet"), ("Polyp-PVT", "polyp-pvt"), ("PVT-PraNet", "pvt-pranet"), ("SCOPE", "scope")]
    widths = [text_size(d, n, F_PILL)[0] + 40 for n, _ in chips]
    x = (W - sum(widths) - 24 * 3) / 2
    for (n, k), w in zip(chips, widths):
        a = int(255 * a3)
        d.rounded_rectangle((x, 740, x + w, 796), 14, fill=SERIES[k] + (a,))
        tw, th, top = text_size(d, n, F_PILL)
        d.text((x + 20, 768 - th / 2 - top), n, font=F_PILL, fill=(255, 255, 255, a))
        x += w + 24
    canvas.paste(layer, (0, 0), layer)


def render_frame(scene, t):
    p = min(t / scene.dur / CONTENT_HOLD, 1.0)
    canvas = (BOARD_PLAIN if scene.outro else BOARD).copy()
    if scene.outro:
        draw_outro(canvas, p)
        return canvas
    idx = max(i for i, (p0, _) in enumerate(scene.shots) if p >= p0 or i == 0)
    rect = camera_at(scene.camera, p)
    panel, tf = render_panel(scene.shots[idx][1], rect, scene.bg)
    if idx > 0:
        blend = ease((p - scene.shots[idx][0]) / 0.04)
        if blend < 1:
            prev, _ = render_panel(scene.shots[idx - 1][1], rect, scene.bg)
            panel = Image.blend(prev, panel, blend)
    canvas.paste(panel, (PX, PY), PANEL_MASK)

    boxes = []
    for p0, p1, b, color, spot in scene.highlights:
        g = visible(p, p0, p1)
        if g > 0:
            x0, y0 = to_canvas(tf, b[0], b[1])
            x1, y1 = to_canvas(tf, b[2], b[3])
            boxes.append(((x0, y0, x1, y1), color, spot, g))
    spots = [(b, g) for b, _, spot, g in boxes if spot]
    if spots:  # làm tối phần còn lại của khung để mắt dồn vào vùng được khoanh
        g = max(g for _, g in spots)
        mask = Image.new("L", (W, H), 0)
        md = ImageDraw.Draw(mask)
        md.rounded_rectangle((PX, PY, PX + PW - 1, PY + PH - 1), 20, fill=int(120 * g))
        for (x0, y0, x1, y1), _ in spots:
            md.rounded_rectangle((x0 - 8, y0 - 8, x1 + 8, y1 + 8), 14, fill=0)
        canvas.paste((15, 20, 35), (0, 0), mask)

    layer, d = alpha_layer()
    for b, color, _, g in boxes:
        outline(d, b, color, g)
    for p0, p1, anchor, text, color in scene.pills:
        g = visible(p, p0, p1)
        if g > 0:
            if anchor[0] == "panel":
                tw = text_size(d, tr(text), F_PILL)[0]
                x, y = PX + anchor[1] + (tw + 40) / 2, PY + anchor[2] + 28
            else:
                x, y = to_canvas(tf, *anchor)
            pill(d, x, y + 12 * (1 - g), text, color, g)
    # phụ đề theo cùng nhịp nén với animation; phụ đề cuối giữ đến hết cảnh
    for c0, c1, title, sub in scene.captions:
        t0 = c0 * CONTENT_HOLD * scene.dur
        t1 = scene.dur if c1 >= 1.0 else c1 * CONTENT_HOLD * scene.dur
        if t0 <= t <= t1:
            a = min(1.0, (t - t0) / 0.3, (t1 - t) / 0.3 if c1 < 1.0 else 1.0)
            if a > 0:
                caption(d, scene.part, title, sub, a)
    canvas.paste(layer, (0, 0), layer)
    return canvas


# ---------------------------------------------------------------- âm thanh: chỉ pad nhẹ, không SFX

def pad_audio(total):
    rng = np.random.default_rng(3)
    n = int(total * SR)
    t = np.arange(n) / SR
    pad = np.zeros(n)
    for f, a in [(220.0, 1.0), (277.18, 0.7), (329.63, 0.8), (440.0, 0.35)]:
        pad += a * np.sin(2 * math.pi * f * t + rng.uniform(0, 6)) * (0.75 + 0.25 * np.sin(2 * math.pi * 0.07 * t + f))
    pad /= np.abs(pad).max()
    fade = np.minimum(1, t / 2.0) * np.minimum(1, np.maximum(total - t, 0) / 2.5)
    return 0.12 * pad * fade


def main():
    check_numbers()
    check_text()
    total = sum(s.dur for s in SCENES)
    print(f"{len(SCENES)} cảnh, tổng {total:.1f}s (scale {SCALE:.3f})", flush=True)
    sfx = "-en" if LANG == "en" else ""
    silent = OUT / f"explainer-silent{sfx}.mp4"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-maxrate", "2600k",
           "-bufsize", "5200k", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(silent)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    only = set(sys.argv[1:])
    start, last = 0.0, None
    for scene in SCENES:
        frames = int(round(scene.dur * FPS))
        for i in range(frames):
            t = i / FPS
            frame = render_frame(scene, t)
            if last is not None and t < FADE_IN:
                frame = Image.blend(last, frame, ease(t / FADE_IN))
            if only and scene.name in only and i in (int(frames * 0.15), int(frames * 0.45), int(frames * 0.7), frames - 1):
                frame.save(OUT / f"preview{sfx}-{scene.name}-{i}.png")
            proc.stdin.write(frame.tobytes())
        last = frame
        start += frames / FPS
        print(f"  {scene.name}: {frames} frame ({start:.1f}s)", flush=True)
    proc.stdin.close()
    if proc.wait() != 0:
        raise SystemExit("ffmpeg lỗi khi dựng video câm")
    final = OUT / f"polyp-demo{sfx}.mp4"
    if LANG == "en":  # bản tiếng Anh không có tiếng: không track âm thanh
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(silent), "-c:v", "copy", "-an",
                        "-movflags", "+faststart", str(final)], check=True)
    else:
        audio = OUT / f"explainer-audio{sfx}.wav"
        write_wav(audio, pad_audio(start))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(silent), "-i", str(audio), "-c:v", "copy",
                        "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", str(final)], check=True)
    print("xong:", final, flush=True)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    main()
