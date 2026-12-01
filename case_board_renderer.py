"""
case_board_renderer.py — HISTORY UNSEALED "CASE BOARD" montage system.

Design reference (owner-approved): Hamada SR — "Hamada's Case (Portfolio 2025)",
Behance gallery 229543797. The documentary is presented as a detective's evidence wall:

  * dark concrete wall + warm Edison bulb + hanging rope + heavy vignette
  * one big off-white case sheet pinned to the wall (coffee ring, creases, red pins)
  * the narrated evidence slaps on as a taped polaroid-style print (footage/photo/map/card)
  * every 10–15s beat drops a new red push pin and the red yarn grows to it
  * torn kraft / yellow-memo paper labels name the idea: PERSON • PLACE • WEAPON •
    DOCUMENT • DATE • ORGANIZATION • NUMBER (hand-marker typography)
  * red marker circles / underlines annotate the live idea
  * typewriter captions on a torn white strip, word-synced red highlight
  * source ledger on a pinned kraft note; DRAMATIC RECONSTRUCTION stamped when used

Archive-first policy unchanged: authentic film/photo/map/document before anything
generated; no talking head, no PIP, no waveform. Narration leads the mix.
"""
from __future__ import annotations

import hashlib
import math
import os
import re
import subprocess
from typing import Any, Dict, List, Optional, Sequence, Tuple

import cv2
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
W, H, FPS = 1920, 1080, 24

ROOT = os.path.dirname(os.path.abspath(__file__))
F_MARKER = os.path.join(ROOT, "fonts", "PermanentMarker-Regular.ttf")
F_HAND = os.path.join(ROOT, "fonts", "Caveat-Var.ttf")
F_TYPE = os.path.join(ROOT, "fonts", "SpecialElite-Regular.ttf")
F_SANS = os.path.join(ROOT, "fonts", "Montserrat-Bold.ttf")

INK = (38, 34, 29)
RED = (192, 32, 36)
RED_DARK = (150, 24, 28)
PAPER = (233, 229, 218)
KRAFT = (172, 142, 104)
MEMO = (224, 206, 142)
WALL = (41, 41, 44)

# Evidence print geometry (photo area inside the white print border).
EX, EY, EW, EH = 436, 252, 1004, 540
BD, BB = 16, 42                      # print border / polaroid bottom lip
CX, CY = EX + EW // 2, EY + EH // 2  # print content center


def _font(path: str, size: int) -> ImageFont.FreeTypeFont:
    if not os.path.exists(path):
        path = F_SANS
    return ImageFont.truetype(path, size)


def _fit_font(path: str, text: str, max_w: int, start: int, minimum: int = 18) -> ImageFont.FreeTypeFont:
    d = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    f = _font(path, start)
    while d.textlength(text, font=f) > max_w and f.size > minimum:
        f = _font(path, f.size - 2)
    return f


def _rgba(im: Image.Image) -> np.ndarray:
    return cv2.cvtColor(np.asarray(im.convert("RGBA")), cv2.COLOR_RGBA2BGRA)


def _paste(frame: np.ndarray, ov: np.ndarray, x: int, y: int) -> None:
    h, w = ov.shape[:2]
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0:
        return
    cut = ov[y0 - y:y1 - y, x0 - x:x1 - x]
    a = cut[:, :, 3:4].astype(np.uint16)
    inv = 255 - a
    reg = frame[y0:y1, x0:x1].astype(np.uint16)
    frame[y0:y1, x0:x1] = ((cut[:, :, :3].astype(np.uint16) * a + reg * inv) >> 8).astype(np.uint8)


def _bgra_over(dst: np.ndarray, ov: np.ndarray, x: int, y: int) -> None:
    """Alpha-composite a BGRA overlay onto a BGRA destination (integer fast path)."""
    h, w = ov.shape[:2]
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(dst.shape[1], x + w), min(dst.shape[0], y + h)
    if x1 <= x0 or y1 <= y0:
        return
    cut = ov[y0 - y:y1 - y, x0 - x:x1 - x]
    a = cut[:, :, 3:4].astype(np.uint16)
    inv = 255 - a
    reg = dst[y0:y1, x0:x1]
    reg[:, :, :3] = ((cut[:, :, :3].astype(np.uint16) * a + reg[:, :, :3].astype(np.uint16) * inv) >> 8).astype(np.uint8)
    reg[:, :, 3:4] = np.maximum(reg[:, :, 3:4], cut[:, :, 3:4])


def _draw_thread_cv(frame: np.ndarray, pts, frac: float = 1.0) -> None:
    """Red yarn drawn straight onto the BGR frame (fast path — no full-frame alpha)."""
    k = max(2, int(len(pts) * max(0.0, min(1.0, frac))))
    seg = np.array([(int(x), int(y)) for x, y in pts[:k]], np.int32)
    cv2.polylines(frame, [seg + np.array([2, 3])], False, (10, 8, 8), 4, cv2.LINE_AA)
    cv2.polylines(frame, [seg], False, (36, 32, 192), 3, cv2.LINE_AA)
    cv2.polylines(frame, [seg + np.array([-1, -1])], False, (80, 84, 232), 1, cv2.LINE_AA)


