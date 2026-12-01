"""Procedural poster / thumbnail generator — CONTINUOUS values, no fixed templates.

OWNER SPEC: every poster is generated from continuous random values across
  structure, name position, alignment, the colored stripe, color (hue), zoom, frame,
  letter size, decorations  + AI subject art.
There is NO rotation between discrete templates: each render draws every parameter
from a continuous distribution, so no two posters are alike.

Two style references are folded into ONE continuous axis, `mood`:
  mood -> 0.0  lime-green "Graphics Design" series: light grunge paper, black condensed
               hero type, one accent word, diagonal bands, ornate frame, sparkles.
  mood -> 1.0  red "Elite Rankers" series: near-black stage, accent glow, white hero
               type, boxed accent word, giant outline letters, cinematic vignette.
Everything in between is a real, valid design — not a switch between two templates.

Official platform sizes come from platform_specs (Shorts-only policy):
    youtube_shorts    1080x1920 cover   |  youtube_thumbnail 1280x720
    facebook_reels    1080x1920 cover   |  facebook_feed     1080x1350

Usage:
    from thumbnail_procedural import render_poster, render_thumbnail
    im = render_poster("THEY EXPECTED GANGSTERS", kicker="GERMANY 1945",
                       subject="subject.png", seed=7, platform="youtube_shorts")
    im.save("cover.png")
"""
from __future__ import annotations

import math
import os
import random
from typing import List, Optional, Tuple

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageFilter

try:
    from platform_specs import poster_size, safe_box, spec
except Exception:                                     # standalone use
    poster_size = lambda p: (1280, 720)               # type: ignore
    safe_box = lambda p, size=None: (0, 0, size[0], size[1])  # type: ignore
    spec = None                                       # type: ignore

ROOT = os.path.dirname(os.path.abspath(__file__))
F_BLACK = os.path.join(ROOT, "fonts", "Montserrat-Black.ttf")
F_EXTRA = os.path.join(ROOT, "fonts", "Montserrat-ExtraBold.ttf")
F_BOLD = os.path.join(ROOT, "fonts", "Montserrat-Bold.ttf")
F_MARKER = os.path.join(ROOT, "fonts", "PermanentMarker-Regular.ttf")


# ---------------------------------------------------------------- small helpers
def _font(path: str, size: float) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, max(6, int(size)))


def hsv(h: float, s: float, v: float) -> Tuple[int, int, int]:
    h = h % 360.0
    c = v * s
    x = c * (1 - abs((h / 60.0) % 2 - 1))
    m = v - c
    if h < 60: r, g, b = c, x, 0
    elif h < 120: r, g, b = x, c, 0
    elif h < 180: r, g, b = 0, c, x
    elif h < 240: r, g, b = 0, x, c
    elif h < 300: r, g, b = x, 0, c
    else: r, g, b = c, 0, x
    return (int((r + m) * 255), int((g + m) * 255), int((b + m) * 255))


def lerp(a, b, t: float):
    if isinstance(a, (tuple, list)):
        return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(len(a)))
    return a + (b - a) * t


def _rot(im: Image.Image, deg: float, expand: bool = True) -> Image.Image:
    return im.rotate(deg, resample=Image.BICUBIC, expand=expand)


def _measure(text: str, f) -> float:
    return ImageDraw.Draw(Image.new("RGBA", (4, 4))).textlength(text, font=f)


