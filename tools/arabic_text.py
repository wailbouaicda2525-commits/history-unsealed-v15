"""tools/arabic_text.py — correct Arabic rendering for Pillow without libraqm.

Pillow here has no Raqm/HarfBuzz layout engine, and the Google Arabic fonts ship only a
partial set of Unicode presentation forms, so arabic_reshaper + PIL produces tofu boxes.

Fix: shape the text with real HarfBuzz (uharfbuzz), then remap every glyph in the font to
a Private Use Area codepoint and let Pillow draw the shaped glyph string left-to-right.
Outlines, counters (holes), hinting and antialiasing all come from the real font.

    from arabic_text import ArabicText
    at = ArabicText("fonts/Tajawal-Bold.ttf", 32)
    width = at.draw(img, x_right, y_top, "كل حروب العالم", fill=(255,255,255), align="right")
"""
from __future__ import annotations

import io
import re
from functools import lru_cache

import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._c_m_a_p import cmap_format_4
from PIL import Image, ImageDraw, ImageFont

PUA_BASE = 0xE000
_AR = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")


@lru_cache(maxsize=16)
def _shaped_font_bytes(path: str) -> tuple[bytes, int]:
    """Return a copy of the font whose glyphs are addressable through the PUA."""
    tt = TTFont(path)
    order = tt.getGlyphOrder()
    mapping = {}
    for gid, name in enumerate(order):
        cp = PUA_BASE + gid
        if cp > 0xF8FF:
            break
        mapping[cp] = name
    sub = cmap_format_4(4)
    sub.platformID, sub.platEncID, sub.language = 3, 1, 0
    sub.cmap = mapping
    from fontTools.ttLib.tables._c_m_a_p import table__c_m_a_p
    cm = table__c_m_a_p()
    cm.tableVersion = 0
    cm.tables = [sub]
    tt["cmap"] = cm
    buf = io.BytesIO()
    tt.save(buf)
    return buf.getvalue(), tt["hhea"].ascent


@lru_cache(maxsize=64)
def _hb_font(path: str):
    data = open(path, "rb").read()
    face = hb.Face(data)
    font = hb.Font(face)
    font.scale = (face.upem, face.upem)
    return font, face.upem


def _is_arabic(ch: str) -> bool:
    return bool(_AR.match(ch))


def _runs(text: str) -> list[tuple[str, str]]:
    """Unicode bidi (L1/L2) then split into (logical_text, direction) runs in VISUAL order.

    This keeps embedded Latin and numbers reading left-to-right inside an RTL line,
    which naive run-splitting gets wrong ('فالـShorts وتقطّع' must not lose its spaces)."""
    from bidi import algorithm as A
    try:
        st = A.get_empty_storage()
        base = A.get_base_level(text)
        st["base_level"] = base
        st["base_dir"] = ("L", "R")[base]
        A.get_embedding_levels(text, st, False, False)
        A.explicit_embed_and_overrides(st, False)
        A.resolve_weak_types(st, False)
        A.resolve_neutral_types(st, False)
        A.resolve_implicit_levels(st, False)
        A.reorder_resolved_levels(st, False)      # chars are now in VISUAL order
        # mirroring is left to HarfBuzz, which mirrors RTL glyphs itself
        chars = [c["ch"] for c in st["chars"]]
        levels = [c["level"] for c in st["chars"]]
        out, cur, cur_rtl = [], "", None
        for ch, lv in zip(chars, levels):
            rtl = bool(lv % 2)
            if cur_rtl is None or rtl == cur_rtl:
                cur += ch
                cur_rtl = rtl if cur_rtl is None else cur_rtl
            else:
                out.append((cur, cur_rtl))
                cur, cur_rtl = ch, rtl
        if cur:
            out.append((cur, cur_rtl))
        # RTL runs are now in visual (reversed) order; HarfBuzz wants logical order.
        return [(t[::-1], "rtl") if r else (t, "ltr") for t, r in out]
    except Exception as e:
        print(f'[arabic_text] bidi fallback: {e}', flush=True)
        return [(text, "rtl" if _AR.search(text) else "ltr")]


class ArabicText:
    def __init__(self, path: str, size: int):
        self.path, self.size = str(path), int(size)
        blob, ascent_units = _shaped_font_bytes(self.path)
        self.pil = ImageFont.truetype(io.BytesIO(blob), self.size)
        self.hb, self.upem = _hb_font(self.path)
        self.ascent = ascent_units * self.size / self.upem

    def _shape_run(self, text: str, direction: str) -> str:
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        buf.direction = direction
        if direction == "rtl":
            buf.script = "Arab"
            buf.language = "ar"
        hb.shape(self.hb, buf)
        return "".join(chr(PUA_BASE + i.codepoint) for i in buf.glyph_infos)

    def visual(self, text: str) -> str:
        return "".join(self._shape_run(t, d) for t, d in _runs(text))

    def width(self, text: str) -> float:
        return self.pil.getlength(self.visual(text))

    def draw(self, img: Image.Image, x: float, y_top: float, text: str,
             fill=(255, 255, 255), align: str = "right") -> float:
        """y_top is the top of the line box. align='right' treats x as the right edge."""
        s = self.visual(text)
        w = self.pil.getlength(s)
        x0 = x - w if align == "right" else (x - w / 2 if align == "center" else x)
        d = ImageDraw.Draw(img)
        d.text((x0, y_top + self.ascent), s, font=self.pil, fill=fill, anchor="ls")
        return w


if __name__ == "__main__":
    import sys
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    img = Image.new("RGB", (1400, 900), (14, 16, 22))
    d = ImageDraw.Draw(img)
    samples = [
        ("كل حروب العالم — النظام الآلي الكامل", "Tajawal-Black.ttf", 46),
        ("خط الإنتاج: من الموضوع إلى النشر", "Tajawal-Bold.ttf", 40),
        ("القياسات الرسمية لكل منصة والمنطقة الآمنة", "Tajawal-Medium.ttf", 34),
        ("عرض لا نهائي: 21 سنة بمعركة مختلفة كل مرة", "Tajawal-Regular.ttf", 32),
        ("فهمتك، الخدمة تخدم بلا نهاية إن شاء الله", "Tajawal-Bold.ttf", 36),
        ("معركة حطين واليرموك والقادسية وكنّاي", "Amiri-Bold.ttf", 40),
        ("المصغّرة 16:9 كانت تتقصّ فالـShorts وتقطّع النص", "Tajawal-Bold.ttf", 32),
        ("• 00 / 04 / 08 / 12 / 16 / 20 UTC", "Tajawal-Regular.ttf", 30),
        ("الفهرس يتراكم في state/world_wars_index.json كل 4 ساعات", "Tajawal-Medium.ttf", 30),
        ("140 اختبار ناجح • 14 PR مدمج • 105.2 سنة", "Tajawal-Bold.ttf", 32),
    ]
    y = 30
    for text, fname, size in samples:
        at = ArabicText(str(root / "fonts" / fname), size)
        w = at.draw(img, 1360, y, text, fill=(235, 240, 248))
        d.line((1360 - w, y + size + 16, 1360, y + size + 16), fill=(60, 70, 86))
        y += size + 44
    out = str(root / "docs" / "_arabic_render_check.png")
    img.save(out)
    print("saved", out)