def _draw_pin_cv(frame: np.ndarray, x: int, y: int, r: int = 8) -> None:
    cv2.circle(frame, (x + 3, y + 5), r, (12, 10, 10), -1, cv2.LINE_AA)
    cv2.circle(frame, (x, y), r, (36, 32, 192), -1, cv2.LINE_AA)
    cv2.circle(frame, (x - r // 3, y - r // 3), max(2, r // 2), (74, 74, 228), -1, cv2.LINE_AA)
    cv2.circle(frame, (x - r // 2 + 1, y - r // 2 + 1), 2, (200, 205, 255), -1, cv2.LINE_AA)


def _fade(ov: np.ndarray, alpha: float) -> np.ndarray:
    if alpha >= 0.999:
        return ov
    out = ov.copy()
    out[:, :, 3] = (out[:, :, 3].astype(np.float32) * max(0.0, alpha)).astype(np.uint8)
    return out


# ---------------------------------------------------------------- procedural props
def _torn_paper(w: int, h: int, color, seed: int, tear: int = 7) -> Image.Image:
    rng = np.random.default_rng(seed)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    pts = []
    step = 14
    for x in range(0, w, step):
        pts.append((x, int(rng.integers(0, tear))))
    for y in range(0, h, step):
        pts.append((w - 1 - int(rng.integers(0, tear)), y))
    for x in range(w, 0, -step):
        pts.append((x, h - 1 - int(rng.integers(0, tear))))
    for y in range(h, 0, -step):
        pts.append((int(rng.integers(0, tear)), y))
    d.polygon(pts, fill=(*color, 255))
    # fiber noise + soft inner edge shading
    arr = np.asarray(im).astype(np.float32)
    noise = rng.normal(0, 2.4, (h, w, 1))
    arr[:, :, :3] = np.clip(arr[:, :, :3] + noise, 0, 255)
    yy, xx = np.mgrid[0:h, 0:w]
    edge = np.minimum.reduce([xx, yy, w - 1 - xx, h - 1 - yy]).astype(np.float32)
    shade = np.clip(1.0 - edge / 16.0, 0, 1) * 14
    arr[:, :, :3] = np.clip(arr[:, :, :3] - shade[:, :, None], 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGBA")


def _tape(w: int, h: int, seed: int, color=(226, 208, 150), alpha: int = 168) -> Image.Image:
    rng = np.random.default_rng(seed)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    jag = [int(rng.integers(0, 5)) for _ in range(h // 4 + 2)]
    pts = [(jag[min(i, len(jag) - 1)], i * 4) for i in range(h // 4 + 1)]
    pts += [(w - 1 - jag[min(i, len(jag) - 1)], h - 1 - i * 4) for i in range(h // 4 + 1)]
    d.polygon(pts, fill=(*color, alpha))
    for i in range(3):
        x = int(rng.integers(4, max(5, w - 4)))
        d.line((x, 2, x + int(rng.integers(-3, 3)), h - 2), fill=(255, 250, 225, 46), width=1)
    return im


def _draw_pin(d: ImageDraw.ImageDraw, x: int, y: int, r: int = 9) -> None:
    d.ellipse((x - r + 3, y - r + 5, x + r + 3, y + r + 5), fill=(10, 10, 12, 110))
    d.ellipse((x - r, y - r, x + r, y + r), fill=(*RED, 255))
    d.ellipse((x - r, y - r, x + r // 2, y + r // 2), fill=(228, 74, 74, 255))
    d.ellipse((x - r // 2 - 1, y - r // 2 - 1, x - r // 2 + 3, y - r // 2 + 3), fill=(255, 205, 200, 235))


def _marker_ellipse(d: ImageDraw.ImageDraw, box, seed: int, color=RED, width: int = 5) -> None:
    rng = np.random.default_rng(seed)
    x0, y0, x1, y1 = box
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    rx, ry = (x1 - x0) / 2, (y1 - y0) / 2
    for pass_i in range(2):
        pts = []
        for i in range(46):
            a = 2 * math.pi * i / 45 - 0.35 + pass_i * 0.12
            jr = 1.0 + float(rng.normal(0, 0.035))
            pts.append((cx + rx * jr * math.cos(a) + float(rng.normal(0, 1.6)),
                        cy + ry * jr * math.sin(a) + float(rng.normal(0, 1.4))))
        d.line(pts, fill=(*color, 215 if pass_i == 0 else 150), width=width, joint="curve")


def _marker_underline(d: ImageDraw.ImageDraw, x0: int, y: int, x1: int, seed: int, color=RED, width: int = 5) -> None:
    rng = np.random.default_rng(seed)
    pts = [(x, y + float(rng.normal(0, 1.8))) for x in range(int(x0), int(x1), 9)]
    d.line(pts, fill=(*color, 210), width=width, joint="curve")


def _thread_pts(p1, p2, sag: float = 24.0, n: int = 34) -> List[Tuple[float, float]]:
    (x1, y1), (x2, y2) = p1, p2
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2 + sag
    pts = []
    for i in range(n + 1):
        t = i / n
        a = (1 - t) ** 2
        b = 2 * (1 - t) * t
        c = t ** 2
        pts.append((a * x1 + b * mx + c * x2, a * y1 + b * my + c * y2))
    return pts


def _draw_thread(d: ImageDraw.ImageDraw, pts, frac: float = 1.0) -> None:
    k = max(2, int(len(pts) * max(0.0, min(1.0, frac))))
    seg = pts[:k]
    d.line([(x + 2, y + 3) for x, y in seg], fill=(8, 8, 10, 95), width=4, joint="curve")
    d.line(seg, fill=(*RED, 235), width=3, joint="curve")
    d.line([(x - 0.6, y - 0.8) for x, y in seg], fill=(232, 84, 80, 120), width=1, joint="curve")


# ---------------------------------------------------------------- static base
def _build_base(seed: int, case_no: int, date_pill: str, rail_labels: Sequence[str]) -> np.ndarray:
    rng = np.random.default_rng(seed)
    # --- concrete wall ---
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    wall = np.empty((H, W, 3), np.float32)
    wall[:, :] = WALL[::-1]  # RGB
    wall += rng.normal(0, 3.4, (H, W, 1))
    wall += (6.0 * np.sin(xx / 210.0 + yy / 330.0) + 4.0 * np.sin(yy / 97.0))[:, :, None]
    for _ in range(14):
        sx, sy = int(rng.integers(0, W)), int(rng.integers(0, H))
        rr = int(rng.integers(60, 220))
        mask = np.exp(-(((xx - sx) ** 2 + (yy - sy) ** 2) / (2 * rr * rr)))
        wall -= (mask * float(rng.uniform(4, 12)))[:, :, None]
    vig = np.clip(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2 - 0.35, 0, 1.6)
    wall -= (vig * 26)[:, :, None]
    # warm Edison glow (top right)
    glow = np.exp(-(((xx - 1782) ** 2 + (yy - 200) ** 2) / (2 * 400.0 ** 2)))
    wall[:, :, 0] += glow * 96
    wall[:, :, 1] += glow * 64
    wall[:, :, 2] += glow * 26
    base = Image.fromarray(np.clip(wall, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    d = ImageDraw.Draw(base, "RGBA")

    # --- hanging rope, top-left corner ---
    rope_pts = _thread_pts((-60, 300), (430, -60), sag=-110, n=60)
    d.line([(x + 4, y + 6) for x, y in rope_pts], fill=(8, 8, 10, 120), width=30, joint="curve")
    d.line(rope_pts, fill=(104, 84, 60, 255), width=26, joint="curve")
    d.line([(x - 3, y - 3) for x, y in rope_pts], fill=(140, 114, 82, 160), width=7, joint="curve")
    for i in range(0, len(rope_pts) - 1, 2):
        x, y = rope_pts[i]
        d.line((x - 9, y - 8, x + 9, y + 8), fill=(70, 56, 40, 120), width=3)

    # --- Edison bulb (hangs on the free wall right of the sheet, above the ledger note) ---
    d.line((1782, 0, 1782, 128), fill=(16, 16, 18, 255), width=5)
    d.rectangle((1768, 126, 1796, 158), fill=(30, 28, 26, 255))
    d.ellipse((1744, 156, 1820, 248), fill=(255, 214, 140, 235), outline=(120, 96, 60, 255), width=2)
    d.arc((1756, 170, 1808, 234), 200, 340, fill=(255, 244, 205, 255), width=3)
    d.line((1772, 176, 1778, 216, 1786, 176, 1792, 216), fill=(255, 170, 80, 255), width=2)
    halo = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    hd = ImageDraw.Draw(halo)
    hd.ellipse((1682, 95, 1882, 310), fill=(255, 205, 120, 46))
    halo = halo.filter(ImageFilter.GaussianBlur(38))
    base = Image.alpha_composite(base, halo)
    d = ImageDraw.Draw(base, "RGBA")

    # --- the big case sheet ---
    sheet_w, sheet_h = 1424, 886
    sheet = _torn_paper(sheet_w, sheet_h, PAPER, seed + 7, tear=4)
    sd = ImageDraw.Draw(sheet, "RGBA")
    # coffee ring + crease
    sd.ellipse((1180, 700, 1290, 806), outline=(150, 116, 74, 70), width=7)
    sd.ellipse((1186, 706, 1284, 800), outline=(150, 116, 74, 40), width=3)
    sd.line((60, 620, 1360, 560), fill=(190, 184, 170, 60), width=2)
    sheet = sheet.rotate(-0.5, resample=Image.BICUBIC, expand=True)
    sh = Image.new("RGBA", sheet.size, (0, 0, 0, 0))
    shd = ImageDraw.Draw(sh)
    shd.rectangle((10, 14, sheet.size[0] - 6, sheet.size[1] - 4), fill=(6, 6, 8, 150))
    sh = sh.filter(ImageFilter.GaussianBlur(12))
    bx, by = 236, 92
    base.alpha_composite(sh, (bx, by))
    base.alpha_composite(sheet, (bx, by))
    d = ImageDraw.Draw(base, "RGBA")
    _draw_pin(d, bx + 34, by + 30)
    _draw_pin(d, bx + sheet_w - 30, by + 26)

    # --- masthead: red tape case-file strip ---
    tape_bg = Image.new("RGBA", (360, 54), (0, 0, 0, 0))
    td = ImageDraw.Draw(tape_bg)
    td.polygon([(4, 6), (356, 0), (352, 50), (0, 46)], fill=(*RED, 235))
    td.text((180, 26), f"CASE FILE № {case_no:03d}", font=_font(F_MARKER, 26), fill=(246, 242, 232, 255), anchor="mm")
    tape_bg = tape_bg.rotate(-1.6, resample=Image.BICUBIC, expand=True)
    base.alpha_composite(tape_bg, (292, 128))
    d = ImageDraw.Draw(base, "RGBA")
    d.text((300, 204), "HISTORY UNSEALED", font=_font(F_TYPE, 17), fill=(70, 62, 52, 235))
    # date pill, top-right of sheet
    pill = _label_clean(date_pill, 26).upper()
    d.text((1560, 150), pill, font=_font(F_TYPE, 22), fill=INK, anchor="rm")
    pw = d.textlength(pill, font=_font(F_TYPE, 22))
    _marker_ellipse(d, (1560 - pw - 16, 128, 1576, 172), seed + 31, width=4)

    # --- left chronology rail: three pinned tabs on the wall ---
    for i, lab in enumerate(rail_labels[:3]):
        ty = 300 + i * 180
        tab = _torn_paper(168, 74, MEMO if i == 1 else KRAFT, seed + 100 + i, tear=5)
        tbd = ImageDraw.Draw(tab, "RGBA")
        f = _fit_font(F_MARKER, str(lab), 148, 26, 16)
        tbd.text((84, 38), str(lab), font=f, fill=(34, 30, 25, 255), anchor="mm")
        tab = tab.rotate((-2.0 if i % 2 == 0 else 1.6), resample=Image.BICUBIC, expand=True)
        sh2 = Image.new("RGBA", tab.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh2).rectangle((5, 7, tab.size[0] - 3, tab.size[1] - 3), fill=(6, 6, 8, 130))
        base.alpha_composite(sh2.filter(ImageFilter.GaussianBlur(6)), (52, ty))
        base.alpha_composite(tab, (52, ty))
        d = ImageDraw.Draw(base, "RGBA")
        _draw_pin(d, 136, ty + 12, r=8)
    d.line((136, 312, 136, 672), fill=(*RED_DARK, 150), width=2)

    # --- right source-ledger kraft note (text filled per beat) ---
    note = _torn_paper(216, 470, KRAFT, seed + 200, tear=6)
    note = note.rotate(1.4, resample=Image.BICUBIC, expand=True)
    sh3 = Image.new("RGBA", note.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh3).rectangle((6, 8, note.size[0] - 4, note.size[1] - 4), fill=(6, 6, 8, 140))
    base.alpha_composite(sh3.filter(ImageFilter.GaussianBlur(7)), (1682, 316))
    base.alpha_composite(note, (1682, 316))
    d = ImageDraw.Draw(base, "RGBA")
    _draw_pin(d, 1790, 330, r=8)
    d.text((1790, 362), "SOURCE LEDGER", font=_font(F_TYPE, 16), fill=(40, 33, 26, 245), anchor="mm")
    d.line((1704, 380, 1876, 380), fill=(60, 48, 36, 150), width=2)

    # --- caption strip: torn white paper under the print ---
    cap = _torn_paper(1024, 112, (238, 234, 224), seed + 300, tear=6)
    cap = cap.rotate(0.35, resample=Image.BICUBIC, expand=True)
    sh4 = Image.new("RGBA", cap.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh4).rectangle((6, 8, cap.size[0] - 4, cap.size[1] - 4), fill=(6, 6, 8, 120))
    base.alpha_composite(sh4.filter(ImageFilter.GaussianBlur(6)), (428, 878))
    base.alpha_composite(cap, (428, 878))
    base.alpha_composite(_tape(74, 34, seed + 301).rotate(84, expand=True), (436, 902))
    d = ImageDraw.Draw(base, "RGBA")
    return cv2.cvtColor(np.asarray(base.convert("RGB")), cv2.COLOR_RGB2BGR)


def _label_clean(text: str, max_c: int = 40) -> str:
    s = re.sub(r"\s+", " ", str(text)).strip(" ,.;:-–—\"'")
    return s[:max_c].rstrip(" ,.;:-–—")


# ---------------------------------------------------------------- captions
def _caption_cues(words: Sequence[Dict[str, Any]], off: float) -> List[Dict[str, Any]]:
    out, buf = [], []
    for raw in words or []:
        text = str(raw.get("w", raw.get("word", ""))).strip()
        if not text:
            continue
        s = float(raw.get("s", raw.get("start", 0.0))) + off
        e = float(raw.get("e", raw.get("end", s + 0.24))) + off
        buf.append({"text": text, "start": s, "end": max(s + 0.05, e)})
        punctuation = bool(re.search(r"[.!?]$", text)) or (len(buf) >= 6 and bool(re.search(r"[,;:]$", text)))
        if len(buf) >= 10 or punctuation:
            out.append({"start": buf[0]["start"], "end": buf[-1]["end"] + 0.12, "words": buf})
            buf = []
    if buf:
        out.append({"start": buf[0]["start"], "end": buf[-1]["end"] + 0.12, "words": buf})
    for i in range(len(out) - 1):
        out[i]["end"] = min(out[i]["end"], out[i + 1]["start"] - 0.01)
    return out


class BoardCaptions:
    """Typewriter captions on the torn strip; the live word goes red + marker underline."""

    def __init__(self, words: Sequence[Dict[str, Any]], off: float):
        self.cues = _caption_cues(words, off)
        self.cache: Dict[Tuple[int, int], np.ndarray] = {}

    def get(self, t: float) -> Optional[np.ndarray]:
        ci = next((i for i, c in enumerate(self.cues) if c["start"] <= t <= c["end"]), -1)
        if ci < 0:
            return None
        cue = self.cues[ci]
        active = 0
        for i, w in enumerate(cue["words"]):
            if t >= w["start"] - 0.02:
                active = i
        key = (ci, active)
        if key in self.cache:
            return self.cache[key]
        tokens = [w["text"] for w in cue["words"]]
        lines = [list(range(len(tokens)))]
        if len(tokens) > 6:
            total = sum(map(len, tokens)) + len(tokens) - 1
            best_i, best = len(tokens) // 2, 10 ** 9
            for i in range(2, len(tokens) - 1):
                left = sum(map(len, tokens[:i])) + i - 1
                if abs(total - 2 * left) < best:
                    best_i, best = i, abs(total - 2 * left)
            lines = [list(range(best_i)), list(range(best_i, len(tokens)))]
        f = _font(F_TYPE, 34)
        dummy = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
        while max(dummy.textlength(" ".join(tokens[i] for i in ln), font=f) for ln in lines) > 964 and f.size > 24:
            f = _font(F_TYPE, f.size - 2)
        line_h = int(f.size * 1.28)
        im = Image.new("RGBA", (1024, line_h * len(lines) + 16), (0, 0, 0, 0))
        d = ImageDraw.Draw(im, "RGBA")
        y = 4
        for ln in lines:
            widths = [d.textlength(tokens[i], font=f) for i in ln]
            gap = d.textlength(" ", font=f)
            x = (1024 - (sum(widths) + gap * max(0, len(ln) - 1))) / 2
            for i, tw in zip(ln, widths):
                if i == active:
                    d.text((x, y), tokens[i], font=f, fill=(*RED, 255))
                    _marker_underline(d, x, y + f.size + 3, x + tw, 900 + i, width=3)
                else:
                    d.text((x, y), tokens[i], font=f, fill=(*INK, 245))
                x += tw + gap
            y += line_h
        out = _rgba(im)
        if len(self.cache) > 220:
            self.cache.clear()
        self.cache[key] = out
        return out


# ---------------------------------------------------------------- evidence content
def _fit_inside(frame: Optional[np.ndarray], tw: int, th: int) -> np.ndarray:
    if frame is None or frame.size == 0:
        return np.full((th, tw, 3), (22, 23, 22), np.uint8)
    ih, iw = frame.shape[:2]
    scale = min(tw / iw, th / ih)
    fg = cv2.resize(frame, (max(1, int(iw * scale)), max(1, int(ih * scale))), interpolation=cv2.INTER_AREA)
    out = np.full((th, tw, 3), (20, 21, 20), np.uint8)
    x, y = (tw - fg.shape[1]) // 2, (th - fg.shape[0]) // 2
    out[y:y + fg.shape[0], x:x + fg.shape[1]] = fg
    return out


def _ken_burns(photo: np.ndarray, p: float, direction: int) -> np.ndarray:
    ih, iw = photo.shape[:2]
    z = 1.0 + 0.058 * p
    cw, ch = int(iw / z), int(ih / z)
    dx = int((iw - cw) * (p if direction % 2 == 0 else 1.0 - p))
    dy = int((ih - ch) * (0.5 + 0.3 * math.sin(p * math.pi)))
    crop = photo[max(0, dy):max(0, dy) + ch, max(0, dx):max(0, dx) + cw]
    return cv2.resize(crop, (EW, EH), interpolation=cv2.INTER_LINEAR)


def _card_content(card: Dict[str, Any], beat_idx: int, seed: int) -> np.ndarray:
    im = _torn_paper(EW, EH, (236, 231, 216), seed + beat_idx * 17, tear=5).convert("RGBA")
    d = ImageDraw.Draw(im, "RGBA")
    for yy in range(96, EH - 40, 44):
        d.line((44, yy, EW - 44, yy), fill=(140, 150, 170, 60), width=1)
    d.line((86, 40, 86, EH - 30), fill=(190, 90, 90, 70), width=2)
    typ = str(card.get("card_type", "EVIDENCE"))
    d.text((110, 46), f"EXHIBIT {beat_idx + 1:02d}  •  {typ}", font=_font(F_TYPE, 22), fill=(*RED, 240))
    head = _label_clean(card.get("headline", "THE RECORD"), 42)
    f = _fit_font(F_MARKER, head, EW - 240, 64, 30)
    d.text((110, 110), head, font=f, fill=(*INK, 255))
    hw = d.textlength(head, font=f)
    _marker_ellipse(d, (96, 100, 124 + hw, 122 + f.size), seed + beat_idx * 29, width=5)
    y = 220
    for ln in (card.get("lines") or [])[:3]:
        ln = _label_clean(ln, 64)
        fl = _fit_font(F_TYPE, ln, EW - 240, 30, 20)
        d.text((110, y), ln, font=fl, fill=(52, 46, 38, 240))
        y += 58
    d.text((EW - 60, EH - 52), "HISTORY UNSEALED ARCHIVE", font=_font(F_TYPE, 16), fill=(90, 78, 62, 200), anchor="rm")
    return cv2.cvtColor(np.asarray(im.convert("RGB")), cv2.COLOR_RGB2BGR)


def _map_content(img: np.ndarray, marker: Optional[Dict[str, Any]], variant: int = 0) -> np.ndarray:
    # Each reuse of a satellite map gets a different zoom/crop so the frame never repeats.
    if img is not None and img.size and variant > 0:
        ih, iw = img.shape[:2]
        z = 1.0 + 0.16 * (variant % 5)
        cw, ch = max(64, int(iw / z)), max(64, int(ih / z))
        cx = int((iw - cw) * ((variant * 0.37) % 1.0))
        cy = int((ih - ch) * ((variant * 0.61) % 1.0))
        img = img[cy:cy + ch, cx:cx + cw]
    out = _fit_inside(img, EW, EH)
    if variant == 0 and marker and marker.get("px") is not None and img is not None and img.size:
        ih, iw = img.shape[:2]
        scale = min(EW / iw, EH / ih)
        ox, oy = (EW - int(iw * scale)) // 2, (EH - int(ih * scale)) // 2
        mx = int(ox + float(marker["px"]) * scale)
        my = int(oy + float(marker.get("py", ih / 2)) * scale)
        pil = Image.fromarray(cv2.cvtColor(out, cv2.COLOR_BGR2RGB)).convert("RGBA")
        d = ImageDraw.Draw(pil, "RGBA")
        _marker_ellipse(d, (mx - 58, my - 58, mx + 58, my + 58), 777, width=6)
        d.line((mx - 80, my, mx - 62, my), fill=(*RED, 230), width=4)
        d.line((mx + 62, my, mx + 80, my), fill=(*RED, 230), width=4)
        out = cv2.cvtColor(np.asarray(pil.convert("RGB")), cv2.COLOR_RGB2BGR)
    return out


# ---------------------------------------------------------------- per-beat overlays
def _print_template(content_kind: str) -> Image.Image:
    """White polaroid-style print border (content pasted per frame)."""
    pw, ph = EW + 2 * BD, EH + BD + BB
    im = _torn_paper(pw, ph, (240, 237, 228), 555, tear=2).convert("RGBA")
    return im


def _print_decor(tape_style: int, seed: int) -> Image.Image:
    pw, ph = EW + 2 * BD, EH + BD + BB
    im = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    im.alpha_composite(_tape(120, 40, seed + 1, color=(226, 208, 150) if tape_style != 1 else (214, 178, 150)).rotate(-38, expand=True), (-26, -18))
    im.alpha_composite(_tape(120, 40, seed + 2, color=(226, 208, 150) if tape_style != 2 else (206, 196, 160)).rotate(36, expand=True), (pw - 92, -20))
    d = ImageDraw.Draw(im, "RGBA")
    _draw_pin(d, pw // 2, 6, r=10)
    return im


def _entity_label(entity: Dict[str, str], tape: int, seed: int) -> Tuple[np.ndarray, Tuple[int, int], np.ndarray]:
    typ = str(entity.get("type", "EVIDENCE"))
    name = _label_clean(entity.get("label", "THE RECORD"), 38).upper()
    color = {"DOCUMENT": (238, 234, 224), "DATE": MEMO, "NUMBER": (238, 234, 224),
             "ORGANIZATION": MEMO}.get(typ, KRAFT)
    f_name = _fit_font(F_MARKER, name, 560, 38, 22)
    dummy = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    nw = int(dummy.textlength(name, font=f_name))
    lw, lh = max(300, nw + 64), 104
    im = _torn_paper(lw, lh, color, seed, tear=6).convert("RGBA")
    d = ImageDraw.Draw(im, "RGBA")
    d.text((26, 12), typ, font=_font(F_MARKER, 19), fill=(*RED, 245))
    d.text((26, 40), name, font=f_name, fill=(32, 28, 23, 255))
    im.alpha_composite(_tape(84, 30, seed + 3).rotate(-24, expand=True), (-16, -14))
    rot = -1.8 if tape % 2 == 0 else 1.5
    im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
    pos = (452, 742)
    # Marker annotation appears a beat after the slap: a hand circle for short names,
    # a double underline for wide ones (a flat ellipse across wide text reads as strike-through).
    mk = Image.new("RGBA", im.size, (0, 0, 0, 0))
    md = ImageDraw.Draw(mk, "RGBA")
    offx = (im.size[0] - lw) // 2
    offy = (im.size[1] - lh) // 2
    if nw <= 230:
        _marker_ellipse(md, (offx + 12, offy + 28, offx + 44 + nw, offy + 54 + f_name.size), seed + 9, width=5)
    else:
        _marker_underline(md, offx + 24, offy + 50 + f_name.size, offx + 30 + nw, seed + 9, width=5)
        _marker_underline(md, offx + 30, offy + 56 + f_name.size, offx + 24 + nw, seed + 10, width=3)
    return _rgba(im), pos, _rgba(mk)


def _source_patch(info: Dict[str, Any], seed: int) -> np.ndarray:
    im = Image.new("RGBA", (216, 400), (0, 0, 0, 0))
    d = ImageDraw.Draw(im, "RGBA")
    recon = bool(info.get("reconstruction")) or "reconstruction" in str(info.get("source", "")).lower()
    status = "DRAMATIC RECONSTRUCTION" if recon else ("AUTHENTIC ARCHIVE" if info.get("is_archival") else "VERIFIED RECORD")
    src = str(info.get("source", "SOURCE LEDGER")).replace("_", " ").upper()[:60]
    tag = re.sub(r"\s+", " ", str(info.get("tag", ""))).strip()
    host = ""
    u = str(info.get("source_url", ""))
    m = re.match(r"https?://([^/]+)", u)
    if m:
        host = m.group(1).replace("www.", "").upper()[:40]
    lines = [f"TYPE  {status[:24]}", f"SRC   {src}", f"ORIGIN {host}" if host else "", ]
    ss = info.get("source_start_sec")
    if ss is not None:
        lines.append(f"CUT   {float(ss):.1f} SEC")

    def _wrap(text, width):
        out, cur = [], ""
        for w_ in str(text).split():
            if len(cur) + len(w_) + 1 > width and cur:
                out.append(cur)
                cur = w_
            else:
                cur = (cur + " " + w_).strip()
        if cur:
            out.append(cur)
        return out

    y = 8
    for ln in lines:
        if not ln:
            continue
        for chunk in _wrap(ln, 25):
            d.text((10, y), chunk, font=_font(F_TYPE, 14), fill=(38, 31, 24, 240))
            y += 21
        y += 5
    if tag:
        y += 4
        for chunk in _wrap(tag[:130], 24):
            d.text((10, y), chunk, font=_font(F_HAND, 19), fill=(44, 34, 26, 235))
            y += 23
    stamp = "RECONSTRUCTION" if recon else "VERIFIED"
    d.text((108, 352), stamp, font=_font(F_MARKER, 20), fill=(*RED, 225), anchor="mm")
    _marker_ellipse(d, (14, 332, 202, 374), seed + 51, width=4)
    return _rgba(im.rotate(1.4, resample=Image.BICUBIC, expand=True))


def _rail_circle(active: int, seed: int) -> np.ndarray:
    im = Image.new("RGBA", (230, 130), (0, 0, 0, 0))
    d = ImageDraw.Draw(im, "RGBA")
    _marker_ellipse(d, (10, 12, 214, 108), seed + active * 7, width=5)
    return _rgba(im)


def _opening_card(chapter: str, case_no: int) -> np.ndarray:
    im = _torn_paper(760, 300, (240, 236, 226), 808, tear=5).convert("RGBA")
    d = ImageDraw.Draw(im, "RGBA")
    d.polygon([(28, 26), (330, 18), (326, 66), (24, 72)], fill=(*RED, 235))
    d.text((176, 44), f"CASE FILE № {case_no:03d}", font=_font(F_MARKER, 24), fill=(246, 242, 232, 255), anchor="mm")
    title = _label_clean(chapter, 52).upper()
    f = _fit_font(F_MARKER, title, 680, 44, 24)
    d.text((380, 150), title, font=f, fill=(*INK, 255), anchor="mm")
    tw = d.textlength(title, font=f)
    _marker_underline(d, 380 - tw / 2, 150 + f.size // 2 + 14, 380 + tw / 2, 811, width=5)
    d.text((380, 244), "A LIVING CASE BOARD  •  HISTORY UNSEALED", font=_font(F_TYPE, 18), fill=(80, 68, 54, 235), anchor="mm")
    _draw_pin(d, 380, 10, r=10)
    return _rgba(im.rotate(-0.8, resample=Image.BICUBIC, expand=True))


def _outro_card() -> np.ndarray:
    im = _torn_paper(1060, 560, (238, 233, 220), 909, tear=6).convert("RGBA")
    d = ImageDraw.Draw(im, "RGBA")
    d.text((530, 110), "THE ARCHIVE CONTINUES", font=_font(F_TYPE, 52), fill=(*INK, 255), anchor="mm")
    d.text((530, 228), "HISTORY UNSEALED  •  THE DECLASSIFIED VAULT", font=_font(F_MARKER, 30), fill=(*RED, 250), anchor="mm")
    _marker_underline(d, 190, 268, 870, 913, width=5)
    d.text((530, 340), "OFFICIAL FULL-COLOR COLLECTOR'S EDITIONS", font=_font(F_TYPE, 24), fill=(52, 46, 38, 245), anchor="mm")
    d.text((530, 420), "AVAILABLE NOW ON AMAZON", font=_font(F_MARKER, 34), fill=(*INK, 255), anchor="mm")
    _marker_ellipse(d, (250, 388, 810, 462), 917, width=6)
    _draw_pin(d, 530, 14, r=11)
    im.alpha_composite(_tape(130, 40, 919).rotate(-30, expand=True), (-24, -18))
    im.alpha_composite(_tape(130, 40, 921).rotate(28, expand=True), (964, -20))
    return _rgba(im.rotate(0.6, resample=Image.BICUBIC, expand=True))


def _banner_note() -> np.ndarray:
    im = _torn_paper(470, 84, MEMO, 940, tear=5).convert("RGBA")
    d = ImageDraw.Draw(im, "RGBA")
    d.text((235, 42), "OFFICIAL HISTORY BOOKS • AMAZON", font=_font(F_HAND, 30), fill=(40, 32, 24, 250), anchor="mm")
    im.alpha_composite(_tape(70, 26, 941).rotate(-18, expand=True), (-12, -10))
    return _rgba(im.rotate(-1.2, resample=Image.BICUBIC, expand=True))


def _recon_stamp() -> np.ndarray:
    im = Image.new("RGBA", (760, 90), (0, 0, 0, 0))
    d = ImageDraw.Draw(im, "RGBA")
    d.rectangle((4, 4, 756, 86), outline=(*RED, 235), width=5)
    d.text((380, 45), "DRAMATIC RECONSTRUCTION", font=_font(F_MARKER, 34), fill=(*RED, 235), anchor="mm")
    return _rgba(im.rotate(-7, resample=Image.BICUBIC, expand=True))


# ---------------------------------------------------------------- ffmpeg pipe
def _open_pipe(out_mp4: str, audio_m4a: str) -> subprocess.Popen:
    os.makedirs(os.path.dirname(os.path.abspath(out_mp4)), exist_ok=True)
    return subprocess.Popen([
        FFMPEG, "-y", "-v", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "pipe:0",
        "-i", audio_m4a, "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "libx264", "-profile:v", "high", "-level:v", "4.1",
        "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "copy", "-map_metadata", "-1", "-movflags", "+faststart",
        "-shortest", out_mp4,
    ], stdin=subprocess.PIPE)


def _snap(raw: float) -> Tuple[int, float]:
    frames = int(round(raw * FPS))
    return frames, frames / FPS


def _write_qa(qa_out: Optional[str], frames: List[np.ndarray]) -> None:
    if qa_out and frames:
        cv2.imwrite(qa_out, np.hstack([cv2.resize(f, (480, 270)) for f in frames]))


# ---------------------------------------------------------------- chapter render
def render_case_board_chapter(ev: Dict[str, Any], script: Dict[str, Any], voice_dur: float,
                              words: Sequence[Dict[str, Any]], audio_m4a: str, out_mp4: str,
                              beats: Optional[Sequence[Dict[str, Any]]] = None,
                              video_clips: Sequence[Any] | None = None,
                              show_outro: bool = False, show_midroll_ad: bool = False,
                              qa_out: Optional[str] = None, speech_off: float = 2.0) -> float:
    outro = 4.2 if show_outro else 0.0
    raw = speech_off + float(voice_dur) + (outro + 0.35 if show_outro else 1.2)
    frames, dur = _snap(raw)
    chapter = str(script.get("chapter_title") or ev.get("display_date") or "THE RECORD OPENS")
    seed = int.from_bytes(hashlib.sha256(f"HUCB|{chapter}|{ev.get('year', 0)}".encode()).digest()[:8], "big")
    rng = np.random.default_rng(seed)
    case_no = int(ev.get("case_no", 14))
    date_pill = str(ev.get("display_date", ev.get("year", "")))
    rail = _rail_labels(script, ev)
    base = _build_base(seed, case_no, date_pill, rail)
    captions = BoardCaptions(words, speech_off)

    # Beat fallback (standalone use): honest 10–15s rotation, EVENT labels.
    if not beats:
        beats = []
        t = speech_off
        photos = [str(x) for x in (ev.get("images") or []) if x]
        clips = [c for c in (video_clips or []) if (c.get("path") if isinstance(c, dict) else c)]
        bi = 0
        while t < dur - 0.5:
            e = min(dur, t + float(rng.uniform(10.5, 14.5)))
            if clips:
                c = clips[bi % len(clips)]
                path = c.get("path") if isinstance(c, dict) else str(c)
                info = dict(c) if isinstance(c, dict) else {"source": "archive", "is_archival": True}
                kind = "video"
            elif photos:
                path, kind, info = photos[bi % len(photos)], "photo", {"source": "archival_photograph", "is_archival": True}
            else:
                path, kind, info = None, "card", {"source": "typed_evidence_card"}
            beats.append({"start": t, "end": e, "kind": kind, "path": path, "info": info,
                          "entity": {"type": "EVENT", "label": _label_clean(ev.get("wiki_title", chapter), 34)},
                          "card": {"card_type": "EVENT", "headline": _label_clean(ev.get("wiki_title", chapter), 40),
                                   "lines": [chapter, str(ev.get("year", ""))]} if kind == "card" else None,
                          "marker": None, "rot": float(rng.uniform(-1.5, 1.5)), "tape": bi % 3,
                          "pin": {"x": 520 + (bi % 7) * 138, "y": 208 + (bi % 2) * 16}})
            t = e
            bi += 1
    beats = list(beats)
    bounds = [float(b["start"]) for b in beats] + [dur + 1]

    # Pre-build per-beat cached overlays.
    pre: List[Dict[str, Any]] = []
    pw_, ph_ = EW + 2 * BD, EH + BD + BB
    for bi, b in enumerate(beats):
        ent = b.get("entity") or {"type": "EVENT", "label": chapter}
        label_ov, label_pos, mark_ov = _entity_label(ent, int(b.get("tape", 0)), seed + bi * 31)
        # Handwritten polaroid-lip caption, exactly like the reference prints.
        lip = Image.new("RGBA", (pw_, BB), (0, 0, 0, 0))
        ld = ImageDraw.Draw(lip, "RGBA")
        lip_txt = _label_clean(f"exhibit {bi + 1:02d} — {ent.get('label', '')}".lower(), 58)
        lf = _fit_font(F_HAND, lip_txt, pw_ - 80, 24, 15)
        ld.text((pw_ // 2, BB // 2 + 1), lip_txt, font=lf, fill=(58, 50, 40, 235), anchor="mm")
        s2 = b.get("shot2")
        pre.append({
            "label": label_ov, "label_pos": label_pos, "mark": mark_ov,
            "src": _source_patch(b.get("info") or {}, seed + bi * 13),
            "src2": _source_patch(s2["info"], seed + bi * 13 + 5) if s2 else None,
            "decor": _print_decor(int(b.get("tape", 0)), seed + bi * 7),
            "lip": _rgba(lip),
            "card": _card_content(b["card"], bi, seed) if b.get("kind") == "card" and b.get("card") else None,
            "photo": None, "photo2": None,
        })
    thread_pins = [(int(b["pin"]["x"]), int(b["pin"]["y"])) for b in beats]
    note_pin = (1790, 330)
    opening = _opening_card(chapter, case_no)
    outro_ov = _outro_card() if show_outro else None
    banner = _banner_note() if show_midroll_ad else None
    recon = _recon_stamp()
    rail_circles = [_rail_circle(i, seed) for i in range(3)]
    print_tpl = _print_template("photo")
    pw, ph = print_tpl.size
    px0, py0 = CX - pw // 2, CY - ph // 2

    qa_targets = {int(frames * x) for x in (0.05, 0.25, 0.50, 0.75, 0.94)}
    qa: List[np.ndarray] = []
    proc = _open_pipe(out_mp4, audio_m4a)
    cap = None
    cur_key = (-1, -1)
    last_content = np.full((EH, EW, 3), (22, 23, 22), np.uint8)
    # Pre-baked grain tiles (cheap film texture, no per-frame RNG gaussian).
    grain_rng = np.random.default_rng(seed + 99)
    grain_tiles = [grain_rng.integers(-3, 4, (EH, EW, 1), dtype=np.int16) for _ in range(6)]
    # Static numpy print template + decor strip (tape & pin live in the top ~80px).
    tpl_np = _rgba(print_tpl)
    for pb in pre:
        dec = _rgba(pb["decor"])
        ys, xs = np.where(dec[:, :, 3] > 0)
        pb["dec_strip"] = dec[:int(ys.max()) + 1, :] if len(ys) else dec[:1, :]
    warped_cache: Dict[Tuple[int, int], Tuple[np.ndarray, np.ndarray]] = {}
    try:
        for fi in range(frames):
            t = fi / FPS
            bi = min(len(beats) - 1, max(0, int(np.searchsorted(bounds, t, side="right") - 1)))
            b = beats[bi]
            pb = pre[bi]
            # MID-BEAT SECOND SHOT: same idea, a different photo slaps on at the beat midpoint.
            s2 = b.get("shot2")
            mid = (float(b["start"]) + float(b["end"])) / 2.0
            shot_idx = 1 if (s2 and t >= mid) else 0
            active = s2 if shot_idx == 1 else b
            shot_start = mid if shot_idx == 1 else float(b["start"])
            shot_end = float(b["end"]) if shot_idx == 1 else (mid if s2 else float(b["end"]))
            shot_age = t - shot_start
            kind = active.get("kind")
            a_path = active.get("path")
            if (bi, shot_idx) != cur_key:
                if cap is not None:
                    cap.release()
                    cap = None
                if kind == "video" and a_path:
                    cap = cv2.VideoCapture(str(a_path))
                elif kind in ("photo", "map") and a_path:
                    if shot_idx == 1:
                        pb["photo2"] = cv2.imread(str(a_path))
                    else:
                        pb["photo"] = cv2.imread(str(a_path))
                cur_key = (bi, shot_idx)
            age = shot_age
            # Static visuals refresh at 12fps; moving archive stays full 24fps.
            refresh = (kind == "video") or (fi % 2 == 0) or (shot_age < 0.34) or ((bi, shot_idx) not in warped_cache)
            if refresh:
                photo = pb["photo2"] if shot_idx == 1 else pb["photo"]
                if kind == "video" and cap is not None:
                    ok, fr = cap.read()
                    if not ok:
                        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                        ok, fr = cap.read()
                    content = _fit_inside(fr if ok else last_content, EW, EH)
                elif kind == "photo" and photo is not None:
                    p = min(1.0, max(0.0, (t - shot_start) / max(0.5, shot_end - shot_start)))
                    content = _ken_burns(photo, p, bi * 2 + shot_idx)
                elif kind == "map" and photo is not None:
                    content = _map_content(photo, active.get("marker"), b.get("map_variant", 0))
                elif kind == "card" and pb["card"] is not None:
                    content = pb["card"]
                else:
                    content = last_content
                last_content = content
                g = grain_tiles[fi % 6]
                content = np.clip(content.astype(np.int16) + g, 0, 255).astype(np.uint8)
                # ---- compose print in numpy (border + content + lip caption + tape/pin strip) ----
                print_np = tpl_np.copy()
                print_np[BD:BD + EH, BD:BD + EW, :3] = content
                _bgra_over(print_np, pb["lip"], 0, BD + EH)
                _bgra_over(print_np, pb["dec_strip"], 0, 0)
                settle = min(1.0, shot_age / 0.30)
                ease = 1.0 - (1.0 - settle) ** 3
                scale = 1.05 - 0.05 * ease
                rot = float(b.get("rot", 0.0)) * (1.0 + 0.7 * (1.0 - ease)) * (1 if shot_idx == 0 else -1)
                M = cv2.getRotationMatrix2D((pw / 2, ph / 2), rot, scale)
                warped = cv2.warpAffine(print_np, M, (pw, ph), flags=cv2.INTER_LINEAR,
                                        borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
                shadow = np.zeros((ph, pw, 4), np.uint8)
                shadow[:, :, 3] = (warped[:, :, 3].astype(np.uint16) * 140 >> 8).astype(np.uint8)
                shadow = cv2.GaussianBlur(shadow, (0, 0), 7)
                if shot_age >= 0.30:
                    warped_cache[(bi, shot_idx)] = (warped, shadow)
            else:
                warped, shadow = warped_cache[(bi, shot_idx)]
            frame = base.copy()
            _paste(frame, shadow, px0 + 10, py0 + 14)
            _paste(frame, warped, px0, py0)
            # ---- red yarn network (cv2 fast path, grows pin to pin) ----
            active_rail = min(2, max(0, int((t / max(0.1, dur)) * 3)))
            rp = (136, 312 + 180 * active_rail)
            # Lead yarn routes BELOW the masthead via a waypoint so the channel name stays clean.
            lead_frac = 1.0 if bi > 0 else min(1.0, age / 0.45)
            _draw_thread_cv(frame, _thread_pts(rp, (282, 336), sag=18), lead_frac)
            _draw_thread_cv(frame, _thread_pts((282, 336), thread_pins[0], sag=14), lead_frac)
            for k in range(1, bi + 1):
                frac = 1.0 if k < bi else min(1.0, age / 0.45)
                _draw_thread_cv(frame, _thread_pts(thread_pins[k - 1], thread_pins[k], sag=20 + (k % 3) * 8), frac)
            if bi == len(beats) - 1:
                _draw_thread_cv(frame, _thread_pts(thread_pins[bi], note_pin, sag=40), min(1.0, age / 0.6))
            for k in range(bi + 1):
                _draw_pin_cv(frame, *thread_pins[k], r=8)
            # ---- entity label + delayed red marker circle ----
            _paste(frame, pb["label"], *pb["label_pos"])
            mk_a = min(1.0, max(0.0, (age - 0.42) / 0.25))
            if mk_a > 0:
                _paste(frame, _fade(pb["mark"], mk_a), *pb["label_pos"])
            if (active.get("info") or {}).get("reconstruction"):
                _paste(frame, recon, CX - 380, EY + EH - 120)
            # ---- source ledger (follows the active shot) + rail circle ----
            _paste(frame, pb["src2"] if (shot_idx == 1 and pb.get("src2") is not None) else pb["src"], 1684, 388)
            _paste(frame, rail_circles[active_rail], 36, 282 + 180 * active_rail)
            # ---- captions ----
            sub = captions.get(t)
            if sub is not None and (not show_outro or dur - t > outro):
                _paste(frame, sub, 428, 898 - sub.shape[0] // 2 + 20)
            # ---- book banner / outro / opening ----
            if banner is not None and dur * 0.49 <= t <= dur * 0.56:
                _paste(frame, banner, 1240, 792)
            if outro_ov is not None and dur - t <= outro:
                a = min(1.0, (outro - (dur - t)) / 0.45)
                _paste(frame, _fade(outro_ov, a), CX - outro_ov.shape[1] // 2, 240)
            if t < 1.9:
                a = min(1.0, t / 0.35, (1.9 - t) / 0.35)
                _paste(frame, _fade(opening, max(0.0, a)), CX - opening.shape[1] // 2, 300)
            if fi in qa_targets:
                qa.append(frame.copy())
            try:
                proc.stdin.write(frame.tobytes())
            except BrokenPipeError:
                break  # ffmpeg finalized via -shortest at the audio tail; the mux is complete
    finally:
        if cap is not None:
            cap.release()
        if proc.stdin:
            try:
                proc.stdin.close()
            except BrokenPipeError:
                pass
    rc = proc.wait()
    if rc:
        raise RuntimeError(f"Case-board FFmpeg failed rc={rc}")
    _write_qa(qa_out, qa)
    print(f"[CASE BOARD RENDER OK] {out_mp4} ({dur:.1f}s, {len(beats)} pinned beats)", flush=True)
    return dur


def _rail_labels(script: Dict[str, Any], ev: Dict[str, Any]) -> List[str]:
    text = str(script.get("narration", ""))
    years = []
    for y in re.findall(r"\b(?:1[5-9]|20)\d{2}\b", text):
        if y not in years:
            years.append(y)
        if len(years) == 3:
            break
    base = str(ev.get("year", "")).strip()
    if len(years) >= 3:
        return years[:3]
    if len(years) == 2:
        return [years[0], years[1], "AFTER"]
    if len(years) == 1:
        return ["BEFORE", years[0], "AFTER"]
    return ["BEFORE", base or "EVENT", "AFTER"]


# ---------------------------------------------------------------- cold open
def render_case_board_cold_open(dossier: Dict[str, Any], doc_script: Dict[str, Any], cfg: Dict[str, Any],
                                work_dir: str, synthesize_fn, mix_fn) -> Tuple[str, float, str]:
    os.makedirs(work_dir, exist_ok=True)
    ch1 = (doc_script.get("chapters") or [{}])[0]
    spoken = _label_clean(ch1.get("hook_teaser") or doc_script.get("thumb_teaser") or dossier.get("hook_hint", ""), 150)
    if len(spoken.split()) < 6:
        spoken = _label_clean(dossier.get("hook_hint", "The file opens tonight."), 150)
    voice_mp3 = os.path.join(work_dir, "cold_open_voice.mp3")
    v_dur, _ = synthesize_fn(spoken, voice_mp3, voice="en-GB-RyanNeural", rate="+4%", pitch="-3Hz")
    speech_off = 0.55
    frames, dur = _snap(speech_off + v_dur + 1.15)
    audio_m4a = os.path.join(work_dir, "cold_open_audio.m4a")
    sfx = [(0.10, "pin", 0.5, 0.3), (0.16, "paper_rip", 0.14, 0.5),
           (0.95, "pin", 0.5, 0.7), (1.0, "paper_rip", 0.13, 0.5),
           (1.85, "pin", 0.5, 0.4), (1.9, "paper_rip", 0.13, 0.5),
           (2.9, "stamp", 0.2, 0.5), (3.5, "highlight", 0.12, 0.5)]
    mix_fn(voice_mp3, dur, speech_off, audio_m4a, seed=int(dossier.get("year", 1962)) + 5, sfx_plan=sfx)

    seed = int.from_bytes(hashlib.sha256(f"HUCB-CO|{dossier.get('wiki_title', '')}".encode()).digest()[:8], "big")
    case_no = int(dossier.get("case_no", 14))
    base = _build_base(seed, case_no, str(dossier.get("year", "")), _rail_labels(ch1, dossier))
    photos = [str(x) for x in (dossier.get("images") or []) if x][:3]
    minis = []
    for i, p in enumerate(photos):
        img = cv2.imread(p)
        content = _fit_inside(img, 420, 260)
        tpl = _torn_paper(452, 320, (240, 237, 228), seed + i * 3, tear=2).convert("RGBA")
        tpl.paste(Image.fromarray(cv2.cvtColor(content, cv2.COLOR_BGR2RGB)), (16, 16))
        tpl.alpha_composite(_print_decor(i % 3, seed + i).resize((452, 320)))
        minis.append((_rgba(tpl.rotate((-4 if i == 0 else 3 if i == 1 else -1), expand=True)),
                      [(330, 260), (760, 240), (1180, 270)][i]))
    title = _label_clean(doc_script.get("video_title", dossier.get("wiki_title", "")), 60)
    card = _torn_paper(900, 330, (240, 236, 226), seed + 77, tear=5).convert("RGBA")
    cd = ImageDraw.Draw(card, "RGBA")
    cd.polygon([(30, 26), (360, 18), (356, 70), (26, 76)], fill=(*RED, 235))
    cd.text((194, 46), f"CASE FILE № {case_no:03d}", font=_font(F_MARKER, 26), fill=(246, 242, 232, 255), anchor="mm")
    f = _fit_font(F_MARKER, title.upper(), 820, 40, 22)
    cd.text((450, 160), title.upper(), font=f, fill=(*INK, 255), anchor="mm")
    tw = cd.textlength(title.upper(), font=f)
    _marker_underline(cd, 450 - tw / 2, 160 + f.size // 2 + 12, 450 + tw / 2, seed + 79, width=5)
    teaser = _label_clean(doc_script.get("thumb_teaser", "THE FULL ARCHIVE OPENS"), 40).upper()
    cd.text((450, 262), teaser, font=_font(F_TYPE, 24), fill=(*RED, 250), anchor="mm")
    _draw_pin(cd, 450, 12, r=11)
    card_ov = _rgba(card.rotate(-0.7, resample=Image.BICUBIC, expand=True))
    stamp = Image.new("RGBA", (430, 96), (0, 0, 0, 0))
    sd = ImageDraw.Draw(stamp, "RGBA")
    sd.rectangle((4, 4, 426, 92), outline=(*RED, 235), width=5)
    sd.text((215, 48), "UNSEALED", font=_font(F_MARKER, 40), fill=(*RED, 235), anchor="mm")
    stamp_ov = _rgba(stamp.rotate(-8, resample=Image.BICUBIC, expand=True))
    pins = [(400, 250), (830, 232), (1250, 262)]

    out_mp4 = os.path.join(work_dir, "case_board_cold_open.mp4")
    proc = _open_pipe(out_mp4, audio_m4a)
    qa: List[np.ndarray] = []
    qa_targets = {int(frames * x) for x in (0.1, 0.4, 0.75)}
    try:
        for fi in range(frames):
            t = fi / FPS
            frame = base.copy()
            for i, (ov, pos) in enumerate(minis):
                t_on = 0.12 + i * 0.88
                if t >= t_on:
                    a = min(1.0, (t - t_on) / 0.22)
                    _paste(frame, _fade(ov, a), *pos)
            for i, (ov, pos) in enumerate(minis):
                t_on = 0.12 + i * 0.88
                if t >= t_on:
                    if i > 0:
                        _draw_thread_cv(frame, _thread_pts(pins[i - 1], pins[i], sag=26), min(1.0, (t - t_on) / 0.4))
                    _draw_pin_cv(frame, *pins[i], r=8)
            if t >= 2.85:
                a = min(1.0, (t - 2.85) / 0.3)
                _paste(frame, _fade(card_ov, a), CX - card_ov.shape[1] // 2, 420)
            if t >= 3.45:
                a = min(1.0, (t - 3.45) / 0.16)
                _paste(frame, _fade(stamp_ov, a), 1210, 700)
            if fi in qa_targets:
                qa.append(frame.copy())
            try:
                proc.stdin.write(frame.tobytes())
            except BrokenPipeError:
                break
    finally:
        if proc.stdin:
            try:
                proc.stdin.close()
            except BrokenPipeError:
                pass
    rc = proc.wait()
    if rc:
        raise RuntimeError(f"Case-board cold open FFmpeg failed rc={rc}")
    _write_qa(os.path.join(work_dir, "cold_open_qa.jpg"), qa)
    return out_mp4, dur, spoken


# ---------------------------------------------------------------- book commercial
def render_case_board_book_ad(mode: str, brand: str, voice_mp3: str, voice_dur: float,
                              out_mp4: str, work_dir: str, mix_fn) -> float:
    os.makedirs(work_dir, exist_ok=True)
    frames, dur = _snap(max(8.5, voice_dur + 1.2))
    speech_off = 0.4
    audio_m4a = os.path.join(work_dir, "book_ad_audio.m4a")
    mix_fn(voice_mp3, dur, speech_off, audio_m4a, seed=88, sfx_plan=[
        (0.25, "pin", 0.5, 0.3), (0.3, "paper_rip", 0.14, 0.4),
        (0.95, "pin", 0.5, 0.7), (1.0, "paper_rip", 0.14, 0.6),
        (1.7, "stamp", 0.18, 0.5), (2.4, "highlight", 0.12, 0.5),
    ])
    seed = 4242
    base = _build_base(seed, 99, "COLLECTOR'S EDITION", ["BOOK 1", "BOOK 2", "AMAZON"])
    books = []
    for i, fn in enumerate(("book1_cover.png", "book2_cover.png")):
        p = os.path.join(ROOT, "assets", fn)
        img = cv2.imread(p) if os.path.exists(p) else None
        content = _fit_inside(img, 380, 500)
        tpl = _torn_paper(414, 560, (240, 237, 228), seed + i * 5, tear=2).convert("RGBA")
        tpl.paste(Image.fromarray(cv2.cvtColor(content, cv2.COLOR_BGR2RGB)), (17, 17))
        tpl.alpha_composite(_print_decor(i % 3, seed + i).resize((414, 560)))
        books.append((_rgba(tpl.rotate((-2.2 if i == 0 else 1.8), expand=True)), [(430, 250), (1090, 250)][i]))
    note = _torn_paper(560, 300, MEMO, seed + 9, tear=6).convert("RGBA")
    nd = ImageDraw.Draw(note, "RGBA")
    nd.text((280, 66), "THE ARCHIVE CONTINUES", font=_font(F_TYPE, 30), fill=(*INK, 255), anchor="mm")
    nd.text((280, 140), "BOTH COLLECTOR'S BOOKS", font=_font(F_MARKER, 28), fill=(*RED, 250), anchor="mm")
    nd.text((280, 216), "AVAILABLE NOW ON AMAZON", font=_font(F_MARKER, 26), fill=(*INK, 255), anchor="mm")
    _marker_ellipse(nd, (60, 186, 500, 252), seed + 11, width=5)
    _draw_pin(nd, 280, 12, r=10)
    note_ov = _rgba(note.rotate(0.8, resample=Image.BICUBIC, expand=True))
    pins = [(620, 240), (1280, 240), (960, 560)]

    proc = _open_pipe(out_mp4, audio_m4a)
    qa: List[np.ndarray] = []
    qa_targets = {int(frames * x) for x in (0.15, 0.55, 0.9)}
    try:
        for fi in range(frames):
            t = fi / FPS
            frame = base.copy()
            for i, (ov, pos) in enumerate(books):
                t_on = 0.22 + i * 0.72
                if t >= t_on:
                    _paste(frame, _fade(ov, min(1.0, (t - t_on) / 0.22)), *pos)
            if t >= 0.95:
                _draw_thread_cv(frame, _thread_pts(pins[0], pins[1], sag=34), min(1.0, (t - 0.95) / 0.5))
            for i in range(2):
                if t >= 0.22 + i * 0.72:
                    _draw_pin_cv(frame, *pins[i], r=8)
            if t >= 1.6:
                _paste(frame, _fade(note_ov, min(1.0, (t - 1.6) / 0.3)), 680, 540)
                _draw_thread_cv(frame, _thread_pts(pins[1], pins[2], sag=26), min(1.0, (t - 1.6) / 0.5))
                _draw_pin_cv(frame, *pins[2], r=8)
            if fi in qa_targets:
                qa.append(frame.copy())
            try:
                proc.stdin.write(frame.tobytes())
            except BrokenPipeError:
                break
    finally:
        if proc.stdin:
            try:
                proc.stdin.close()
            except BrokenPipeError:
                pass
    rc = proc.wait()
    if rc:
        raise RuntimeError(f"Case-board book ad FFmpeg failed rc={rc}")
    _write_qa(os.path.join(work_dir, "book_ad_qa.jpg"), qa)
    return dur
