#!/usr/bin/env python3
"""
book_promo_youtube.py — the owner's BOOK COMMERCIAL, appended to the END of the
YouTube Short only. Facebook Reels never carries it.

Owner request (2026-12-02, Darija):
  "فاليوتوب برك ... دير اعلان لكتابنا لكي شيتروه، قولهم بلي كاين ف أمازون
   https://www.amazon.com/dp/B0GYB2WDDW . هز صورة و حطها ثاني في اخر الفيديو.
   دير حاجة احترافية. فقط في اليوتوب"

What this produces
------------------
A cinematic 1080x1920 / 30 fps end card (≈7–9 s) that is CONCATENATED after the
story, not overlaid on it:

  * the REAL Amazon cover art (downloaded once, cached in assets/, with a local
    fallback so an offline runner still renders a identical-looking card),
  * a 3-D hardcover mockup — spine, gilded page block, drop shadow, gold rim,
  * slow push-in + float, staged fade-ins, a gold shimmer sweep across the CTA,
  * "OUT NOW ON AMAZON" + the real price + the real link on screen,
  * the channel narrator reading one English call-to-action over the cinema bed.

Everything is inside the YouTube Shorts safe box, so the Shorts UI (right-hand
button rail, bottom title row) never covers the link or the button.

YouTube only: run_daily_v20 appends this AFTER build_platform_masters(), so the
Facebook master is byte-for-byte the story with no commercial.
"""
from __future__ import annotations

import json
import math
import os
import subprocess
from functools import lru_cache
from pathlib import Path
from typing import Optional, Tuple

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"
FONT_DIR = ROOT / "fonts"

W, H, FPS = 1080, 1920, 30
PLATFORM = "youtube_shorts"

BOOK = {
    "asin": "B0GYB2WDDW",
    "url": "https://www.amazon.com/dp/B0GYB2WDDW",
    "link_on_screen": "amazon.com/dp/B0GYB2WDDW",
    "title": "HISTORY UNSEALED",
    "subtitle": ["25 HIDDEN TURNING POINTS THAT SECRETLY",
                 "REWROTE AMERICA & THE MODERN WORLD"],
    "edition": "COLLECTOR'S ILLUSTRATED EDITION",
    "kicker": "THE ARCHIVE CONTINUES",
    "cta": "OUT NOW ON AMAZON",
    "price": "KINDLE $8.99   •   FREE WITH KINDLE UNLIMITED",
    "footer": "LINK IN THE DESCRIPTION",
    # The live cover straight from the Amazon listing (runners have open internet).
    "cover_url": "https://m.media-amazon.com/images/I/81VEVmSTg5L._SL1500_.jpg",
    "cover_cache": "book_amazon_B0GYB2WDDW.jpg",
    "cover_fallback": "book2_cover.png",
    "voiceover": ("The full archive is out now on Amazon. History Unsealed. "
                  "Link in the description."),
    "voice": "en-US-ChristopherNeural",
}

# Palette lifted from the book itself: archive navy, gold leaf, sealing-wax red.
NAVY_TOP = (12, 20, 40)
NAVY_BOT = (4, 7, 14)
GOLD = (240, 200, 96)
GOLD_DIM = (168, 136, 62)
RED = (198, 26, 36)
PAPER = (247, 245, 239)
GREY = (176, 187, 206)

MIN_CARD_S = 6.8
MAX_CARD_S = 10.0


# ────────────────────────────────── helpers ──────────────────────────────────
def _ffmpeg() -> str:
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


@lru_cache(maxsize=64)
def _font(name: str, size: int) -> ImageFont.FreeTypeFont:
    path = FONT_DIR / name
    if not path.exists():
        path = FONT_DIR / "Montserrat-Bold.ttf"
    return ImageFont.truetype(str(path), size)


