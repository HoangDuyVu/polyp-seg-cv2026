"""How-to-use tutorial video (English, silent) built from real screenshots of the web demo.

Step 1: node demo/video/capture_tutorial.mjs   (demo server running on :8000 with the torch engine)
Step 2: python demo/video/make_tutorial.py     -> demo/video/out/polyp-tutorial-en.mp4

Each scene shows one step: a drawn cursor moves to the control, clicks (ripple), and the screenshot
switches to the state the real app showed after that click. No audio track at all (no music, no SFX).
Numbers in captions are the ones the app displayed during capture (real models, 08.12.2026).
"""
from __future__ import annotations

import json
import re
import subprocess
import sys

from PIL import Image, ImageDraw

import make_video as mv
from make_video import (BOARD, BOARD_PLAIN, FPS, H, INK, INK_SOFT, MINT, PANEL_MASK, PH, PRANET, PRIMARY, PW, PX, PY,
                        AMBER, W, alpha_layer, camera_at, ease, font, highlight, lerp, pill, render_panel, text_size,
                        to_canvas, wrap)

TUT = mv.SHOTS / "tutorial"
OUT = mv.OUT
STEPS = json.loads((TUT / "steps.json").read_text(encoding="utf-8"))

TARGET_TOTAL = 180.0
HOLD = mv.CONTENT_HOLD
FADE_IN = 0.4
CAP_Y = 936
TEAL = (19, 134, 95)

F_STEP = font("segoeuib.ttf", 24)
F_TITLE = font("segoeuib.ttf", 42)
F_BODY = font("segoeui.ttf", 30)
F_CHIP = font("seguisb.ttf", 22)
F_HERO = font("segoeuib.ttf", 72)
F_HERO_SUB = font("segoeui.ttf", 34)
F_CODE = font("consola.ttf", 30)

FULL = (0, 0, 1920, 1080)
DROP_ZOOM = (960, 444, 960, 540)
VIEW_ZOOM = (250, 160, 1110, 624)
MODEL_ZOOM = (240, 0, 1280, 720)
STAGE_ZOOM = (250, 150, 1340, 754)
CHART_ZOOM = (220, 555, 900, 506)

def tile(shot_name, i):
    """Number shown on tile i of a screenshot, e.g. '87ms' -> '87 ms', '6.29%' -> '6.29%'."""
    m = re.search(r"([+]?\d+(?:\.\d+)?)\s*(ms|%|pts)", STEPS[shot_name]["tileText"][i])
    return f"{m.group(1)} ms" if m.group(2) == "ms" else m.group(1) + m.group(2)


UP_MS, UP_AREA = tile("t04_result", 1), tile("t04_result", 2)
PN_MS, PN_AREA = tile("t07_pranet", 1), tile("t07_pranet", 2)
SAMPLE_DICE, SAMPLE_GT = tile("t10_sample", 0), re.search(r"Ground truth: ([\d.]+%)", STEPS["t10_sample"]["tileText"][2]).group(1)
CMP_DIFF = tile("t15_compare", 2).replace("pts", "").lstrip("+")

L = STEPS["t04_result"]["layout"]
TILES = L["tiles"]
IMG = STEPS["t04_result"]["image"]

_cache: dict[str, Image.Image] = {}


def tshot(name: str) -> Image.Image:
    if name not in _cache:
        _cache[name] = Image.open(TUT / f"{name}.png").convert("RGB")
    return _cache[name]


mv.shot = tshot  # render_panel() looks screenshots up through make_video.shot
UPLOAD_THUMB = Image.open(mv.HERE / "kvasir_test.png").convert("RGB")
UPLOAD_THUMB.thumbnail((64, 56))


def c(name):
    return tuple(STEPS[name]["cursor"])


def center(box):
    return ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)


def union(*boxes):
    return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))


# ---------------------------------------------------------------- step 12: more test images
# Picked by pick_extra.py, uploaded by capture_tutorial.mjs, Dice measured by measure_extra.py.

EXTRA_DIR = TUT / "extra"
EXTRA_SHOTS = sorted(k for k in STEPS if k.startswith("t21_extra_"))
MEASURED = json.loads((EXTRA_DIR / "measured.json").read_text(encoding="utf-8")) \
    if (EXTRA_DIR / "measured.json").exists() else {}
if EXTRA_SHOTS and set(STEPS[k]["item"]["file"] for k in EXTRA_SHOTS) - set(MEASURED):
    raise SystemExit("Run `python -m demo.video.measure_extra` first (Dice for the extra images).")

F_CARD_H = font("seguisb.ttf", 19)
F_CARD = font("segoeui.ttf", 21)
F_CARD_T = font("segoeuib.ttf", 27)
F_CARD_BIG = font("segoeuib.ttf", 46)
F_SUM_T = font("segoeuib.ttf", 40)
F_SUM = font("seguisb.ttf", 26)
F_SUM_S = font("segoeui.ttf", 22)
SEG0, SEG = 0.07, 0.138          # step 12 timing: first upload at SEG0, one image every SEG
SUMMARY_AT = 0.90
CARD_BOX = (1365, 167, 1896, 880)  # over the sample picker (viewport coordinates); fades out before each drop


