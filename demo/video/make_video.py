"""Dựng video demo (không lồng tiếng) từ ảnh chụp giao diện thật.

Bước 1: node demo/video/capture.mjs      (server demo phải đang chạy ở :8000 với engine torch)
Bước 2: python demo/video/make_video.py  -> demo/video/out/polyp-demo.mp4

Phong cách theo skill cppro-explainer-video: nền whiteboard, vẽ từng frame bằng PIL, pipe rawvideo
qua ffmpeg; một TARGET_TOTAL chia đều theo base_dur từng cảnh; animation xong trong 78% đầu mỗi cảnh
(CONTENT_HOLD) để cuối cảnh đứng yên; âm thanh = pad nhẹ + SFX ngắn + tự lấp khoảng lặng.
Khổ ngang 1920x1080 vì đây là video dự phòng khi trình chiếu dashboard ngang.
Mọi số liệu trên phụ đề lấy từ lần chạy verify_models / API với model thật (08.12.2026).
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
SHOTS = HERE / "shots"
OUT = HERE / "out"
SAMPLES = HERE.parent / "samples" / "images"
OUT.mkdir(exist_ok=True)

W, H, FPS = 1920, 1080, 30
TARGET_TOTAL = 105.0
CONTENT_HOLD = 0.78
FADE_IN = 0.4  # giây hoà từ cảnh trước

# Khung chứa ảnh chụp giao diện
PX, PY, PW, PH = 160, 18, 1600, 900
CAP_Y = 940

INK = (27, 33, 48)
INK_SOFT = (92, 101, 120)
INK_MUTE = (152, 161, 178)
PRIMARY = (43, 92, 230)
PRANET = (199, 120, 0)
MINT = (47, 203, 155)
AMBER = (245, 165, 36)
DANGER = (229, 72, 77)
DARK = (17, 21, 31)

FONT_DIR = Path("C:/Windows/Fonts")


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_DIR / name), size)


F_TITLE = font("segoeuib.ttf", 44)
F_SUB = font("segoeui.ttf", 30)
F_PILL = font("segoeuib.ttf", 30)
F_BIG = font("segoeuib.ttf", 76)
F_MID = font("seguisb.ttf", 40)
F_AVATAR = font("segoeuib.ttf", 34)
F_SMALL = font("seguisb.ttf", 24)

# ---------------------------------------------------------------- nền whiteboard

def make_board(plain: bool = False) -> Image.Image:
    rng = np.random.default_rng(7)
    base = np.full((H, W, 3), (247, 245, 239), np.float32)
    grid = np.zeros((H, W), np.float32)
    grid[::40, :] = 1
    grid[:, ::40] = 1
    base -= grid[..., None] * np.array([10, 11, 14], np.float32)
    base += rng.normal(0, 2.2, (H, W, 1)).astype(np.float32)
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
    base *= (1 - 0.10 * np.clip(d - 0.55, 0, None))[..., None]
    board = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
    if plain:
        return board
    # bóng của khung ảnh
    shadow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(shadow).rounded_rectangle((PX + 6, PY + 14, PX + PW + 6, PY + PH + 18), 22, fill=70)
    shadow = shadow.filter(ImageFilter.GaussianBlur(18))
    board.paste(Image.new("RGB", (W, H), (60, 70, 110)), (0, 0), shadow)
    return board


BOARD = make_board()
BOARD_PLAIN = make_board(plain=True)
PANEL_MASK = Image.new("L", (PW, PH), 0)
ImageDraw.Draw(PANEL_MASK).rounded_rectangle((0, 0, PW - 1, PH - 1), 20, fill=255)

# ---------------------------------------------------------------- tiện ích


def ease(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def lerp(a, b, t):
    return [x + (y - x) * t for x, y in zip(a, b)]


_shot_cache: dict[str, Image.Image] = {}


def shot(name: str) -> Image.Image:
    if name not in _shot_cache:
        path = SAMPLES / name if name.endswith(".png") and (SAMPLES / name).exists() else SHOTS / f"{name}.png"
        _shot_cache[name] = Image.open(path).convert("RGB")
    return _shot_cache[name]


def camera_at(keys, p):
    """keys: [(p, (x, y, w, h))]. Nội suy có easing giữa hai mốc."""
    if p <= keys[0][0]:
        return keys[0][1]
    for (p0, r0), (p1, r1) in zip(keys, keys[1:]):
        if p <= p1:
            return lerp(r0, r1, ease((p - p0) / max(p1 - p0, 1e-6)))
    return keys[-1][1]


def render_panel(name: str, rect, bg) -> tuple[Image.Image, tuple]:
    """Vẽ vùng rect của ảnh chụp vào khung PWxPH (vừa khung, giữ tỉ lệ). Trả ảnh và phép biến đổi toạ độ."""
    x, y, w, h = rect
    scale = min(PW / w, PH / h)
    dw, dh = int(round(w * scale)), int(round(h * scale))
    ox, oy = (PW - dw) // 2, (PH - dh) // 2
    panel = Image.new("RGB", (PW, PH), bg)
    img = shot(name)
    part = img.resize((dw, dh), Image.BILINEAR, box=(x, y, x + w, y + h))
    panel.paste(part, (ox, oy))
    return panel, (x, y, scale, PX + ox, PY + oy)


def to_canvas(tf, sx, sy):
    x, y, scale, cx, cy = tf
    return cx + (sx - x) * scale, cy + (sy - y) * scale


def text_size(draw, text, f):
    b = draw.textbbox((0, 0), text, font=f)
    return b[2] - b[0], b[3] - b[1], b[1]


def wrap(draw, text, f, width):
    words, lines, line = text.split(" "), [], ""
    for word in words:
        trial = f"{line} {word}".strip()
        if text_size(draw, trial, f)[0] <= width:
            line = trial
        else:
            lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


def alpha_layer():
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    return layer, ImageDraw.Draw(layer)


def pill(draw, x, y, text, color, alpha=1.0, f=F_PILL, anchor="mm"):
    tw, th, top = text_size(draw, text, f)
    pw, ph = tw + 40, th + 26
    if anchor == "mm":
        x0, y0 = x - pw / 2, y - ph / 2
    else:  # lt
        x0, y0 = x, y
    a = int(255 * alpha)
    draw.rounded_rectangle((x0 + 3, y0 + 5, x0 + pw + 3, y0 + ph + 5), 14, fill=(0, 0, 0, int(60 * alpha)))
    draw.rounded_rectangle((x0, y0, x0 + pw, y0 + ph), 14, fill=color + (a,))
    draw.text((x0 + 20, y0 + 13 - top), text, font=f, fill=(255, 255, 255, a))


def avatar(draw, cx, cy, r, color, letter, name, bubble, alpha=1.0):
    a = int(255 * alpha)
    draw.ellipse((cx - r + 3, cy - r + 5, cx + r + 3, cy + r + 5), fill=(0, 0, 0, int(50 * alpha)))
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=color + (a,), outline=(255, 255, 255, a), width=4)
    tw, th, top = text_size(draw, letter, F_AVATAR)
    draw.text((cx - tw / 2, cy - th / 2 - top), letter, font=F_AVATAR, fill=(255, 255, 255, a))
    # bong bóng thoại
    text = f"{name}: {bubble}"
    tw, th, top = text_size(draw, text, F_SMALL)
    bx, by = cx + r + 14, cy - th / 2 - 14
    draw.rounded_rectangle((bx, by, bx + tw + 32, by + th + 28), 14, fill=(255, 255, 255, a), outline=color + (a,), width=3)
    draw.polygon([(bx + 2, cy - 8), (bx - 12, cy), (bx + 2, cy + 8)], fill=color + (a,))
    draw.text((bx + 16, by + 14 - top), text, font=F_SMALL, fill=INK + (a,))


def highlight(draw, box, color, grow, alpha=1.0):
    x0, y0, x1, y1 = box
    pad = 10 + 18 * (1 - grow)
    a = int(255 * alpha * grow)
    draw.rounded_rectangle((x0 - pad, y0 - pad, x1 + pad, y1 + pad), 16, outline=color + (a,), width=6)


def caption(draw, title, sub, alpha):
    if alpha <= 0:
        return
    a = int(255 * alpha)
    draw.text((PX, CAP_Y - 8), title, font=F_TITLE, fill=INK + (a,))
    if sub:
        for i, line in enumerate(wrap(draw, sub, F_SUB, PW)[:2]):
            draw.text((PX, CAP_Y + 52 + i * 40), line, font=F_SUB, fill=INK_SOFT + (a,))


# ---------------------------------------------------------------- cảnh

FULL = (0, 0, 1920, 1080)
VIEW_SEG = (250, 150, 1110, 624)          # khung xem màn Phân đoạn
VIEW_CMP = (255, 10, 1100, 619)           # ô chỉ số + hai khung xem màn So sánh
SCOPE_IMG_CMP = (815, 277, 506, 352)      # ảnh SCOPE trong màn So sánh


class Scene:
    def __init__(self, name, base, shots, camera, captions, highlights=(), pills=(), avatars=(), bg=(233, 237, 243),
                 board_only=False, sfx=()):
        self.name, self.base = name, base
        self.shots, self.camera, self.captions = shots, camera, captions
        self.highlights, self.pills, self.avatars = highlights, pills, avatars
        self.bg, self.board_only, self.sfx = bg, board_only, sfx


SCENES = [
    Scene("hook", 7,
          shots=[(0.0, "etis_149.png"), (0.55, "05_cmp_etis")],
          camera=[(0.0, (0, 0, 1225, 966)), (0.55, (0, 0, 1225, 966)), (0.56, SCOPE_IMG_CMP)],
          bg=DARK,
          captions=[(0.0, 0.52, "Polyp này chỉ chiếm 1.18% bức ảnh.", "Ảnh ETIS — bộ dữ liệu model chưa từng thấy khi train. Model của nhóm có tìm ra không?"),
                    (0.52, 1.0, "SCOPE tìm ra: Dice 93.28%", "Viền xanh liền là dự đoán, viền vàng đứt là ground truth do bộ dữ liệu cung cấp.")],
          pills=[(0.62, 1.0, (1068, 600), "SCOPE · Dice 93.28%", PRIMARY)],
          sfx=[(0.0, "whoosh"), (0.56, "pop"), (0.62, "ting")]),
    Scene("app", 8,
          shots=[(0.0, "01_home")],
          camera=[(0.0, FULL)],
          captions=[(0.0, 1.0, "Web demo chạy model thật của nhóm",
                     "SCOPE và PraNet chạy trên RTX 5060, đúng checkpoint trong paper. Ba màn hình: Phân đoạn, So sánh model, Kết quả paper.")],
          highlights=[(0.08, 0.45, (16, 140, 224, 270), PRIMARY), (0.40, 0.75, (16, 855, 224, 1055), MINT),
                      (0.70, 1.0, (1365, 167, 1896, 892), AMBER)],
          pills=[(0.12, 0.45, (420, 205), "3 màn hình", PRIMARY), (0.44, 0.75, (420, 950), "Engine torch · GPU", (19, 134, 95)),
                 (0.74, 1.0, (1630, 930), "12 ca định tính của paper", (154, 93, 0))],
          sfx=[(0.0, "whoosh"), (0.08, "click"), (0.40, "click"), (0.70, "click")]),
    Scene("seen", 8,
          shots=[(0.0, "02_seen_scope")],
          camera=[(0.0, FULL), (0.35, VIEW_SEG)],
          captions=[(0.0, 1.0, "Ca điển hình — ClinicDB (miền seen)",
                     "Viền SCOPE ôm sát ground truth: Dice 95.59%. PraNet cũng tốt ở ca này (95.36%).")],
          highlights=[(0.40, 1.0, (284, 277, 1325, 737), PRIMARY)],
          pills=[(0.48, 1.0, (400, 700), "SCOPE · Dice 95.59%", PRIMARY)],
          sfx=[(0.0, "whoosh"), (0.40, "click"), (0.48, "ting")]),
    Scene("small", 10,
          shots=[(0.0, "03_small_scope"), (0.5, "04_small_pranet")],
          camera=[(0.0, VIEW_SEG), (0.12, (440, 270, 680, 383))],
          captions=[(0.0, 0.5, "Polyp rất nhỏ — ColonDB (miền unseen)", "SCOPE khoanh đúng vùng polyp: Dice 79.15%."),
                    (0.5, 1.0, "Cùng ảnh, chuyển sang PraNet", "Vùng PraNet khoanh không trùng polyp: Dice 0%. Đổi model không cần chạy lại, kết quả đã có sẵn.")],
          highlights=[(0.16, 0.48, (745, 455, 805, 515), PRIMARY), (0.55, 1.0, (970, 540, 1025, 615), PRANET),
                      (0.62, 1.0, (745, 455, 805, 515), AMBER)],
          pills=[(0.18, 0.48, (700, 590), "SCOPE · Dice 79.15%", PRIMARY), (0.58, 1.0, (700, 590), "PraNet · Dice 0%", PRANET)],
          sfx=[(0.0, "whoosh"), (0.12, "ting"), (0.5, "pop"), (0.58, "thump")]),
    Scene("compare", 10,
          shots=[(0.0, "05_cmp_etis")],
          camera=[(0.0, FULL), (0.30, VIEW_CMP)],
          captions=[(0.0, 1.0, "So sánh hai model trên cùng một ảnh ETIS",
                     "SCOPE hơn PraNet 57.95 điểm Dice. Theo paper, khác biệt chủ yếu đến từ encoder (PVTv2-B2 so với Res2Net-50).")],
          highlights=[(0.36, 1.0, (264, 24, 1070, 147), MINT)],
          avatars=[(0.42, 1.0, (325, 590), PRANET, "P", "PraNet", "Res2Net-50 · Dice 35.32%"),
                   (0.52, 1.0, (852, 590), PRIMARY, "S", "SCOPE", "PVTv2-B2 · Dice 93.28%")],
          sfx=[(0.0, "whoosh"), (0.36, "click"), (0.42, "pop"), (0.52, "pop")]),
    Scene("honest", 12,
          shots=[(0.0, "06_cmp_pranet_better"), (0.5, "07_cmp_scope_fails")],
          camera=[(0.0, VIEW_CMP)],
          captions=[(0.0, 0.5, "Không phải ca nào SCOPE cũng thắng", "CVC-300 #152: PraNet 93.59%, SCOPE 71.28%."),
                    (0.5, 1.0, "Có ca cả hai đều trượt", "ColonDB #379: SCOPE 9.84%, PraNet 0%. Demo giữ các ca này để không chọn lọc kết quả.")],
          highlights=[(0.08, 0.48, (264, 24, 1070, 147), PRANET), (0.56, 1.0, (264, 24, 1070, 147), DANGER)],
          sfx=[(0.0, "whoosh"), (0.08, "click"), (0.5, "pop"), (0.56, "thump")]),
    Scene("stages", 11,
          shots=[(0.0, "08_stage_c0"), (0.25, "08_stage_c1"), (0.5, "08_stage_c2"), (0.75, "08_stage_c3")],
          camera=[(0.0, (250, 150, 1340, 754))],
          captions=[(0.0, 1.0, "Xem từng tầng coarse-to-fine: c0 → c3",
                     "Một lần chạy trả đủ 4 tầng, đổi tầng không gọi lại model. ColonDB #206, SCOPE: 90.52 → 82.21 → 86.36 → 89.23 (Dice %).")],
          highlights=[(0.02, 1.0, (284, 813, 1325, 893), PRIMARY)],
          pills=[(0.04, 0.25, (410, 330), "c0 · Dice 90.52%", PRIMARY), (0.25, 0.5, (410, 330), "c1 · Dice 82.21%", PRIMARY),
                 (0.5, 0.75, (410, 330), "c2 · Dice 86.36%", PRIMARY), (0.75, 1.0, (410, 330), "c3 · Dice 89.23%", PRIMARY)],
          sfx=[(0.0, "whoosh"), (0.04, "tick"), (0.25, "tick"), (0.5, "tick"), (0.75, "ting")]),
    Scene("paper", 10,
          shots=[(0.0, "09_paper")],
          camera=[(0.0, FULL)],
          captions=[(0.0, 1.0, "Trên toàn bộ tập test — Bảng I của paper",
                     "SCOPE đạt Dice trung bình 87.11%, hơn PraNet 8.44 điểm; ở miền unseen hơn 10.72 điểm (ETIS hơn 17.29).")],
          highlights=[(0.10, 1.0, (264, 24, 657, 147), PRIMARY), (0.35, 1.0, (1503, 24, 1896, 147), AMBER)],
          sfx=[(0.0, "whoosh"), (0.10, "click"), (0.35, "click")]),
    Scene("verified", 9,
          shots=[(0.0, "05_cmp_etis"), (0.5, "10_cmp_etis_en")],
          camera=[(0.0, FULL)],
          captions=[(0.0, 0.5, "Đã kiểm chứng với số nhóm đã ghi",
                     "Dice trên demo khớp 24/24 dòng (12 ảnh × 2 model), lệch 0.000000."),
                    (0.5, 1.0, "Có giao diện tiếng Anh", "Nút VI / EN ở góc trái; đổi ngôn ngữ không chạy lại model.")],
          highlights=[(0.55, 1.0, (24, 84, 104, 118), PRIMARY)],
          pills=[(0.08, 0.5, (960, 520), "Khớp 24/24 · lệch 0.000000", (19, 134, 95)), (0.58, 1.0, (330, 160), "VI / EN", PRIMARY)],
          sfx=[(0.0, "whoosh"), (0.08, "ting"), (0.55, "click")]),
    Scene("outro", 6, shots=[], camera=[], board_only=True, captions=[],
          sfx=[(0.0, "whoosh"), (0.2, "ting")]),
]

SCALE = TARGET_TOTAL / sum(s.base for s in SCENES)
for s in SCENES:
    s.dur = s.base * SCALE


def visible(p, p0, p1):
    """Độ hiện (0..1) của phần tử xuất hiện trong [p0, p1] theo tiến độ nội dung p."""
    if p < p0 or p > p1 + 1e-9:
        return 0.0
    return ease((p - p0) / 0.04)


def draw_outro(canvas: Image.Image, tt: float):
    layer, d = alpha_layer()
    a1, a2, a3 = ease(tt / 0.25), ease((tt - 0.2) / 0.25), ease((tt - 0.4) / 0.25)
    for text, f, y, a, color in [("SCOPE · Polyp Segmentation", F_BIG, 330, a1, INK),
                                 ("Demo web chạy model thật của nhóm trên RTX 5060", F_MID, 450, a2, INK_SOFT),
                                 ("Dice khớp số đã ghi · So sánh với PraNet · Bảng I của paper", F_SUB, 520, a2, INK_SOFT),
                                 ("CV 2026", F_TITLE, 640, a3, PRIMARY)]:
        tw = text_size(d, text, f)[0]
        d.text(((W - tw) / 2, y), text, font=f, fill=color + (int(255 * a),))
    avatar(d, 700, 800, 40, PRANET, "P", "PraNet", "Res2Net-50", a3)
    avatar(d, 1060, 800, 40, PRIMARY, "S", "SCOPE", "PVTv2-B2", a3)
    canvas.paste(layer, (0, 0), layer)


def render_frame(scene: Scene, t: float) -> Image.Image:
    p_raw = t / scene.dur
    p = min(p_raw / CONTENT_HOLD, 1.0)
    canvas = (BOARD_PLAIN if scene.board_only else BOARD).copy()
    if scene.board_only:
        draw_outro(canvas, p)
        return canvas
    # ảnh chụp (có hoà giữa hai ảnh khi đổi)
    current = [i for i, (p0, _) in enumerate(scene.shots) if p >= p0]
    idx = current[-1] if current else 0
    rect = camera_at(scene.camera, p)
    panel, tf = render_panel(scene.shots[idx][1], rect, scene.bg)
    if idx > 0:
        blend = ease((p - scene.shots[idx][0]) / 0.05)
        if blend < 1:
            prev_rect = camera_at(scene.camera, scene.shots[idx][0] - 1e-4)
            prev, _ = render_panel(scene.shots[idx - 1][1], prev_rect, scene.bg)
            panel = Image.blend(prev, panel, blend)
    canvas.paste(panel, (PX, PY), PANEL_MASK)

    layer, d = alpha_layer()
    for p0, p1, box, color in scene.highlights:
        g = visible(p, p0, p1)
        if g > 0:
            x0, y0 = to_canvas(tf, box[0], box[1])
            x1, y1 = to_canvas(tf, box[2], box[3])
            highlight(d, (x0, y0, x1, y1), color, g)
    for p0, p1, anchor, text, color in scene.pills:
        g = visible(p, p0, p1)
        if g > 0:
            x, y = to_canvas(tf, *anchor)
            pill(d, x, y + 12 * (1 - g), text, color, g)
    for p0, p1, anchor, color, letter, name, bubble in scene.avatars:
        g = visible(p, p0, p1)
        if g > 0:
            x, y = to_canvas(tf, *anchor)
            avatar(d, x, y + 14 * (1 - g), 34, color, letter, name, bubble, g)
    # phụ đề: thời gian thật (không nén), mờ vào/ra 0.3s
    for c0, c1, title, sub in scene.captions:
        t0, t1 = c0 * scene.dur, c1 * scene.dur
        if t0 <= t <= t1:
            a = min(1.0, (t - t0) / 0.3, (t1 - t) / 0.3 if c1 < 1.0 else 1.0)
            caption(d, title, sub, max(a, 0.0))
    canvas.paste(layer, (0, 0), layer)
    return canvas


# ---------------------------------------------------------------- âm thanh

SR = 44100


def env(n, attack, decay):
    t = np.arange(n) / SR
    return np.minimum(1, t / max(attack, 1e-4)) * np.exp(-t / decay)


def sfx(kind: str, rng) -> np.ndarray:
    if kind == "whoosh":
        n = int(0.55 * SR)
        noise = rng.normal(0, 1, n)
        smooth = np.convolve(noise, np.ones(40) / 40, mode="same")
        shape = np.sin(np.linspace(0, math.pi, n)) ** 2
        return 0.35 * smooth * shape
    if kind == "click":
        n = int(0.06 * SR)
        t = np.arange(n) / SR
        return 0.45 * np.sin(2 * math.pi * 1800 * t) * env(n, 0.001, 0.012)
    if kind == "tick":
        n = int(0.05 * SR)
        t = np.arange(n) / SR
        return 0.35 * np.sin(2 * math.pi * 2600 * t) * env(n, 0.0005, 0.008)
    if kind == "pop":
        n = int(0.12 * SR)
        t = np.arange(n) / SR
        f = 500 + 900 * np.exp(-t / 0.03)
        return 0.45 * np.sin(2 * math.pi * np.cumsum(f) / SR) * env(n, 0.002, 0.04)
    if kind == "thump":
        n = int(0.25 * SR)
        t = np.arange(n) / SR
        return 0.6 * np.sin(2 * math.pi * 95 * t) * env(n, 0.003, 0.07)
    if kind == "ting":
        n = int(0.9 * SR)
        t = np.arange(n) / SR
        tone = np.sin(2 * math.pi * 1318.5 * t) + 0.4 * np.sin(2 * math.pi * 2637 * t)
        return 0.22 * tone * env(n, 0.002, 0.25)
    if kind == "soft":
        n = int(0.04 * SR)
        t = np.arange(n) / SR
        return 0.07 * np.sin(2 * math.pi * 2200 * t) * env(n, 0.0005, 0.006)
    raise ValueError(kind)


def build_audio(total: float, cues: list[tuple[float, str]]) -> np.ndarray:
    rng = np.random.default_rng(3)
    n = int(total * SR) + SR
    out = np.zeros(n)
    t = np.arange(n) / SR
    # pad hoà âm nhẹ, liên tục
    pad = np.zeros(n)
    for f, a in [(220.0, 1.0), (277.18, 0.7), (329.63, 0.8), (440.0, 0.35)]:
        pad += a * np.sin(2 * math.pi * f * t + rng.uniform(0, 6)) * (0.75 + 0.25 * np.sin(2 * math.pi * 0.07 * t + f))
    pad /= np.abs(pad).max()
    fade = np.minimum(1, t / 2.0) * np.minimum(1, np.maximum(total - t, 0) / 2.5)
    out += 0.06 * pad * fade
    # SFX thật
    windows = []
    for at, kind in cues:
        clip = sfx(kind, rng)
        i = int(at * SR)
        out[i:i + len(clip)] += clip[: max(0, n - i)]
        windows.append((at, at + len(clip) / SR))
    # lấp khoảng lặng > 1.6s bằng tiếng tick rất nhỏ, cách nhau 0.85–1.25s
    windows.sort()
    merged = []
    for a, b in windows:
        if merged and a <= merged[-1][1] + 0.05:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    fillers = 0
    bounds = [[0.0, 0.0]] + merged + [[total, total]]
    for (a0, a1), (b0, _) in zip(bounds, bounds[1:]):
        gap = b0 - a1
        if gap > 1.6:
            pos = a1 + 0.9
            while pos < b0 - 0.6:
                clip = sfx("soft", rng)
                i = int(pos * SR)
                out[i:i + len(clip)] += clip[: max(0, n - i)]
                fillers += 1
                pos += rng.uniform(0.85, 1.25)
    print(f"audio: {len(cues)} cue, {fillers} tiếng lấp khoảng lặng", flush=True)
    out = out[: int(total * SR)]
    return out / max(1.0, np.abs(out).max() / 0.9)


def write_wav(path: Path, data: np.ndarray):
    pcm = (np.clip(data, -1, 1) * 32767).astype(np.int16)
    stereo = np.repeat(pcm[:, None], 2, axis=1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(stereo.tobytes())


# ---------------------------------------------------------------- dựng

def main():
    total = sum(s.dur for s in SCENES)
    print(f"{len(SCENES)} cảnh, tổng {total:.1f}s (scale {SCALE:.3f})", flush=True)
    silent = OUT / "video-silent.mp4"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-maxrate", "2200k",
           "-bufsize", "4400k", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(silent)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    cues, start, last = [], 0.0, None
    only = set(sys.argv[1:])  # tuỳ chọn: chỉ xuất frame xem thử của vài cảnh
    for scene in SCENES:
        frames = int(round(scene.dur * FPS))
        for p0, kind in scene.sfx:
            cues.append((start + p0 * CONTENT_HOLD * scene.dur, kind))
        for i in range(frames):
            t = i / FPS
            frame = render_frame(scene, t)
            if last is not None and t < FADE_IN:
                frame = Image.blend(last, frame, ease(t / FADE_IN))
            if only and scene.name in only and i in (int(frames * 0.2), int(frames * 0.6), frames - 1):
                frame.save(OUT / f"preview-{scene.name}-{i}.png")
            proc.stdin.write(frame.tobytes())
        last = frame
        start += frames / FPS
        print(f"  {scene.name}: {frames} frame", flush=True)
    proc.stdin.close()
    if proc.wait() != 0:
        raise SystemExit("ffmpeg lỗi khi dựng video câm")
    audio = OUT / "audio.wav"
    write_wav(audio, build_audio(start, cues))
    final = OUT / "polyp-demo.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(silent), "-i", str(audio), "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", str(final)], check=True)
    print("xong:", final, flush=True)


if __name__ == "__main__":
    main()