def _ease_out(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return 1.0 - (1.0 - x) ** 3


def _ease_back(x: float) -> float:
    x = min(1.0, max(0.0, x))
    c1, c3 = 1.70158, 2.70158
    return 1.0 + c3 * (x - 1.0) ** 3 + c1 * (x - 1.0) ** 2


def _stage(t: float, start: float, span: float = 0.55) -> float:
    """0→1 progress of one staged reveal."""
    return _ease_out((t - start) / span) if span > 0 else 1.0


def probe_duration(path: str | Path) -> float:
    try:
        r = subprocess.run([_ffmpeg(), "-i", str(path)], capture_output=True,
                           text=True, timeout=60)
        import re
        m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", r.stderr)
        if m:
            h, mnt, s = m.groups()
            return round(int(h) * 3600 + int(mnt) * 60 + float(s), 2)
    except Exception:
        pass
    return 0.0


# ─────────────────────────────── cover artwork ───────────────────────────────
def ensure_cover(work_dir: str | Path, allow_download: bool = True) -> Tuple[str, bool]:
    """Return (cover_path, is_the_real_amazon_cover).

    Order: cached real cover → live Amazon download → the channel's own cover art.
    A runner with no internet still produces the card; it just typesets the title
    onto the local art instead of using the JPEG that already carries it.
    """
    cached = ASSETS / BOOK["cover_cache"]
    if cached.exists() and cached.stat().st_size > 4096:
        return str(cached), True

    if allow_download:
        import urllib.request
        req = urllib.request.Request(
            BOOK["cover_url"],
            headers={"User-Agent": "Mozilla/5.0 (history-unsealed-book-promo)"})
        try:
            with urllib.request.urlopen(req, timeout=25) as r:
                data = r.read()
            if len(data) > 4096:
                for dest in (cached, Path(work_dir) / BOOK["cover_cache"]):
                    try:
                        dest.parent.mkdir(parents=True, exist_ok=True)
                        dest.write_bytes(data)
                        return str(dest), True
                    except OSError:
                        continue
        except Exception as e:  # offline sandbox, CDN hiccup, 403 …
            print(f"[BOOK PROMO] live cover unavailable ({e}); using local art.", flush=True)

    return str(ASSETS / BOOK["cover_fallback"]), False


def cover_image(path: str | Path, typeset_title: bool) -> Image.Image:
    """The cover as RGB. When we fell back to local art, print the real title on it."""
    cov = Image.open(path).convert("RGB")
    if not typeset_title:
        return cov
    cov = cov.resize((900, int(900 * cov.height / cov.width)), Image.LANCZOS)
    d = ImageDraw.Draw(cov)
    cw, ch = cov.size
    d.text((cw // 2, int(ch * 0.135)), "HISTORY", fill=GOLD,
           font=_font("Montserrat-Black.ttf", 104), anchor="mm")
    d.text((cw // 2, int(ch * 0.225)), "UNSEALED", fill=GOLD,
           font=_font("Montserrat-Black.ttf", 104), anchor="mm")
    y = int(ch * 0.285)
    d.line([(cw * 0.24, y), (cw * 0.76, y)], fill=GOLD_DIM, width=3)
    d.text((cw // 2, int(ch * 0.335)), "25 HIDDEN TURNING POINTS", fill=PAPER,
           font=_font("Montserrat-SemiBold.ttf", 34), anchor="mm")
    d.text((cw // 2, int(ch * 0.375)), "THAT REWROTE THE MODERN WORLD", fill=GREY,
           font=_font("Montserrat-Medium.ttf", 27), anchor="mm")
    return cov


def book_mockup(cover: Image.Image, height: int = 600) -> Image.Image:
    """A hardcover in three-quarter view: spine, gilded page block, shadow, gold rim."""
    bw = max(1, int(height * cover.width / cover.height))
    cov = cover.resize((bw, height), Image.LANCZOS)
    spine = max(26, int(bw * 0.11))
    pages = max(12, int(bw * 0.05))
    pad = 46
    cw, ch = spine + bw + pages + pad * 2, height + pad * 2
    canvas = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    ox, oy = pad, pad

    shadow = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(
        [ox + 14, oy + 20, ox + spine + bw + pages + 10, oy + height + 18],
        radius=10, fill=(0, 0, 0, 190))
    canvas = Image.alpha_composite(canvas, shadow.filter(ImageFilter.GaussianBlur(16)))
    d = ImageDraw.Draw(canvas)

    # spine — a leaning quadrilateral so the book reads as a solid object
    lean = int(height * 0.022)
    d.polygon([(ox, oy + lean), (ox + spine, oy), (ox + spine, oy + height),
               (ox, oy + height - lean)], fill=(14, 20, 36, 255))
    for i in range(spine):
        shade = int(10 + 26 * math.sin(math.pi * (i / max(1, spine))))
        d.line([(ox + i, oy + lean - int(lean * i / spine)),
                (ox + i, oy + height - lean + int(lean * i / spine))],
               fill=(14 + shade, 20 + shade, 36 + shade, 255))
    d.line([(ox + 4, oy + lean + 16), (ox + spine - 4, oy + 16)], fill=GOLD_DIM, width=2)
    d.line([(ox + 4, oy + height - lean - 16), (ox + spine - 4, oy + height - 16)],
           fill=GOLD_DIM, width=2)

    # gilded page block
    d.rectangle([ox + spine + bw - 2, oy + 9, ox + spine + bw + pages, oy + height - 9],
                fill=(236, 226, 202, 255), outline=(168, 152, 122, 255), width=1)
    for px in range(ox + spine + bw + 1, ox + spine + bw + pages - 1, 3):
        d.line([(px, oy + 11), (px, oy + height - 11)], fill=(196, 184, 156, 200), width=1)

    canvas.paste(cov.convert("RGBA"), (ox + spine, oy))
    d = ImageDraw.Draw(canvas)
    d.rectangle([ox + spine, oy, ox + spine + bw, oy + height], outline=(*GOLD, 210), width=2)
    # gloss: a soft vertical sheen near the hinge
    sheen = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    ImageDraw.Draw(sheen).rectangle([ox + spine + 6, oy + 2, ox + spine + 26, oy + height - 2],
                                    fill=(255, 255, 255, 46))
    canvas = Image.alpha_composite(canvas, sheen.filter(ImageFilter.GaussianBlur(7)))
    return canvas.rotate(-2.0, expand=True, resample=Image.BICUBIC)


# ──────────────────────────────── card layers ────────────────────────────────
def _background() -> Image.Image:
    """Archive navy gradient + rhumb-line rose + vignette + gold dossier frame."""
    bg = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(bg)
    for y in range(H):
        k = y / (H - 1)
        d.line([(0, y), (W, y)],
               fill=tuple(int(NAVY_TOP[i] + (NAVY_BOT[i] - NAVY_TOP[i]) * k) for i in range(3)))

    chart = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cd = ImageDraw.Draw(chart)
    cx, cy = W // 2, 760
    for r in (250, 420, 600, 790):
        cd.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(*GOLD, 20), width=2)
    for a in range(0, 360, 15):
        rad = math.radians(a)
        cd.line([(cx, cy), (cx + 1200 * math.cos(rad), cy + 1200 * math.sin(rad))],
                fill=(*GOLD, 13), width=1)
    for a in range(0, 360, 45):
        rad = math.radians(a)
        px, py = cx + 420 * math.cos(rad), cy + 420 * math.sin(rad)
        for b in range(0, 360, 30):
            rb = math.radians(b)
            cd.line([(px, py), (px + 900 * math.cos(rb), py + 900 * math.sin(rb))],
                    fill=(*GOLD, 8), width=1)
    bg = Image.alpha_composite(bg.convert("RGBA"), chart)

    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([cx - 430, cy - 430, cx + 430, cy + 430],
                                 fill=(255, 214, 130, 40))
    bg = Image.alpha_composite(bg, glow.filter(ImageFilter.GaussianBlur(120)))

    vig = Image.new("L", (W, H), 0)
    ImageDraw.Draw(vig).ellipse([-260, -200, W + 260, H + 200], fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(190))
    bg = Image.composite(bg, Image.new("RGBA", (W, H), (2, 4, 9, 255)), vig)

    fd = ImageDraw.Draw(bg)
    fd.rectangle([44, 210, W - 44, H - 300], outline=(*GOLD_DIM, 90), width=2)
    for (x, y, dx, dy) in ((44, 210, 1, 1), (W - 44, 210, -1, 1),
                           (44, H - 300, 1, -1), (W - 44, H - 300, -1, -1)):
        fd.line([(x, y), (x + 46 * dx, y)], fill=GOLD, width=4)
        fd.line([(x, y), (x, y + 46 * dy)], fill=GOLD, width=4)
    return bg.convert("RGB")


def _kicker_layer() -> Image.Image:
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    f = _font("SpecialElite-Regular.ttf", 30)
    tw = d.textlength(BOOK["kicker"], font=f)
    x0, x1 = (W - tw) / 2 - 34, (W + tw) / 2 + 34
    d.rounded_rectangle([x0, 250, x1, 308], radius=8, fill=(*RED, 235),
                        outline=(*GOLD, 230), width=2)
    d.text((W // 2, 280), BOOK["kicker"], fill=PAPER, font=f, anchor="mm")
    return lay


def _title_layer() -> Image.Image:
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.text((W // 2, 1058), BOOK["title"], fill=GOLD,
           font=_font("Montserrat-Black.ttf", 74), anchor="mm")
    d.line([(W // 2 - 300, 1104), (W // 2 + 300, 1104)], fill=(*GOLD_DIM, 220), width=2)
    return lay


def _subtitle_layer() -> Image.Image:
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.text((W // 2, 1148), BOOK["subtitle"][0], fill=PAPER,
           font=_font("Montserrat-SemiBold.ttf", 29), anchor="mm")
    d.text((W // 2, 1188), BOOK["subtitle"][1], fill=PAPER,
           font=_font("Montserrat-SemiBold.ttf", 29), anchor="mm")
    d.text((W // 2, 1232), BOOK["edition"], fill=(*GOLD, 225),
           font=_font("SpecialElite-Regular.ttf", 24), anchor="mm")
    return lay


def _cta_layer(shimmer: float = -1.0) -> Image.Image:
    """Red sealing-wax button. `shimmer` in 0..1 sweeps a gold gloss across it."""
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    x0, y0, x1, y1 = 132, 1258, W - 132, 1350
    d.rounded_rectangle([x0, y0, x1, y1], radius=16, fill=(*RED, 255),
                        outline=(*GOLD, 255), width=3)
    d.text((W // 2, (y0 + y1) // 2 + 1), BOOK["cta"], fill=(255, 253, 250),
           font=_font("Montserrat-ExtraBold.ttf", 44), anchor="mm")
    if 0.0 <= shimmer <= 1.0:
        band = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        bd = ImageDraw.Draw(band)
        cx = x0 - 160 + (x1 - x0 + 320) * shimmer
        bd.polygon([(cx, y1), (cx + 90, y1), (cx + 150, y0), (cx + 60, y0)],
                   fill=(255, 240, 200, 70))
        band = band.filter(ImageFilter.GaussianBlur(9))
        mask = Image.new("L", (W, H), 0)
        ImageDraw.Draw(mask).rounded_rectangle([x0, y0, x1, y1], radius=16, fill=255)
        band.putalpha(Image.composite(band.getchannel("A"), Image.new("L", (W, H), 0), mask))
        lay = Image.alpha_composite(lay, band)
    return lay


def _price_layer() -> Image.Image:
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.text((W // 2, 1384), BOOK["price"], fill=GREY,
           font=_font("Montserrat-SemiBold.ttf", 26), anchor="mm")
    return lay


def _link_layer() -> Image.Image:
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    f = _font("Montserrat-SemiBold.ttf", 32)
    tw = d.textlength(BOOK["link_on_screen"], font=f)
    x0, x1 = (W - tw) / 2 - 30, (W + tw) / 2 + 30
    d.rounded_rectangle([x0, 1414, x1, 1478], radius=10, fill=(8, 12, 22, 235),
                        outline=(*GOLD, 235), width=2)
    d.text((W // 2, 1446), BOOK["link_on_screen"], fill=GOLD, font=f, anchor="mm")
    return lay


def _footer_layer() -> Image.Image:
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    f = _font("Montserrat-Bold.ttf", 24)
    txt = BOOK["footer"]
    tw = d.textlength(txt, font=f)
    d.text((W // 2, 1508), txt, fill=PAPER, font=f, anchor="mm")
    for sx in (W // 2 - tw / 2 - 40, W // 2 + tw / 2 + 40):
        d.polygon([(sx - 13, 1500), (sx + 13, 1500), (sx, 1520)], fill=(*GOLD, 235))
    return lay


class CardLayers:
    """Everything static is built once; each frame only moves and fades it."""

    def __init__(self, cover_path: str, real_cover: bool, book_h: int = 600):
        self.bg = _background()
        self.book = book_mockup(cover_image(cover_path, not real_cover), height=book_h)
        self.kicker = _kicker_layer()
        self.title = _title_layer()
        self.subtitle = _subtitle_layer()
        self.price = _price_layer()
        self.link = _link_layer()
        self.footer = _footer_layer()
        self.real_cover = real_cover

    def frame(self, t: float, dur: float) -> Image.Image:
        fr = self.bg.convert("RGBA")

        # 3-D book: staged rise, then a slow push-in with a gentle float.
        a = _stage(t, 0.15, 0.75)
        if a > 0:
            push = 1.0 + 0.055 * min(1.0, t / max(0.1, dur))
            bw = max(1, int(self.book.width * push))
            bh = max(1, int(self.book.height * push))
            bk = self.book.resize((bw, bh), Image.LANCZOS)
            if a < 1:
                bk.putalpha(bk.getchannel("A").point(lambda v: int(v * a)))
            bx = (W - bw) // 2
            by = int(316 + (1 - a) * 46 + 5 * math.sin(t * 1.15))
            fr.alpha_composite(bk, (bx, by))

        for layer, start, rise in ((self.kicker, 0.05, 18), (self.title, 0.85, 26),
                                   (self.subtitle, 1.30, 22), (self.price, 2.10, 16),
                                   (self.link, 2.45, 16), (self.footer, 2.85, 12)):
            p = _stage(t, start)
            if p <= 0:
                continue
            lay = layer
            if p < 1:
                lay = layer.copy()
                lay.putalpha(lay.getchannel("A").point(lambda v: int(v * p)))
            fr.alpha_composite(lay, (0, int((1 - p) * rise)))

        # CTA pops in, then a gold gloss sweeps it every ~2.6 s.
        cp = _stage(t, 1.75, 0.5)
        if cp > 0:
            pop = 0.92 + 0.08 * _ease_back(min(1.0, (t - 1.75) / 0.5))
            shimmer = -1.0
            if t > 2.6:
                cyc = (t - 2.6) % 2.6
                if cyc < 0.85:
                    shimmer = cyc / 0.85
            cta = _cta_layer(shimmer)
            if pop != 1.0 or cp < 1:
                cw, chh = int(W * pop), int(H * pop)
                cta = cta.resize((cw, chh), Image.LANCZOS)
                if cp < 1:
                    cta.putalpha(cta.getchannel("A").point(lambda v: int(v * cp)))
                fr.alpha_composite(cta, ((W - cw) // 2, (H - chh) // 2))
            else:
                fr.alpha_composite(cta)

        # Match-cut in from the story, gentle fade out at the very end.
        fade = min(1.0, t / 0.35, max(0.0, (dur - t) / 0.45))
        if fade < 1.0:
            fr = Image.blend(Image.new("RGBA", (W, H), (2, 4, 9, 255)), fr, fade)
        return fr.convert("RGB")


# ─────────────────────────────── clip production ─────────────────────────────
def _silence_mp3(path: Path) -> str:
    subprocess.run([_ffmpeg(), "-y", "-f", "lavfi", "-i",
                    "anullsrc=r=48000:cl=mono", "-t", "0.4", "-q:a", "9", str(path)],
                   capture_output=True, timeout=120)
    return str(path)


def make_voiceover(work_dir: str | Path, enabled: bool = True, voice: str | None = None) -> Tuple[str, float]:
    """Narrator CTA in English. Falls back to silence if TTS is unreachable."""
    wd = Path(work_dir)
    wd.mkdir(parents=True, exist_ok=True)
    mp3 = wd / "book_promo_voice.mp3"
    v = voice or BOOK["voice"]
    if enabled:
        try:
            from english_only import assert_english, assert_english_voice
            assert_english(BOOK["voiceover"], "book promo voiceover")
            assert_english_voice(v)
            from voice_engine_v15 import synthesize_voice_v15
            _words, dur, _audio = None, 0.0, None
            res = synthesize_voice_v15(BOOK["voiceover"], str(mp3),
                                       voice=v, rate="+0%", pitch="-2Hz")
            if isinstance(res, tuple):
                for item in res:
                    if isinstance(item, (int, float)) and 0.5 < float(item) < 60:
                        dur = float(item)
                        break
            dur = dur or probe_duration(mp3)
            if mp3.exists() and dur > 0.5:
                print(f"[BOOK PROMO] narrator CTA {dur:.2f}s", flush=True)
                return str(mp3), dur
        except Exception as e:
            print(f"[BOOK PROMO] voiceover unavailable ({e}); music bed only.", flush=True)
    return _silence_mp3(wd / "book_promo_silence.mp3"), 0.0


def render_clip(out_mp4: str | Path, work_dir: str | Path,
                voice_mp3: Optional[str] = None, voice_dur: float = 0.0,
                allow_download: bool = True, duration: Optional[float] = None) -> dict:
    """Render the end card to its own 1080x1920 / 30 fps H.264 + AAC file."""
    from platform_specs import ffmpeg_video_args

    wd = Path(work_dir)
    wd.mkdir(parents=True, exist_ok=True)
    out = Path(out_mp4)
    cover, real = ensure_cover(wd, allow_download=allow_download)
    layers = CardLayers(cover, real)

    dur = duration if duration else min(MAX_CARD_S, max(MIN_CARD_S, voice_dur + 1.7))
    dur = round(float(dur), 2)
    frames = int(round(dur * FPS))

    audio = wd / "book_promo_audio.m4a"
    try:
        from voice_engine_v15 import mix_cinema_audio_v15
        mix_cinema_audio_v15(voice_mp3, dur, 0.45, str(audio), seed=7717, sfx_plan=[
            (0.18, "whoosh", 0.30, 0.5), (0.30, "paper", 0.26, 0.46),
            (1.78, "stamp", 0.34, 0.5), (2.48, "pin", 0.24, 0.55),
            (max(0.6, dur - 1.1), "shutter", 0.26, 0.5),
        ])
    except Exception as e:
        print(f"[BOOK PROMO] cinema bed unavailable ({e}); silent card.", flush=True)
        subprocess.run([_ffmpeg(), "-y", "-f", "lavfi", "-i",
                        "anullsrc=r=48000:cl=stereo", "-t", f"{dur:.2f}",
                        "-c:a", "aac", "-b:a", "192k", str(audio)],
                       capture_output=True, timeout=180)

    cmd = [_ffmpeg(), "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "pipe:0", "-i", str(audio),
           "-map", "0:v:0", "-map", "1:a:0", "-t", f"{dur:.2f}",
           *ffmpeg_video_args(PLATFORM), str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                            stderr=subprocess.PIPE)
    stills = []
    try:
        for i in range(frames):
            t = i / FPS
            fr = layers.frame(t, dur)
            if i in (int(frames * 0.2), int(frames * 0.55), int(frames * 0.92)):
                stills.append(fr.copy())
            proc.stdin.write(fr.tobytes())
        proc.stdin.close()
        err = proc.stderr.read().decode("utf-8", "ignore")
        proc.wait(timeout=900)
    except BrokenPipeError:
        err = proc.stderr.read().decode("utf-8", "ignore")
        proc.wait(timeout=60)
    if proc.returncode != 0 or not out.exists():
        raise RuntimeError(f"book promo render failed: {err[-800:]}")

    for k, im in enumerate(stills):
        im.save(wd / f"book_promo_still_{k + 1}.jpg", quality=94)
    layers.frame(dur * 0.62, dur).save(wd / "book_promo_card.jpg", quality=95)

    got = probe_duration(out)
    info = {"file": str(out), "seconds": got or dur, "frames": frames,
            "size_mb": round(out.stat().st_size / 1e6, 2),
            "real_amazon_cover": real, "cover": cover,
            "voiceover_seconds": round(voice_dur, 2),
            "book_url": BOOK["url"], "platform": PLATFORM}
    print(f"[BOOK PROMO] card {got or dur:.2f}s  {info['size_mb']} MB  "
          f"cover={'amazon' if real else 'local art'}", flush=True)
    return info


def append_to_youtube(yt_master: str | Path, work_dir: str | Path,
                      with_voice: bool = True, allow_download: bool = True,
                      voice: str | None = None) -> str:
    """Concatenate the commercial after the story — YouTube master ONLY.

    Returns the new YouTube master path (or the untouched one if anything fails,
    so a promo problem can never block the publish).
    If voice is given (from voice_rotation), the promo uses the SAME voice as
    the story → no decalage, consistent per-video identity.
    """
    from platform_specs import ffmpeg_video_args, spec, clamp_duration

    wd = Path(work_dir)
    src = Path(yt_master)
    ceiling = spec(PLATFORM).max_seconds
    story = probe_duration(src) or 0.0

    voice, vdur = make_voiceover(wd, enabled=with_voice, voice=voice)
    card_s = min(MAX_CARD_S, max(MIN_CARD_S, vdur + 1.7))
    if story and story + card_s > ceiling:
        card_s = max(0.0, ceiling - story - 0.3)
        if card_s < 4.0:
            print(f"[BOOK PROMO] story {story:.1f}s leaves no room under the "
                  f"{ceiling:.0f}s ceiling — skipping the card.", flush=True)
            return str(src)

    clip = wd / "book_promo_card.mp4"
    info = render_clip(clip, wd, voice_mp3=voice, voice_dur=vdur,
                       allow_download=allow_download, duration=round(card_s, 2))

    dst = wd / "short_youtube_with_book_promo.mp4"
    vf = (f"[0:v]scale={W}:{H},fps={FPS},setsar=1[v0];"
          f"[1:v]scale={W}:{H},fps={FPS},setsar=1[v1];"
          "[0:a]aformat=sample_rates=48000:channel_layouts=stereo[a0];"
          "[1:a]aformat=sample_rates=48000:channel_layouts=stereo[a1];"
          "[v0][a0][v1][a1]concat=n=2:v=1:a=1[vc][a];"
          f"[vc]scale={W}:{H}:force_original_aspect_ratio=decrease,"
          f"pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:black,setsar=1[v]")
    # -vf cannot be combined with -filter_complex on the same stream: keep the
    # platform's codec/bitrate/audio flags and drop its simple -vf pair.
    args = ffmpeg_video_args(PLATFORM)
    out_args = []
    skip = False
    for a in args:
        if skip:
            skip = False
            continue
        if a == "-vf":
            skip = True
            continue
        out_args.append(a)
    cmd = [_ffmpeg(), "-y", "-i", str(src), "-i", str(clip),
           "-filter_complex", vf, "-map", "[v]", "-map", "[a]",
           "-t", f"{clamp_duration(PLATFORM, story + card_s):.2f}",
           *out_args, str(dst)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
    if r.returncode != 0 or not dst.exists():
        print(f"[BOOK PROMO] concat failed, publishing the story alone: "
              f"{r.stderr[-500:]}", flush=True)
        return str(src)

    total = probe_duration(dst)
    info.update({"youtube_master": str(dst), "story_seconds": story,
                 "total_seconds": total, "ceiling_seconds": ceiling,
                 "facebook_has_promo": False})
    (wd / "book_promo_report.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    print(f"[BOOK PROMO] YouTube master {total:.2f}s = story {story:.2f}s + card "
          f"{info['seconds']:.2f}s  (Facebook untouched)", flush=True)
    return str(dst)


def description_block() -> str:
    """The Amazon block for the YouTube description (English, link first)."""
    return (
        "📚 GET THE BOOK — HISTORY UNSEALED: 25 Hidden Turning Points That Secretly\n"
        "Rewrote America & The Modern World (Collector's Illustrated Edition)\n"
        "👉 Amazon Kindle ($8.99 • FREE with Kindle Unlimited):\n"
        f"{BOOK['url']}\n"
        "As seen at the end of this Short."
    )


def report() -> dict:
    return {
        "module": "book_promo_youtube.py",
        "platform": "YouTube Shorts ONLY",
        "facebook": "no book commercial, story only",
        "book": BOOK["title"],
        "asin": BOOK["asin"],
        "url": BOOK["url"],
        "price": BOOK["price"],
        "placement": "concatenated AFTER the story (end card)",
        "card_seconds": f"{MIN_CARD_S}-{MAX_CARD_S}",
        "video": f"{W}x{H} @{FPS}fps, inside the Shorts safe box",
        "cover": "live Amazon JPEG, cached in assets/ (local art fallback)",
        "audio": "English narrator CTA over the cinema bed",
    }


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="YouTube-only book commercial")
    ap.add_argument("--master", help="YouTube master to append the card to")
    ap.add_argument("--work-dir", default="/tmp/book_promo")
    ap.add_argument("--card-only", action="store_true", help="render just the card")
    ap.add_argument("--no-voice", action="store_true")
    ap.add_argument("--offline", action="store_true", help="never hit the Amazon CDN")
    a = ap.parse_args()
    if a.card_only:
        v, vd = make_voiceover(a.work_dir, enabled=not a.no_voice)
        print(json.dumps(render_clip(Path(a.work_dir) / "book_promo_card.mp4", a.work_dir,
                                     voice_mp3=v, voice_dur=vd,
                                     allow_download=not a.offline), indent=2))
    elif a.master:
        print(append_to_youtube(a.master, a.work_dir, with_voice=not a.no_voice,
                                allow_download=not a.offline))
    else:
        print(json.dumps(report(), indent=2))