# ---------------------------------------------------------------- subject cutout
def _auto_cutout(im: Image.Image, softness: float) -> Image.Image:
    """Key out a studio background so the subject sits ON the poster, not in a box.

    Studio backdrops are gradients, so a plain colour key leaves a bright halo.
    Instead we flood the background FROM THE IMAGE BORDER through every pixel that
    is 'backdrop-like', which follows the gradient but cannot cross the subject.
    Returns the original photo when the backdrop is too busy to key safely."""
    rgba = im.convert("RGBA")
    a = np.asarray(rgba).astype(np.float32)
    h, w = a.shape[:2]
    k = max(3, min(w, h) // 30)
    # Sample top + sides only: the subject usually touches the BOTTOM edge, and a
    # plain std over the whole ring would wrongly reject a perfectly keyable studio shot.
    ring = np.concatenate([a[:k, :, :3].reshape(-1, 3),
                           a[:, :k, :3].reshape(-1, 3), a[:, -k:, :3].reshape(-1, 3)], axis=0)
    bg = np.median(ring, axis=0)
    ring_dist = np.sqrt(((ring - bg) ** 2).sum(axis=1))
    if float((ring_dist < 60).mean()) < 0.50:          # busy/real-world background -> keep photo
        return rgba
    dist = np.sqrt(((a[:, :, :3] - bg) ** 2).sum(axis=2))
    thresh = 78.0 + 46.0 * softness                    # generous: covers the lit gradient
    bg_like = dist < thresh
    seed = np.zeros((h, w), bool)
    seed[0, :] = seed[-1, :] = seed[:, 0] = seed[:, -1] = True
    seed &= bg_like
    try:
        from scipy.ndimage import binary_propagation
        region = binary_propagation(seed, mask=bg_like)
    except Exception:                                  # numpy fallback: bounded dilation
        region = seed.copy()
        for _ in range(220):
            grown = region.copy()
            grown[1:, :] |= region[:-1, :]
            grown[:-1, :] |= region[1:, :]
            grown[:, 1:] |= region[:, :-1]
            grown[:, :-1] |= region[:, 1:]
            grown &= bg_like
            if grown.sum() == region.sum():
                break
            region = grown
    frac = float(region.mean())
    if frac < 0.08 or frac > 0.90:                     # keyed nothing / keyed everything
        return rgba
    alpha = np.where(region, 0.0, 1.0)
    # soften only the cut edge, and pull it in slightly to kill the residual fringe
    am = Image.fromarray((alpha * 255).astype(np.uint8), "L")
    am = am.filter(ImageFilter.MinFilter(3)).filter(
        ImageFilter.GaussianBlur(max(0.7, 1.5 * softness)))
    rgba.putalpha(am)
    return rgba


# ---------------------------------------------------------------- decorations
def _sparkle(d: ImageDraw.ImageDraw, cx, cy, r, color, rot=0.0, slim=0.32):
    pts = []
    for k in range(8):
        ang = math.radians(rot + k * 45)
        rad = r if k % 2 == 0 else r * slim
        pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
    d.polygon(pts, fill=color)


def _question_mark(size, color, shadow, depth):
    s = int(size)
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    dd = ImageDraw.Draw(im)
    f = _font(F_BLACK, int(s * 0.95))
    for k in range(int(depth), 0, -1):                 # continuous 3D extrusion
        dd.text((s * 0.06 + k, s * 0.02 + k), "?", font=f, fill=shadow)
    dd.text((s * 0.06, s * 0.02), "?", font=f, fill=color)
    return im


def _paper_plane(size, color):
    s = int(size)
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    dd = ImageDraw.Draw(im)
    dd.polygon([(0, s * 0.5), (s, 0), (s * 0.62, s)], fill=color)
    dd.polygon([(s * 0.62, s), (s, 0), (s * 0.5, s * 0.62)], fill=(255, 255, 255, 235))
    dd.line([(s * 0.5, s * 0.62), (s, 0)], fill=(120, 120, 120, 200), width=2)
    return im


def _glyph(size, color, rng):
    s = int(size)
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((0, -s * 0.1), rng.choice(["X", "Z", "K", "R", "#", "*", "+", "7"]),
                            font=_font(F_MARKER, int(s * 0.9)), fill=color)
    return im


def _ornate_frame(w, h, pad, ink, accent, ornament, rng):
    """Procedural carved/baroque frame — ornament strength is continuous."""
    fr = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(fr)
    d.rectangle((0, 0, w - 1, h - 1), fill=(*ink, 255))
    steps = 3 + int(ornament * 4)
    for i in range(steps):
        t = (i + 1) / (steps + 1)
        inset = int(pad * t)
        shade = lerp(ink, (150, 150, 150), 0.35 * (1 - t) * ornament)
        d.rectangle((inset, inset, w - 1 - inset, h - 1 - inset),
                    outline=(*shade, 255), width=max(1, int(pad * 0.10)))
    d.rectangle((pad, pad, w - 1 - pad, h - 1 - pad), outline=(*accent, 200), width=max(1, pad // 6))
    if ornament > 0.25:                                # corner rosettes
        r = pad * (0.55 + 0.75 * ornament)
        for cx, cy in [(pad, pad), (w - pad, pad), (pad, h - pad), (w - pad, h - pad)]:
            petals = 5 + int(ornament * 5)
            for k in range(petals):
                ang = 2 * math.pi * k / petals
                px, py = cx + r * 0.55 * math.cos(ang), cy + r * 0.55 * math.sin(ang)
                d.ellipse((px - r * 0.34, py - r * 0.34, px + r * 0.34, py + r * 0.34),
                          fill=(*lerp(ink, (190, 190, 190), 0.4), 255))
            d.ellipse((cx - r * 0.30, cy - r * 0.30, cx + r * 0.30, cy + r * 0.30), fill=(*accent, 235))
    return fr


# ---------------------------------------------------------------- typography
def _wrap_words(words, f, max_w, gap, max_lines):
    lines, cur = [], []
    for wd in words:
        trial = cur + [wd]
        wpx = sum(_measure(x, f) for x in trial) + gap * (len(trial) - 1)
        if cur and (wpx > max_w or len(lines) >= max_lines - 1):
            lines.append(cur)
            cur = [wd]
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return lines


def _hero_block(title, fs, accent, ink, stroke, condense, accent_idx, box_idx,
                line_gap, max_w, max_h, max_lines, mood):
    """Auto-fit hero type: biggest size that fits BOTH the width and the height."""
    words = title.upper().split()
    if not words:
        words = ["UNTITLED"]
    accent_idx %= len(words)
    for _ in range(26):
        f = _font(F_BLACK, fs)
        gap = _measure(" ", f)
        lines = _wrap_words(words, f, max_w / max(0.5, condense), gap, max_lines)
        lh = fs * 1.04
        total_h = lh * len(lines) + line_gap * (len(lines) - 1)
        widest = max(sum(_measure(x, f) for x in ln) + gap * (len(ln) - 1) for ln in lines)
        if (widest * condense <= max_w and total_h <= max_h) or fs <= 16:
            break
        fs *= 0.93
    f = _font(F_BLACK, fs)
    gap = _measure(" ", f)
    lh = int(fs * 1.04)
    sw = max(2, int(fs * 0.030))
    imgs, widest = [], 0
    flat = [w for ln in lines for w in ln]
    idx_of = {id(w): i for i, w in enumerate(words)}
    running = 0
    for ln in lines:
        raw_w = int(sum(_measure(x, f) for x in ln) + gap * (len(ln) - 1)) + sw * 2 + 8
        li = Image.new("RGBA", (max(8, raw_w), lh + sw * 2 + 8), (0, 0, 0, 0))
        ld = ImageDraw.Draw(li)
        x = sw + 4
        for j, wd in enumerate(ln):
            gi = running + j
            tw = _measure(wd, f)
            if gi == box_idx:                          # boxed accent word (red-ref look)
                ld.rectangle((x - sw - 6, sw + 2, x + tw + sw + 6, lh + sw - 2), fill=(*accent, 255))
                ld.text((x, sw), wd, font=f, fill=(255, 255, 255))
            elif gi == accent_idx:
                ld.text((x, sw), wd, font=f, fill=(*accent, 255),
                        stroke_width=sw, stroke_fill=(*stroke, 255))
            else:
                ld.text((x, sw), wd, font=f, fill=(*ink, 255),
                        stroke_width=sw, stroke_fill=(*stroke, 255))
            x += tw + gap
        running += len(ln)
        li = li.resize((max(1, int(li.width * condense)), li.height), Image.LANCZOS)
        imgs.append(li)
        widest = max(widest, li.width)
    total_h = sum(i.height for i in imgs) + int(line_gap * (len(imgs) - 1))
    return imgs, widest, total_h, fs


def _tracked_text(text, f, tracking, fill, stroke=None, sw=0):
    text = text.upper()
    w = int(sum(_measure(c, f) for c in text) + tracking * max(0, len(text) - 1)) + sw * 2 + 8
    h = int(f.size * 1.35) + sw * 2
    im = Image.new("RGBA", (max(8, w), max(8, h)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x = sw + 4
    for c in text:
        d.text((x, sw), c, font=f, fill=fill, stroke_width=sw, stroke_fill=stroke)
        x += _measure(c, f) + tracking
    return im


# ---------------------------------------------------------------- main render
def render_poster(title: str, kicker: Optional[str] = None,
                  subject: Optional[str] = None, seed: Optional[int] = None,
                  platform: str = "youtube_thumbnail",
                  size: Optional[Tuple[int, int]] = None,
                  accent_hue: Optional[float] = None,
                  mood: Optional[float] = None,
                  support: Optional[str] = None,
                  ai_prompt: Optional[str] = None,
                  brand_tag: str = "HISTORY UNSEALED") -> Image.Image:
    rng = random.Random(seed)
    np_rng = np.random.default_rng(seed if seed is not None else 0)
    W, H = size or poster_size(platform)
    sx0, sy0, sx1, sy1 = safe_box(platform, (W, H))
    SW, SH = sx1 - sx0, sy1 - sy0
    portrait = H > W * 1.05
    landscape = W > H * 1.05

    # ---------------- CONTINUOUS PARAMETERS (no templates, no rotation) ----------
    mood_v = float(np.clip(rng.uniform(0, 1) if mood is None else mood, 0, 1))
    hue = accent_hue if accent_hue is not None else rng.uniform(0, 360)
    accent = hsv(hue, rng.uniform(0.68, 0.95), lerp(rng.uniform(0.62, 0.80), rng.uniform(0.80, 0.98), mood_v))
    accent_deep = hsv(hue, 0.88, lerp(0.40, 0.30, mood_v))
    bg_tone = lerp(rng.uniform(226, 244), rng.uniform(8, 26), mood_v)
    # Contrast flip: type stays black on paper and turns white once the stage darkens.
    # A decisive sigmoid (not a linear fade) means NO mood value produces grey-on-grey.
    flip = 1.0 / (1.0 + math.exp(-(mood_v - 0.5) * 70.0))
    ink = lerp((24, 24, 26), (247, 247, 245), flip)
    stroke = lerp((248, 248, 245), (8, 8, 10), flip)
    bg_tint = rng.uniform(0.02, 0.12)
    structure = rng.uniform(0, 1)
    zoom = rng.uniform(0.84, 1.28)
    frame_t = rng.uniform(0, 24)
    ornament = rng.uniform(0, 1)
    cut_soft = rng.uniform(0.2, 1.0)
    band_angle = rng.uniform(-24, 24)
    band_w = (SH if portrait else H) * rng.uniform(0.10, 0.24)
    band_pos = rng.uniform(0.26, 0.74)
    band_span = rng.uniform(0.62, 1.0)
    n_bands = 1 + (1 if rng.random() < 0.42 else 0)
    block_frac = rng.uniform(0.0, 0.22) if rng.random() < 0.55 else 0.0
    block_top = rng.random() < 0.4
    hero_frac = rng.uniform(0.15, 0.235) if landscape else rng.uniform(0.085, 0.135)
    condense = rng.uniform(0.74, 0.94)
    line_gap = rng.uniform(-4, 8)
    align = rng.uniform(0, 1)
    tracking = rng.uniform(0.5, 5.0)
    deco_density = rng.uniform(3, 9)
    giant_style = rng.uniform(0, 1)
    giant_size = rng.uniform(0.30, 0.62) * max(W, H)
    giant_rot = rng.uniform(-14, 14)
    grunge = rng.uniform(0.40, 1.0)
    glow = mood_v * rng.uniform(0.55, 1.0)
    box_word = rng.random() < lerp(0.18, 0.55, mood_v)
    vignette = mood_v * rng.uniform(0.35, 0.85)

    # ---------------- background -------------------------------------------------
    base = np.full((H, W, 3), float(bg_tone), np.float32)
    for c in range(3):
        base[:, :, c] += (accent[c] - bg_tone) * bg_tint
    base += np_rng.normal(0, lerp(7.0, 4.0, mood_v) * grunge, (H, W, 1))
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB").convert("RGBA")

    if glow > 0.05:                                    # cinematic accent glow (dark end)
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        gx, gy = rng.uniform(0.25, 0.75) * W, rng.uniform(0.25, 0.7) * H
        rad = rng.uniform(0.35, 0.75) * max(W, H)
        g = np.clip(1.0 - np.sqrt((xx - gx) ** 2 + (yy - gy) ** 2) / rad, 0, 1) ** 1.8
        gl = np.zeros((H, W, 4), np.uint8)
        for c in range(3):
            gl[:, :, c] = accent[c]
        gl[:, :, 3] = (g * 255 * glow * 0.55).astype(np.uint8)
        img = Image.alpha_composite(img, Image.fromarray(gl, "RGBA"))

    bl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bld = ImageDraw.Draw(bl)
    for _ in range(int(6 * grunge)):
        x, y = rng.uniform(0, W), rng.uniform(0, H)
        r = rng.uniform(0.05, 0.20) * max(W, H)
        tone = int(lerp(150, 60, mood_v))
        bld.ellipse((x - r, y - r, x + r, y + r), fill=(tone, tone, tone, int(20 * grunge)))
    img = Image.alpha_composite(img, bl.filter(ImageFilter.GaussianBlur(max(W, H) * 0.035)))

    if mood_v > 0.35:                                  # faint technical grid (dark end)
        grid = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(grid)
        step = max(28, int(min(W, H) * rng.uniform(0.045, 0.085)))
        ga = int(26 * (mood_v - 0.35) / 0.65)
        for x in range(0, W, step):
            gd.line((x, 0, x, H), fill=(*accent, ga), width=1)
        for y in range(0, H, step):
            gd.line((0, y, W, y), fill=(*accent, ga), width=1)
        img = Image.alpha_composite(img, grid)

    # ---------------- giant ghost letters (fill <-> outline, continuous) ----------
    giant = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(giant)
    gtxt = rng.choice([title.split()[0][:7].upper(), "1945", "CASE", "FILE", "TOP", "SECRET", "HU"])
    gf = _font(F_BLACK, giant_size)
    gx, gy = rng.uniform(-0.12, 0.45) * W, rng.uniform(-0.15, 0.55) * H
    ga = int(lerp(30, 46, mood_v) * grunge)
    if giant_style < 0.5:
        gd.text((gx, gy), gtxt, font=gf, fill=(*accent, ga))
    else:
        gd.text((gx, gy), gtxt, font=gf, fill=(0, 0, 0, 0),
                stroke_width=max(2, int(giant_size * 0.012)), stroke_fill=(*accent, ga + 14))
    img = Image.alpha_composite(img, _rot(giant, giant_rot, expand=False))

    # ---------------- solid accent block (continuous height, may be zero) ---------
    if block_frac > 0.01:
        bh = int(H * block_frac)
        blk = Image.new("RGBA", (W, bh), (*accent, 255))
        img.paste(blk, (0, 0 if block_top else H - bh), blk)

    # ---------------- layout regions ---------------------------------------------
    if landscape:
        subj_right = structure > 0.5
        subj_cx = sx0 + SW * (rng.uniform(0.66, 0.80) if subj_right else rng.uniform(0.20, 0.34))
        subj_cy = sy0 + SH * rng.uniform(0.48, 0.60)
        tx0, tx1 = (sx0, sx0 + SW * 0.55) if subj_right else (sx0 + SW * 0.45, sx1)
        ty0, ty1 = sy0 + SH * 0.10, sy1 - SH * 0.10
        subj_max_w, subj_max_h = SW * 0.50, SH * 1.02
    elif portrait:
        subj_bottom = structure > 0.5
        frac = rng.uniform(0.42, 0.56)
        if subj_bottom:
            subj_cy = sy0 + SH * (1 - frac * 0.5)
            ty0, ty1 = sy0 + SH * 0.03, sy0 + SH * (1 - frac) - SH * 0.03
        else:
            subj_cy = sy0 + SH * frac * 0.5
            ty0, ty1 = sy0 + SH * frac + SH * 0.03, sy1 - SH * 0.03
        subj_cx = sx0 + SW * rng.uniform(0.42, 0.58)
        tx0, tx1 = sx0 + SW * 0.04, sx1 - SW * 0.04
        subj_max_w, subj_max_h = SW * 0.98, SH * frac
    else:
        subj_right = structure > 0.5
        subj_cx = sx0 + SW * (0.70 if subj_right else 0.30)
        subj_cy = sy0 + SH * 0.58
        tx0, tx1 = (sx0, sx0 + SW * 0.58) if subj_right else (sx0 + SW * 0.42, sx1)
        ty0, ty1 = sy0 + SH * 0.08, sy1 - SH * 0.08
        subj_max_w, subj_max_h = SW * 0.52, SH * 0.92

    text_cx, avail = (tx0 + tx1) / 2, tx1 - tx0
    avail_h = ty1 - ty0

    # ---------------- diagonal accent band(s) — BEFORE the subject ----------------
    band_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    span = avail * band_span if band_span < 0.92 else W * 1.25   # full-bleed at the top end
    for b in range(n_bands):
        ang = band_angle + rng.uniform(-4, 4)
        bw = band_w * rng.uniform(0.7, 1.05)
        cy = (ty0 + avail_h * band_pos) + b * bw * 1.12
        col = (*accent, 255) if b == 0 else (*accent_deep, 235)
        strip = Image.new("RGBA", (int(span * 1.35), max(2, int(bw))), col)
        big = _rot(strip, ang)
        band_layer.paste(big, (int(text_cx - big.width / 2), int(cy - big.height / 2)), big)
    img = Image.alpha_composite(img, band_layer)

    # ---------------- subject (continuous zoom / position / frame / glow) ---------
    subj_box = None
    if subject and os.path.exists(subject):
        sub = Image.open(subject)
        sub = _auto_cutout(sub, cut_soft)   # always try; keeps the photo when the backdrop is busy
        scale = min((subj_max_h * zoom) / sub.height, (subj_max_w * zoom) / sub.width)
        sub = sub.resize((max(1, int(sub.width * scale)), max(1, int(sub.height * scale))), Image.LANCZOS)
        is_cut = sub.split()[3].getextrema()[0] < 200
        if frame_t > 3:
            pad = int(frame_t)
            if ornament > 0.55:
                framed = _ornate_frame(sub.width + 2 * pad, sub.height + 2 * pad, pad,
                                       lerp((18, 18, 20), (12, 12, 14), mood_v), accent, ornament, rng)
                if is_cut:
                    # punch the middle out so a cut-out hero never floats in a solid void
                    hole = Image.new("L", framed.size, 0)
                    ImageDraw.Draw(hole).rectangle((pad, pad, framed.width - pad, framed.height - pad), fill=255)
                    framed.putalpha(ImageChops.subtract(framed.split()[3], hole))
            else:
                framed = Image.new("RGBA", (sub.width + 2 * pad, sub.height + 2 * pad), (0, 0, 0, 0))
                fd = ImageDraw.Draw(framed)
                if not is_cut:
                    fd.rectangle((0, 0, framed.width - 1, framed.height - 1),
                                 fill=(*lerp((250, 250, 248), (22, 22, 24), flip), 255))
                fd.rectangle((0, 0, framed.width - 1, framed.height - 1),
                             outline=(*ink, 255), width=max(2, pad // 2))
            framed.paste(sub, (pad, pad), sub)
            sub = framed
        px, py = int(subj_cx - sub.width / 2), int(subj_cy - sub.height / 2)
        if glow > 0.08:                                # accent rim glow behind the cutout
            halo = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            am = sub.split()[3].point(lambda v: int(v * 0.9))
            tint = Image.new("RGBA", sub.size, (*accent, 255))
            tint.putalpha(am)
            halo.paste(tint, (px, py), tint)
            img = Image.alpha_composite(img, halo.filter(ImageFilter.GaussianBlur(max(8, sub.width * 0.05))))
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        off = max(6, int(sub.width * 0.02))
        strength = int(lerp(70, 150, mood_v))
        sub_alpha = sub.split()[3]
        if sub_alpha.getextrema()[0] < 200:
            # cut-out subject -> shadow follows the SILHOUETTE (no grey box around it)
            sil = Image.new("RGBA", sub.size, (0, 0, 0, 255))
            sil.putalpha(sub_alpha.point(lambda v: int(v * strength / 255)))
            sh.paste(sil, (px + off, py + int(off * 1.4)), sil)
        else:
            ImageDraw.Draw(sh).rectangle(
                (px + off, py + off * 1.4, px + sub.width + off, py + sub.height + off * 1.4),
                fill=(0, 0, 0, strength))
        img = Image.alpha_composite(img, sh.filter(ImageFilter.GaussianBlur(max(8, sub.width * 0.035))))
        img.paste(sub, (px, py), sub)
        subj_box = (px, py, px + sub.width, py + sub.height)

    # ---------------- hero typography (auto-fit, never clipped) -------------------
    words = title.upper().split() or ["UNTITLED"]
    accent_idx = rng.randrange(len(words))
    box_idx = rng.randrange(len(words)) if box_word else -1
    kick_h = int(SH * (0.055 if portrait else 0.075)) if kicker else 0
    sup_h = int(SH * (0.05 if portrait else 0.06)) if support else 0
    hero_h = avail_h - kick_h - sup_h - 12
    imgs, bw, bh, fs = _hero_block(
        title, hero_frac * (H if landscape else W) * 1.9, accent, ink, stroke, condense,
        accent_idx, box_idx, line_gap, avail, hero_h, 4 if portrait else 3, mood_v)

    bx = int(tx0 + (avail - bw) * align)
    by = int(ty0 + kick_h + max(0, (hero_h - bh) * rng.uniform(0.15, 0.85)))
    y = by
    for li in imgs:
        img.paste(li, (bx + int((bw - li.width) * align), y), li)
        y += li.height + int(line_gap)

    if kicker:
        kf = _font(F_EXTRA, max(14, fs * rng.uniform(0.22, 0.32)))
        kl = _tracked_text(kicker, kf, tracking, (*lerp(accent_deep, accent, flip), 255),
                           stroke=(*stroke, 255), sw=max(1, int(kf.size * 0.06)))
        if kl.width > avail:
            kl = kl.crop((0, 0, int(avail), kl.height))
        img.paste(kl, (bx + int((bw - kl.width) * align), by - kl.height - 4), kl)
    if support:
        sf = _font(F_BOLD, max(13, fs * 0.20))
        sl = _tracked_text(support, sf, tracking * 0.4, (*lerp((70, 70, 74), (205, 205, 205), flip), 255))
        if sl.width > avail:
            sl = sl.crop((0, 0, int(avail), sl.height))
        img.paste(sl, (bx + int((bw - sl.width) * align), min(sy1 - sl.height, y + 6)), sl)

    # ---------------- decorations -------------------------------------------------
    deco = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dd = ImageDraw.Draw(deco)
    for _ in range(int(deco_density)):
        x, y = rng.uniform(0.02, 0.98) * W, rng.uniform(0.03, 0.97) * H
        if bx - 12 < x < bx + bw + 12 and by - kick_h - 20 < y < by + bh + 20:
            continue
        if subj_box and subj_box[0] < x < subj_box[2] and subj_box[1] < y < subj_box[3]:
            continue
        kind = rng.random()
        s = rng.uniform(0.020, 0.062) * max(W, H)
        rot = rng.uniform(0, 360)
        col = (*accent, 255) if rng.random() < 0.62 else (*ink, 235)
        if kind < 0.34:
            _sparkle(dd, x, y, s * 0.5, col, rot, rng.uniform(0.20, 0.40))
        elif kind < 0.55:
            qm = _rot(_question_mark(s, (*accent, 255), (*accent_deep, 210), 2 + 5 * mood_v), rng.uniform(-25, 25))
            deco.paste(qm, (int(x), int(y)), qm)
        elif kind < 0.72:
            pp = _rot(_paper_plane(s, (250, 250, 250, 235)), rot)
            deco.paste(pp, (int(x), int(y)), pp)
        elif kind < 0.88:
            gl = _rot(_glyph(s * 0.8, (*ink, 150), rng), rng.uniform(-40, 40))
            deco.paste(gl, (int(x), int(y)), gl)
        else:
            dd.line((x, y, x + rng.uniform(-0.06, 0.06) * W, y + rng.uniform(-0.03, 0.03) * H),
                    fill=(*accent, 190), width=max(2, int(s * 0.06)))
    img = Image.alpha_composite(img, deco)

    # ---------------- brand tag (continuous corner, inside safe box) --------------
    tf = _font(F_EXTRA, max(16, int(min(W, H) * 0.026)))
    tl = Image.new("RGBA", (int(_measure(brand_tag, tf)) + 28, int(tf.size * 1.8)), (0, 0, 0, 0))
    tld = ImageDraw.Draw(tl)
    tld.rectangle((0, 0, tl.width - 1, tl.height - 1), fill=(*lerp((24, 24, 26), (10, 10, 12), mood_v), 238))
    tld.text((14, int(tf.size * 0.30)), brand_tag, font=tf, fill=(*accent, 255))
    # continuous corner choice, but never on top of the headline or the hero
    def _overlap(area, box):
        if not box:
            return 0
        ox = max(0, min(area[2], box[2]) - max(area[0], box[0]))
        oy = max(0, min(area[3], box[3]) - max(area[1], box[1]))
        return ox * oy

    text_box = (bx, by - kick_h - 8, bx + bw, by + bh + sup_h + 8)
    corners = []
    for c in range(4):
        cx = sx0 if c in (0, 2) else sx1 - tl.width
        cy = sy0 if c in (0, 1) else sy1 - tl.height
        corners.append((cx, cy, cx + tl.width, cy + tl.height))
    start = rng.randrange(4)
    order = [corners[(start + i) % 4] for i in range(4)]
    best = min(order, key=lambda a: _overlap(a, text_box) * 3 + _overlap(a, subj_box))
    img.paste(tl, (int(best[0]), int(best[1])), tl)

    # ---------------- finishing: scratches + vignette -----------------------------
    scr = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    scd = ImageDraw.Draw(scr)
    for _ in range(int(20 * grunge)):
        x, y = rng.uniform(0, W), rng.uniform(0, H)
        scd.line((x, y, x + rng.uniform(-40, 40), y + rng.uniform(-8, 8)),
                 fill=(255, 255, 255, int(lerp(20, 10, mood_v) * grunge)), width=1)
    img = Image.alpha_composite(img, scr)

    if vignette > 0.03:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        d = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
        v = np.clip((d - 0.55) / 0.85, 0, 1) ** 1.5 * vignette
        vg = np.zeros((H, W, 4), np.uint8)
        vg[:, :, 3] = (v * 255).astype(np.uint8)
        img = Image.alpha_composite(img, Image.fromarray(vg, "RGBA"))

    return img.convert("RGB")


def render_thumbnail(title: str, kicker: Optional[str] = None, subject: Optional[str] = None,
                     seed: Optional[int] = None, size: Tuple[int, int] = (1280, 720),
                     accent_hue: Optional[float] = None, **kw) -> Image.Image:
    """Back-compatible 16:9 entry point."""
    return render_poster(title, kicker=kicker, subject=subject, seed=seed, size=size,
                         accent_hue=accent_hue, platform="youtube_thumbnail", **kw)


def render_platform_set(title: str, kicker: Optional[str] = None, subject: Optional[str] = None,
                        seed: Optional[int] = None, platforms=None, **kw) -> dict:
    """One episode -> one poster per official platform size, same continuous design DNA.

    Each platform gets its OWN draw (its own structure/zoom/type), all from the same
    seed family so the episode stays recognisable across YouTube and Facebook."""
    from platform_specs import POSTER_PLATFORMS
    out = {}
    base = seed if seed is not None else random.randrange(1 << 30)
    for i, p in enumerate(platforms or POSTER_PLATFORMS):
        out[p] = render_poster(title, kicker=kicker, subject=subject, seed=base * 977 + i * 31 + 7,
                               platform=p, **kw)
    return out


def contact_sheet(images, cols: int = 3, pad: int = 10, cell: int = 460, bg=(16, 16, 18)) -> Image.Image:
    """Aspect-preserving contact sheet (handles mixed 9:16 / 16:9 / 4:5 canvases)."""
    if isinstance(images, dict):
        images = list(images.values())
    thumbs = []
    for im in images:
        t = im.copy()
        t.thumbnail((cell, cell), Image.LANCZOS)
        thumbs.append(t)
    # rows are as tall as their tallest member — no dead space under wide posters
    row_h = []
    for r in range((len(thumbs) + cols - 1) // cols):
        row_h.append(max(t.height for t in thumbs[r * cols:(r + 1) * cols]))
    sheet = Image.new("RGB", (cols * (cell + pad) + pad, sum(row_h) + pad * (len(row_h) + 1)), bg)
    y = pad
    for r, rh in enumerate(row_h):
        for c in range(cols):
            i = r * cols + c
            if i >= len(thumbs):
                break
            t = thumbs[i]
            sheet.paste(t, (pad + c * (cell + pad) + (cell - t.width) // 2, y + (rh - t.height) // 2))
        y += rh + pad
    return sheet


if __name__ == "__main__":
    import sys
    out = sys.argv[1] if len(sys.argv) > 1 else "/tmp/posters"
    os.makedirs(out, exist_ok=True)
    subject = os.path.join(ROOT, "docs", "design_reference", "demo_subject.png")
    samples = [
        ("THEY EXPECTED GANGSTERS", "GERMANY 1945"),
        ("13 DAYS ON THE BRINK", "CUBAN MISSILE CRISIS"),
        ("THE FIRST AMERICANS", "ROETGEN 1944"),
        ("WHITE SHEETS AT THE WINDOW", "THE SURRENDER"),
        ("DO YOU HAVE CHOCOLATE?", "1945"),
        ("THE MAYOR THEY MURDERED", "AACHEN"),
        ("NO SMILING ALLOWED", "NON-FRATERNIZATION"),
        ("CIGARETTES AND JAZZ", "OCCUPIED GERMANY"),
        ("THE DAY THEY LEFT", "THURINGIA 1945"),
    ]
    imgs = []
    for i, (title, kick) in enumerate(samples):
        im = render_thumbnail(title, kicker=kick, subject=subject, seed=100 + i)
        im.save(os.path.join(out, f"thumb_{i+1:02d}.png"))
        imgs.append(im)
    contact_sheet(imgs, cols=3).save(os.path.join(out, "contact_sheet.jpg"), quality=90)
    print(f"generated {len(imgs)} posters -> {out}")