def extra_rows():
    rows = []
    for k in EXTRA_SHOTS:
        item = STEPS[k]["item"]
        rows.append(dict(shot=k, item=item, **MEASURED[item["file"]]))
    return rows


def more_images_scene():
    rows = extra_rows()
    drop = center(L["drop"])
    shots = [(0.0, "t19_en"), (0.05, "t20_seg")]
    cursor = [(0.0, c("t19_en")), (0.035, c("t20_seg"))]
    clicks, chips = [0.04], []
    for i, row in enumerate(rows):
        s0 = SEG0 + SEG * i
        item = row["item"]
        img = Image.open(EXTRA_DIR / item["file"]).convert("RGB")
        w, h = img.size
        img.thumbnail((64, 56))
        cursor += [(s0, (1560, 1010)), (s0 + 0.032, drop), (s0 + 0.042, drop), (s0 + 0.07, (1290, 990))]
        clicks.append(s0 + 0.036)
        chips.append((s0, s0 + 0.036, img, item["source"].split("/")[1], f"{item['dataset']} test set · {w} × {h}"))
        shots.append((s0 + 0.04, row["shot"]))
    cursor.append((SUMMARY_AT, (1250, 1010)))
    mean = sum(r["dice"] for r in rows) / len(rows) * 100
    low = sorted(rows, key=lambda r: r["dice"])[:2]
    tail = ""
    if all(r["area"] < r["gt_area"] for r in low):
        tail = (f" The lowest two ({low[0]['item']['dataset']} {low[0]['dice'] * 100:.2f}%, "
                f"{low[1]['item']['dataset']} {low[1]['dice'] * 100:.2f}%) are cases where the outline covers only part of the dataset mask.")
    return Scene("more", 30, step=12, hold=0.95, shots=shots, cursor=cursor, clicks=clicks, chips=chips,
                 overlay=lambda canvas, tf, p: draw_more(canvas, tf, p, rows, mean),
                 captions=[(0.0, SUMMARY_AT, "Test more images",
                            f"{len(rows)} test images picked at random, none of them among the samples. Uploads have no "
                            "ground truth in the app, so the Dice on the right was measured afterwards against the dataset's mask."),
                           (SUMMARY_AT, 1.0, "Test more images", f"Mean Dice over these {len(rows)}: {mean:.2f}%.{tail}")])


_card_cache: dict[tuple, Image.Image] = {}


def outlined_thumb(row, box_w, box_h):
    """The uploaded image with the app's SCOPE outline (mint) and the dataset mask outline (amber)."""
    import cv2
    import numpy as np
    item, step = row["item"], STEPS[row["shot"]]
    img = np.array(Image.open(EXTRA_DIR / item["file"]).convert("RGB"))
    gt = np.array(Image.open(EXTRA_DIR / item["mask"]).convert("L")) > 128
    t = max(2, round(img.shape[1] / 140))
    gt_contours, _ = cv2.findContours(gt.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(img, gt_contours, -1, AMBER, t, cv2.LINE_AA)
    for poly in step["contours"]:
        cv2.polylines(img, [np.array(poly, np.int32)], True, MINT, t, cv2.LINE_AA)
    out = Image.fromarray(img)
    out.thumbnail((box_w, box_h), Image.LANCZOS)
    return out


def card_image(row, w, h):
    key = (row["shot"], w, h)
    if key in _card_cache:
        return _card_cache[key]
    card = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(card)
    d.rounded_rectangle((0, 0, w - 1, h - 1), 16, fill=(255, 255, 255, 255), outline=(214, 220, 232, 255), width=2)
    item = row["item"]
    d.text((20, 14), "CHECK AGAINST THE DATASET MASK", font=F_CARD_H, fill=(120, 129, 148, 255))
    d.text((20, 40), f"{item['dataset']} · {item['domain']} domain", font=F_CARD_T, fill=INK + (255,))
    d.text((20, 76), item["source"].split("/")[1], font=F_CARD, fill=INK_SOFT + (255,))
    thumb = outlined_thumb(row, w - 40, h - 250)
    card.paste(thumb, ((w - thumb.width) // 2, 110))
    y = 110 + thumb.height + 10
    d.line((20, y + 13, 48, y + 13), fill=MINT + (255,), width=5)
    d.text((56, y), "SCOPE (app)", font=F_CARD, fill=INK_SOFT + (255,))
    x = 56 + text_size(d, "SCOPE (app)", F_CARD)[0] + 26
    d.line((x, y + 13, x + 28, y + 13), fill=AMBER + (255,), width=5)
    d.text((x + 36, y), "dataset mask", font=F_CARD, fill=INK_SOFT + (255,))
    d.text((20, y + 34), f"Dice {row['dice'] * 100:.2f}%", font=F_CARD_BIG, fill=PRIMARY + (255,))
    d.text((20, y + 92), f"Mask covers {row['gt_area']:.2f}% · predicted {row['area']:.2f}%", font=F_CARD,
           fill=INK_SOFT + (255,))
    _card_cache[key] = card
    return card


def fade_rgba(img, alpha):
    if alpha >= 1:
        return img
    out = img.copy()
    out.putalpha(out.getchannel("A").point(lambda v: int(v * alpha)))
    return out


def draw_more(canvas, tf, p, rows, mean):
    idx = max([i for i in range(len(rows)) if p >= SEG0 + SEG * i + 0.04] or [-1])
    if idx >= 0 and p < SUMMARY_AT + 0.03:
        s0 = SEG0 + SEG * idx
        g = ease((p - s0 - 0.054) / 0.016) * (1 - ease((p - s0 - SEG + 0.004) / 0.012))
        if g > 0:
            x0, y0 = to_canvas(tf, CARD_BOX[0], CARD_BOX[1])
            x1, y1 = to_canvas(tf, CARD_BOX[2], CARD_BOX[3])
            card = card_image(rows[idx], int(x1 - x0), int(y1 - y0))
            canvas.paste(card, (int(x0), int(y0 + 10 * (1 - g))), fade_rgba(card, g))
    g = ease((p - SUMMARY_AT) / 0.03)
    if g <= 0:
        return
    canvas.paste((245, 246, 250), (PX, PY, PX + PW, PY + PH), _scaled_mask(PANEL_MASK, 165 * g))
    layer, d = alpha_layer()
    a = int(255 * g)
    cw, ch = 1040, 600
    x0, y0 = PX + (PW - cw) // 2, PY + (PH - ch) // 2 + int(14 * (1 - g))
    d.rounded_rectangle((x0 + 4, y0 + 8, x0 + cw + 4, y0 + ch + 8), 22, fill=(0, 0, 0, int(45 * g)))
    d.rounded_rectangle((x0, y0, x0 + cw, y0 + ch), 22, fill=(255, 255, 255, a), outline=(214, 220, 232, a), width=2)
    d.text((x0 + 40, y0 + 30), f"{len(rows)} random test images · SCOPE", font=F_SUM_T, fill=INK + (a,))
    d.text((x0 + 40, y0 + 86), "Dice against each dataset's own mask (measured outside the app)", font=F_SUM_S,
           fill=INK_SOFT + (a,))
    bar_x, bar_w, row_h, top = x0 + 420, 440, 56, y0 + 140
    for i, row in enumerate(rows):
        k = ease((p - SUMMARY_AT - 0.008 * i) / 0.03)
        y = top + i * row_h
        ak = int(255 * g)
        d.text((x0 + 40, y + 4), row["item"]["dataset"], font=F_SUM, fill=INK + (ak,))
        d.text((x0 + 200, y + 8), f"{row['item']['domain']} domain", font=F_SUM_S, fill=INK_SOFT + (ak,))
        d.rounded_rectangle((bar_x, y + 12, bar_x + bar_w, y + 30), 9, fill=(233, 237, 243, ak))
        d.rounded_rectangle((bar_x, y + 12, bar_x + max(18, bar_w * row["dice"] * k), y + 30), 9, fill=PRIMARY + (ak,))
        d.text((bar_x + bar_w + 24, y + 4), f"{row['dice'] * 100:.2f}%", font=F_SUM, fill=INK + (ak,))
    y = top + len(rows) * row_h + 6
    d.line((x0 + 40, y, x0 + cw - 40, y), fill=(214, 220, 232, a), width=2)
    d.text((x0 + 40, y + 14), "Mean", font=F_SUM_T, fill=INK + (a,))
    d.text((bar_x + bar_w + 24, y + 14), f"{mean:.2f}%", font=F_SUM_T, fill=PRIMARY + (a,))
    canvas.paste(layer, (0, 0), layer)


def _scaled_mask(mask, level):
    return mask.point(lambda v: int(v * level / 255))


class Scene:
    """All p values are content progress (0..1); animation finishes at HOLD of the scene's real time."""

    def __init__(self, name, base, step=None, shots=(), camera=((0.0, FULL),), cursor=(), clicks=(), press=(),
                 captions=(), highlights=(), pills=(), chips=(), card=None, overlay=None, hold=HOLD):
        self.name, self.base, self.step = name, base, step
        self.shots, self.camera, self.cursor = list(shots), list(camera), list(cursor)
        self.clicks, self.press = list(clicks), list(press)
        self.captions, self.highlights, self.pills = list(captions), list(highlights), list(pills)
        self.chips, self.card, self.overlay, self.hold = list(chips), card, overlay, hold


BLEND_S = 0.35  # screenshot crossfade, seconds

SCENES = [
    Scene("intro", 6, card="intro"),

    Scene("layout", 12, step=1,
          shots=[(0.0, "t01_home")],
          cursor=[(0.0, (1500, 700)), (0.10, (120, 210)), (0.28, (64, 101)), (0.44, (120, 960)),
                  (0.62, (1630, 420)), (0.80, (1630, 714))],
          highlights=[(0.08, 0.27, L["nav"], PRIMARY), (0.26, 0.43, L["lang"], PRIMARY),
                      (0.42, 0.61, L["status"], TEAL), (0.60, 0.79, L["picker"], AMBER),
                      (0.78, 1.0, L["drop"], PRIMARY)],
          pills=[(0.10, 0.27, (420, 207), "Three screens", PRIMARY), (0.28, 0.43, (250, 101), "Language", PRIMARY),
                 (0.44, 0.61, (410, 955), "Model status", TEAL), (0.62, 0.79, (1630, 940), "12 sample images", (154, 93, 0)),
                 (0.80, 1.0, (1630, 610), "Upload your own image", PRIMARY)],
          captions=[(0.0, 1.0, "The layout",
                     "Left: the three screens, the language switch and model status. Middle: the viewer. "
                     "Right: sample images and an upload box.")]),

    Scene("upload", 14, step=2,
          shots=[(0.0, "t01_home"), (0.40, "t02_drag"), (0.52, "t03_loading"), (0.80, "t04_result")],
          camera=[(0.0, FULL), (0.22, FULL), (0.36, DROP_ZOOM), (0.56, DROP_ZOOM), (0.70, FULL)],
          cursor=[(0.0, (760, 1000)), (0.40, (1631, 714)), (0.80, (1631, 714)), (0.92, (1500, 860))],
          press=[(0.06, 0.51)],
          clicks=[0.51],
          chips=[(0.04, 0.51, UPLOAD_THUMB, "kvasir_test.png", "622 × 529 · PNG")],
          pills=[(0.30, 0.51, (1631, 615), "Drop it here", PRIMARY),
                 (0.84, 1.0, (805, 800), "SCOPE's prediction", PRIMARY)],
          highlights=[(0.84, 1.0, IMG, PRIMARY)],
          captions=[(0.0, 0.52, "Upload an image",
                     "Drag a colonoscopy image (JPEG, PNG or BMP, up to 10 MB) onto the upload box, "
                     "or click the box to choose a file."),
                    (0.52, 1.0, "The model runs",
                     "A spinner shows while the model works. A moment later the predicted polyp outline "
                     "is drawn on your image.")]),

    Scene("read", 13, step=3,
          shots=[(0.0, "t04_result")],
          camera=[(0.0, FULL), (0.70, FULL), (0.82, VIEW_ZOOM)],
          cursor=[(0.0, (1500, 860)), (0.10, (460, 90)), (0.36, (873, 90)), (0.52, (1286, 90)), (0.80, (800, 762))],
          highlights=[(0.06, 0.33, TILES[0], PRIMARY), (0.33, 0.66, union(TILES[1], TILES[2]), TEAL),
                      (0.84, 1.0, STEPS["t04_result"]["legend"], AMBER)],
          pills=[(0.10, 0.33, (460, 190), "No ground truth for uploads", PRIMARY),
                 (0.37, 0.66, (873, 190), UP_MS, TEAL), (0.53, 0.66, (1286, 190), f"{UP_AREA} of the image", TEAL)],
          captions=[(0.0, 0.33, "Read the result",
                     "Dice shows a dash: an uploaded image has no ground-truth mask, so there is nothing to score it against."),
                    (0.33, 0.70, "Read the result",
                     f"Inference took {UP_MS} (the image is run at two sizes, 352 and 448). "
                     f"The predicted polyp covers {UP_AREA} of the image."),
                    (0.70, 1.0, "Read the result",
                     "The legend under the image: a solid outline is the prediction; a dashed outline is the "
                     "ground truth, shown only for sample images.")]),

    Scene("overlay", 12, step=4,
          shots=[(0.0, "t04_result"), (0.20, "t05_fill_off"), (0.46, "t04_result"), (0.62, "t06_opacity")],
          camera=[(0.0, FULL), (0.10, VIEW_ZOOM)],
          cursor=[(0.0, (800, 762)), (0.16, c("t05_fill_off")), (0.42, c("t05_fill_off")),
                  (0.56, tuple(STEPS["t06_opacity"]["dragFrom"])), (0.74, c("t06_opacity")), (0.90, (1100, 560))],
          clicks=[0.18, 0.44],
          press=[(0.58, 0.74)],
          highlights=[(0.16, 0.50, (660, 229, 708, 257), PRIMARY), (0.54, 1.0, STEPS["t06_opacity"]["range"], PRIMARY)],
          pills=[(0.22, 0.44, (684, 310), "Fill off: outline only", PRIMARY),
                 (0.76, 1.0, (1229, 310), "Opacity 60%", PRIMARY)],
          captions=[(0.0, 0.50, "Adjust the overlay",
                     "Fill turns the shaded area on or off. With fill off you see only the outline, "
                     "which makes the edges easier to judge."),
                    (0.50, 1.0, "Adjust the overlay",
                     "Drag the Opacity slider to make the fill stronger or lighter. "
                     "It changes only the drawing, not the prediction.")]),

    Scene("model", 11, step=5,
          shots=[(0.0, "t06_opacity"), (0.20, "t07_pranet"), (0.72, "t08_scope")],
          camera=[(0.0, VIEW_ZOOM), (0.10, MODEL_ZOOM)],
          cursor=[(0.0, (1100, 560)), (0.16, c("t07_pranet")), (0.30, (700, 120)), (0.62, (700, 120)),
                  (0.70, c("t08_scope")), (0.90, (800, 600))],
          clicks=[0.18, 0.70],
          highlights=[(0.16, 0.24, (370, 229, 418, 257), PRANET), (0.24, 0.68, union(TILES[0], TILES[1], TILES[2]), PRANET),
                      (0.72, 1.0, union(TILES[0], TILES[1], TILES[2]), PRIMARY)],
          pills=[(0.26, 0.68, (760, 420), f"PraNet: {PN_MS}, area {PN_AREA}", PRANET),
                 (0.74, 1.0, (760, 420), f"Back to SCOPE: {UP_MS}, area {UP_AREA}", PRIMARY)],
          captions=[(0.0, 0.66, "Switch models",
                     "Click PraNet to see the baseline model's outline and numbers for the same image."),
                    (0.66, 1.0, "Switch models",
                     "Click SCOPE to go back. Both results are already computed, so switching is instant.")]),

    Scene("stages", 13, step=6,
          shots=[(0.0, "t08_scope"), (0.14, "t09_stage_c0"), (0.36, "t09_stage_c1"), (0.58, "t09_stage_c2"),
                 (0.80, "t09_stage_c3")],
          camera=[(0.0, MODEL_ZOOM), (0.08, STAGE_ZOOM)],
          cursor=[(0.0, (800, 600)), (0.12, c("t09_stage_c0")), (0.34, c("t09_stage_c1")),
                  (0.56, c("t09_stage_c2")), (0.78, c("t09_stage_c3")), (0.92, (1100, 640))],
          clicks=[0.12, 0.34, 0.56, 0.78],
          highlights=[(0.10, 1.0, STEPS["t09_stage_c0"]["slider"], PRIMARY)],
          pills=[(0.14, 0.34, (414, 770), "c0 · Coarse map", PRIMARY), (0.36, 0.56, (675, 770), "c1 · Reverse attention 1", PRIMARY),
                 (0.58, 0.78, (935, 770), "c2 · Reverse attention 2", PRIMARY), (0.80, 1.0, (1150, 770), "c3 · Final output", PRIMARY)],
          captions=[(0.0, 1.0, "Step through the stages",
                     "The slider shows the network's coarse-to-fine outputs, from the rough c0 map to the final c3 "
                     "outline. The left and right arrow keys work too.")]),

    Scene("sample", 15, step=7,
          shots=[(0.0, "t09_stage_c3"), (0.20, "t10_sample"), (0.64, "t11_gt_off"), (0.82, "t12_gt_on")],
          camera=[(0.0, FULL), (0.50, FULL), (0.58, VIEW_ZOOM)],
          cursor=[(0.0, (1100, 640)), (0.17, c("t10_sample")), (0.30, (460, 90)), (0.48, (460, 90)),
                  (0.60, c("t11_gt_off")), (0.80, c("t12_gt_on")), (0.94, (760, 640))],
          clicks=[0.18, 0.62, 0.80],
          highlights=[(0.15, 0.22, (1754, 270, 1834, 352), AMBER), (0.26, 0.50, TILES[0], PRIMARY),
                      (0.26, 0.50, TILES[2], AMBER), (0.60, 1.0, (571, 229, 631, 257), AMBER)],
          pills=[(0.28, 0.50, (460, 190), f"Dice {SAMPLE_DICE}", PRIMARY), (0.30, 0.50, (1286, 190), f"Ground truth: {SAMPLE_GT} of image", (154, 93, 0)),
                 (0.66, 0.80, (805, 420), "Ground truth hidden", (154, 93, 0)),
                 (0.84, 1.0, (805, 420), "Dashed = ground truth", (154, 93, 0))],
          captions=[(0.0, 0.52, "Try a sample image",
                     f"Sample images come with a ground-truth mask, so the app scores the prediction: Dice {SAMPLE_DICE} "
                     "on this ETIS image, a dataset the model never saw in training."),
                    (0.52, 1.0, "Show or hide the ground truth",
                     "The Ground truth button toggles the dashed outline from the dataset, "
                     "so you can check the prediction against it.")]),

    Scene("chart", 12, step=8,
          shots=[(0.0, "t12_gt_on"), (0.16, "t13_chart"), (0.56, "t14_chart_hover")],
          camera=[(0.0, VIEW_ZOOM), (0.14, FULL), (0.30, FULL), (0.42, CHART_ZOOM)],
          cursor=[(0.0, (760, 640)), (0.14, (760, 640)), (0.30, (900, 900)), (0.54, c("t14_chart_hover")),
                  (1.0, c("t14_chart_hover"))],
          highlights=[(0.20, 0.40, STEPS["t13_chart"]["chart"], PRIMARY)],
          pills=[(0.02, 0.16, (805, 700), "Scroll down", PRIMARY)],
          captions=[(0.0, 0.40, "Dice by stage",
                     "Scroll down for a chart of Dice at every stage, for both models on the current image. "
                     "Click a stage there to see its outline."),
                    (0.40, 1.0, "Hover for exact values",
                     "Hover a stage to read both numbers. At c0 on this image: SCOPE 94.31%, PraNet 53.82%.")]),

    Scene("compare", 12, step=9,
          shots=[(0.0, "t14_chart_hover"), (0.18, "t15_compare")],
          camera=[(0.0, CHART_ZOOM), (0.10, FULL)],
          cursor=[(0.0, c("t14_chart_hover")), (0.16, c("t15_compare")), (0.40, (1080, 300)), (1.0, (1080, 300))],
          clicks=[0.16],
          highlights=[(0.12, 0.24, STEPS["t15_compare"]["navCompare"], PRIMARY),
                      (0.26, 1.0, union(TILES[0], TILES[1], TILES[2]), MINT),
                      (0.50, 1.0, STEPS["t15_compare"]["viewer"], PRIMARY)],
          pills=[(0.30, 1.0, (873, 190), f"SCOPE ahead by {CMP_DIFF} points", TEAL)],
          captions=[(0.0, 1.0, "Compare models",
                     "Compare models puts PraNet and SCOPE side by side on the same image, with each Dice score "
                     "and the difference between them.")]),

    Scene("paper", 13, step=10,
          shots=[(0.0, "t15_compare"), (0.14, "t16_paper"), (0.60, "t17_paper_hover")],
          camera=[(0.0, FULL), (0.50, FULL), (0.62, (960, 300, 960, 540))],
          cursor=[(0.0, (1080, 300)), (0.12, c("t16_paper")), (0.30, (460, 90)), (0.44, (460, 90)),
                  (0.58, c("t17_paper_hover")), (1.0, c("t17_paper_hover"))],
          clicks=[0.12],
          highlights=[(0.08, 0.20, STEPS["t16_paper"]["navPaper"], PRIMARY), (0.22, 0.52, TILES[0], PRIMARY),
                      (0.22, 0.52, TILES[1], TEAL)],
          pills=[(0.26, 0.52, (870, 190), "Mean Dice 87.11%, +8.44 over PraNet", PRIMARY)],
          captions=[(0.0, 0.50, "Paper results",
                     "Table I from the paper: mean Dice on each full test set. SCOPE averages 87.11%, "
                     "8.44 points above PraNet."),
                    (0.50, 1.0, "Hover a dataset",
                     "Hovering a group lists all five models. On ETIS, an unseen dataset, SCOPE scores 79.00% "
                     "against PraNet's 61.71%.")]),

    Scene("lang", 10, step=11,
          shots=[(0.0, "t17_paper_hover"), (0.22, "t18_vi"), (0.70, "t19_en")],
          camera=[(0.0, (960, 300, 960, 540)), (0.12, (0, 0, 960, 540))],
          cursor=[(0.0, c("t17_paper_hover")), (0.20, c("t18_vi")), (0.66, c("t19_en")), (1.0, c("t19_en"))],
          clicks=[0.20, 0.68],
          highlights=[(0.16, 1.0, L["lang"], PRIMARY)],
          pills=[(0.24, 0.66, (300, 101), "Tiếng Việt", PRIMARY), (0.72, 1.0, (300, 101), "English", PRIMARY)],
          captions=[(0.0, 1.0, "Switch language",
                     "VI / EN under the title switches every label between Vietnamese and English. "
                     "The app remembers your choice next time.")]),

    *([more_images_scene()] if EXTRA_SHOTS else []),

    Scene("outro", 7, card="outro"),
]

SCALE = TARGET_TOTAL / sum(s.base for s in SCENES)
for s in SCENES:
    s.dur = s.base * SCALE


def visible(p, p0, p1):
    if p < p0 or p > p1 + 1e-9:
        return 0.0
    return ease((p - p0) / 0.04)


def key_at(keys, p):
    if not keys:
        return None
    if p <= keys[0][0]:
        return keys[0][1]
    for (p0, a), (p1, b) in zip(keys, keys[1:]):
        if p <= p1:
            return tuple(lerp(a, b, ease((p - p0) / max(p1 - p0, 1e-6))))
    return keys[-1][1]


# ---------------------------------------------------------------- drawing


def draw_cursor(d, x, y, pressed):
    s = 1.45 * (0.9 if pressed else 1.0)
    pts = [(0, 0), (0, 25), (6.5, 19.5), (11, 29.5), (15, 27.8), (10.6, 18), (18.5, 18)]
    poly = [(x + px * s, y + py * s) for px, py in pts]
    d.polygon([(px + 3, py + 4) for px, py in poly], fill=(0, 0, 0, 70))
    d.polygon(poly, fill=(255, 255, 255, 255), outline=(20, 24, 34, 255), width=2)


def draw_ripple(d, x, y, k):
    r = 12 + 34 * k
    a = int(200 * (1 - k))
    d.ellipse((x - r, y - r, x + r, y + r), outline=PRIMARY + (a,), width=5)
    if k < 0.5:
        r2 = 10 * (1 - k)
        d.ellipse((x - r2, y - r2, x + r2, y + r2), fill=PRIMARY + (int(120 * (1 - 2 * k)),))


def draw_chip(d, x, y, alpha, thumb, line1, line2):
    w, h = max(300, 120 + max(text_size(d, line1, F_CHIP)[0], text_size(d, line2, F_CHIP)[0])), 76
    x0, y0 = x + 22, y + 26
    if x0 + w > PX + PW - 10:  # keep the chip inside the panel: hang it left of the cursor
        x0 = x - w - 10
    a = int(255 * alpha)
    d.rounded_rectangle((x0 + 4, y0 + 6, x0 + w + 4, y0 + h + 6), 14, fill=(0, 0, 0, int(55 * alpha)))
    d.rounded_rectangle((x0, y0, x0 + w, y0 + h), 14, fill=(255, 255, 255, a), outline=PRIMARY + (a,), width=3)
    d.text((x0 + 86, y0 + 12), line1, font=F_CHIP, fill=INK + (a,))
    d.text((x0 + 86, y0 + 42), line2, font=F_CHIP, fill=INK_SOFT + (a,))
    return (int(x0 + 12), int(y0 + (h - thumb.height) / 2))


def draw_caption(d, step, title, body, alpha):
    if alpha <= 0:
        return
    a = int(255 * alpha)
    label = f"STEP {step}"
    tw, th, top = text_size(d, label, F_STEP)
    d.rounded_rectangle((PX, CAP_Y + 4, PX + tw + 28, CAP_Y + 44), 10, fill=PRIMARY + (a,))
    d.text((PX + 14, CAP_Y + 24 - th / 2 - top), label, font=F_STEP, fill=(255, 255, 255, a))
    d.text((PX + tw + 46, CAP_Y - 4), title, font=F_TITLE, fill=INK + (a,))
    for i, line in enumerate(wrap(d, body, F_BODY, PW)[:2]):
        d.text((PX, CAP_Y + 56 + i * 40), line, font=F_BODY, fill=INK_SOFT + (a,))


def centered(d, y, text, f, color, a):
    tw = text_size(d, text, f)[0]
    d.text(((W - tw) / 2, y), text, font=f, fill=color + (int(255 * a),))


def draw_card(canvas, kind, p):
    layer, d = alpha_layer()
    a1, a2, a3 = ease(p / 0.25), ease((p - 0.18) / 0.25), ease((p - 0.36) / 0.25)
    if kind == "intro":
        centered(d, 300, "How to use the Polyp Segmentation Demo", F_HERO, INK, a1)
        centered(d, 410, "A step-by-step tour: upload an image, read the result, and explore every control.", F_HERO_SUB, INK_SOFT, a2)
        steps = ["Upload", "Read", "Overlay", "Models", "Stages", "Samples", "Charts", "Compare", "Paper", "Language", "More images"]
        widths = [text_size(d, s, F_CHIP)[0] + 36 for s in steps]
        x = (W - sum(widths) - 14 * (len(steps) - 1)) / 2
        for i, (s, w) in enumerate(zip(steps, widths)):
            k = ease((p - 0.36 - 0.035 * i) / 0.2)
            if k <= 0:
                continue
            col = PRIMARY + (int(255 * k),)
            d.rounded_rectangle((x, 560 + 12 * (1 - k), x + w, 608 + 12 * (1 - k)), 24, outline=col, width=3,
                                fill=(255, 255, 255, int(255 * k)))
            d.text((x + 18, 568 + 12 * (1 - k)), s, font=F_CHIP, fill=INK + (int(255 * k),))
            x += w + 14
        centered(d, 720, "Real SCOPE and PraNet models · English interface · no sound", F_CHIP, INK_SOFT, a3)
    else:
        centered(d, 250, "Try it yourself", F_HERO, INK, a1)
        lines = [("1", "Start the server", "python -m uvicorn demo.backend.main:app --port 8000"),
                 ("2", "Open the app", "http://localhost:8000"),
                 ("3", "Pick a sample image, or drop in your own", None)]
        for i, (num, head, code) in enumerate(lines):
            k = ease((p - 0.18 - 0.1 * i) / 0.25)
            if k <= 0:
                continue
            y = 410 + i * 130 + 10 * (1 - k)
            ak = int(255 * k)
            d.ellipse((440, y, 492, y + 52), fill=PRIMARY + (ak,))
            tw, th, top = text_size(d, num, F_STEP)
            d.text((466 - tw / 2, y + 26 - th / 2 - top), num, font=F_STEP, fill=(255, 255, 255, ak))
            d.text((520, y + 2), head, font=F_TITLE, fill=INK + (ak,))
            if code:
                d.rounded_rectangle((520, y + 62, 520 + text_size(d, code, F_CODE)[0] + 32, y + 108), 10,
                                    fill=(27, 33, 48, int(230 * k)))
                d.text((536, y + 68), code, font=F_CODE, fill=(214, 236, 255, ak))
    canvas.paste(layer, (0, 0), layer)


def panel_at(scene, p):
    idx = max([i for i, (p0, _) in enumerate(scene.shots) if p >= p0] or [0])
    rect = camera_at(scene.camera, p)
    panel, tf = render_panel(scene.shots[idx][1], rect, (233, 237, 243))
    if idx > 0:
        k = ease((p - scene.shots[idx][0]) / (BLEND_S / (scene.dur * scene.hold)))
        if k < 1:
            prev, _ = render_panel(scene.shots[idx - 1][1], rect, (233, 237, 243))
            panel = Image.blend(prev, panel, k)
    return panel, tf


def render_frame(scene, t):
    p = min(t / scene.dur / scene.hold, 1.0)
    if scene.card:
        canvas = BOARD_PLAIN.copy()
        draw_card(canvas, scene.card, p)
        return canvas
    canvas = BOARD.copy()
    panel, tf = panel_at(scene, p)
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
    if scene.overlay:
        canvas.paste(layer, (0, 0), layer)
        scene.overlay(canvas, tf, p)
        layer, d = alpha_layer()
    pos = key_at(scene.cursor, p)
    if pos:
        cx, cy = to_canvas(tf, *pos)
        ripple = 0.65 / (scene.dur * scene.hold)  # about 0.65 s, whatever the scene length
        for pc in scene.clicks:
            k = (p - pc) / ripple
            if 0 <= k <= 1:  # stays where the click happened, even if the cursor moves on
                draw_ripple(d, *to_canvas(tf, *key_at(scene.cursor, pc)), k)
        pressed = any(a <= p <= b for a, b in scene.press) or any(0 <= p - pc <= 0.02 for pc in scene.clicks)
        for c0, c1, thumb, line1, line2 in scene.chips:
            fade = min(0.04, (c1 - c0) / 4)
            g = visible(p, c0, c1 - fade) if p < c1 - fade else max(0.0, 1 - (p - (c1 - fade)) / fade)
            if g > 0:
                at = draw_chip(d, cx, cy, g, thumb, line1, line2)
                canvas.paste(layer, (0, 0), layer)
                if g < 1:
                    mask = Image.new("L", thumb.size, int(255 * g))
                    canvas.paste(thumb, at, mask)
                else:
                    canvas.paste(thumb, at)
                layer, d = alpha_layer()
        draw_cursor(d, cx, cy, pressed)
    # captions run on real time: fade 0.3 s in/out
    for c0, c1, title, body in scene.captions:
        t0 = c0 * scene.hold * scene.dur
        t1 = scene.dur if c1 >= 1.0 else c1 * scene.hold * scene.dur
        if t0 <= t <= t1:
            a = min(1.0, (t - t0) / 0.3 if c0 > 0 else 1.0, (t1 - t) / 0.3 if c1 < 1.0 else 1.0)
            draw_caption(d, scene.step, title, body, max(a, 0.0))
    canvas.paste(layer, (0, 0), layer)
    return canvas


def main():
    total = sum(s.dur for s in SCENES)
    print(f"{len(SCENES)} scenes, {total:.1f}s (scale {SCALE:.3f})", flush=True)
    final = OUT / "polyp-tutorial-en.mp4"
    only = set(sys.argv[1:])
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-maxrate", "2200k",
           "-bufsize", "4400k", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(final)]
    proc = None if only else subprocess.Popen(cmd, stdin=subprocess.PIPE)
    last = None
    for scene in SCENES:
        frames = int(round(scene.dur * FPS))
        if only and scene.name not in only:
            continue
        for i in range(frames):
            t = i / FPS
            if only and i not in (int(frames * 0.15), int(frames * 0.45), int(frames * 0.7), frames - 1):
                continue
            frame = render_frame(scene, t)
            if last is not None and t < FADE_IN:
                frame = Image.blend(last, frame, ease(t / FADE_IN))
            if only:
                frame.save(OUT / f"preview-{scene.name}-{i}.png")
            else:
                proc.stdin.write(frame.tobytes())
        if not only:
            last = frame
        print(f"  {scene.name}: {frames} frames", flush=True)
    if proc:
        proc.stdin.close()
        if proc.wait() != 0:
            raise SystemExit("ffmpeg failed")
        print("done:", final, flush=True)


if __name__ == "__main__":
    main()
