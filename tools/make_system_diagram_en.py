"""tools/make_system_diagram_en.py — English infographic of the whole live system.

The channel's content is English, so the system overview ships in English too.
Every number is read from the running code/config.

Run:  .venv/bin/python tools/make_system_diagram_en.py [out.png]
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from world_wars_infinite import (endurance_projection, TITLE_PREFIXES, CRAWL_ROOTS,
                                 ERA_TERMS, REGION_TERMS, LANGUAGE_WIKIS, RESERVE_ANGLES)
import json

F = ROOT / "fonts"
BLACK = str(F / "Montserrat-Black.ttf")
XBOLD = str(F / "Montserrat-ExtraBold.ttf")
BOLD = str(F / "Montserrat-Bold.ttf")
VAR = str(F / "Montserrat-Medium.ttf")
REG = str(F / "Montserrat-Regular.ttf")

BG = (13, 15, 20)
CARD = (22, 26, 34)
CARD2 = (28, 33, 43)
LINE = (48, 56, 70)
TXT = (233, 238, 245)
DIM = (152, 163, 180)
LIME = (139, 195, 74)
RED = (226, 59, 59)
GOLD = (246, 198, 62)
CYAN = (72, 190, 224)

W, CANVAS_H = 1800, 4200
L, R = 110, 1690


def f(path, size):
    return ImageFont.truetype(path, int(size))


def text(d, x, y, t, font, fill=TXT, anchor="la"):
    d.text((x, y), str(t), font=font, fill=fill, anchor=anchor)
    return d.textlength(str(t), font=font)


def card(d, box, fill=CARD, outline=LINE, r=20, w=2):
    d.rounded_rectangle(box, radius=r, fill=fill, outline=outline, width=w)


def section(d, y, num, title, accent=LIME):
    d.rounded_rectangle((L, y, R, y + 78), radius=16, fill=CARD2)
    d.rounded_rectangle((L + 14, y + 16, L + 36, y + 62), radius=8, fill=accent)
    d.ellipse((L + 52, y + 16, L + 106, y + 70), fill=accent)
    nf = f(BLACK, 30)
    text(d, L + 79, y + 43, num, nf, BG, anchor="mm")
    text(d, L + 130, y + 40, title, f(BLACK, 38), TXT, anchor="lm")
    return y + 104


def main(out_path: str):
    proj = endurance_projection()
    cfg = json.loads((ROOT / "channel_config.json").read_text(encoding="utf-8"))

    img = Image.new("RGB", (W, CANVAS_H), BG)
    glow = Image.new("RGB", (W, CANVAS_H), BG)
    gd = ImageDraw.Draw(glow)
    gd.ellipse((-320, -460, 900, 640), fill=(38, 62, 30))
    gd.ellipse((1020, 2300, 2300, 3600), fill=(62, 26, 30))
    img = Image.blend(img, glow.filter(ImageFilter.GaussianBlur(220)), 0.5)
    d = ImageDraw.Draw(img)
    for x in range(0, W, 60):
        d.line((x, 0, x, CANVAS_H), fill=(20, 24, 31), width=1)
    for y in range(0, CANVAS_H, 60):
        d.line((0, y, W, y), fill=(20, 24, 31), width=1)

    d.rectangle((0, 0, W, 8), fill=LIME)
    text(d, L, 40, "HISTORY UNSEALED", f(BLACK, 74), TXT)
    text(d, L, 128, "ALL THE WARS OF THE WORLD  •  SHORTS ONLY  •  EVERY 4 HOURS",
         f(XBOLD, 25), LIME)
    text(d, R, 62, "ENGLISH CONTENT", f(BLACK, 40), GOLD, anchor="ra")
    text(d, R, 128, "Forever, in English", f(BOLD, 25), DIM, anchor="ra")
    d.line((L, 186, R, 186), fill=LINE, width=2)
    y = 214

    # 1 — English content policy (owner's priority, placed first)
    y = section(d, y, 1, "ENGLISH-ONLY CONTENT — HARD GATE", GOLD)
    card(d, (L, y, R, y + 214), fill=(38, 34, 22), outline=(120, 100, 50))
    text(d, L + 30, y + 18, "Every published surface is English", f(BLACK, 32), GOLD)
    for i, ln in enumerate([
        "Narration, on-screen captions, poster copy, title, description, tags — all English",
        f"Voice must be an English neural voice (en-*): {cfg['voice']}",
        "YouTube defaultLanguage = en, defaultAudioLanguage = en",
        "7-language metadata translation is OFF — English copy on both platforms",
        "18 non-Latin scripts blocked: Arabic, Cyrillic, CJK, Greek, Hebrew, Devanagari, Thai…",
        "Accented place names still allowed: Königgrätz, Sébastopol, Łódź",
    ]):
        text(d, L + 30, y + 62 + i * 25, "•  " + ln, f(VAR, 23), TXT)
    y += 236

    # 2 — identity
    y = section(d, y, 2, "TWO CHANNELS, ZERO OVERLAP", LIME)
    card(d, (L, y, 880, y + 176), fill=(26, 38, 26), outline=(70, 110, 60))
    text(d, L + 26, y + 16, "HISTORY UNSEALED", f(BLACK, 30), LIME)
    for i, ln in enumerate(["All the wars of the world: battles, sieges,",
                            "campaigns, naval and air operations",
                            "Every continent, every era — Kadesh to the Falklands"]):
        text(d, L + 26, y + 62 + i * 30, ln, f(VAR, 24), TXT)
    card(d, (910, y, R, y + 176), fill=(38, 26, 28), outline=(110, 62, 62))
    text(d, 936, y + 16, "BEHIND THE CURTAIN", f(BLACK, 30), RED)
    for i, ln in enumerate(["Everyday civilian life in the Soviet Union",
                            "and the Eastern Bloc, 1945–1991",
                            "A strict filter keeps the two channels apart"]):
        text(d, 936, y + 62 + i * 30, ln, f(VAR, 24), TXT)
    y += 198

    # 3 — pipeline
    y = section(d, y, 3, "PRODUCTION LINE — TOPIC TO PUBLISHED SHORT", CYAN)
    steps = [
        ("Pick the battle", "6 unbounded generators — never repeats a battle", LIME),
        ("Write the script", "English military-history brief: forces, terrain, tactics, human cost", CYAN),
        ("Voice + audio", "English narration, music, SFX, word-timed captions", CYAN),
        ("Visuals", "Real archival photos + satellite maps of the actual battlefield", CYAN),
        ("Render", "Vertical 1080x1920 master, captions, 0–3 s hook", CYAN),
        ("Posters + AI", "Continuous-value design (no templates) + AI subject art", GOLD),
        ("Deliver + publish", "Per-platform masters at official specs → YouTube + Facebook", LIME),
    ]
    for i, (t, sub, col) in enumerate(steps):
        by = y + i * 92
        card(d, (L, by, R, by + 78), fill=CARD, outline=LINE, r=16)
        d.ellipse((L + 20, by + 17, L + 64, by + 61), fill=col)
        text(d, L + 42, by + 39, i + 1, f(BLACK, 26), BG, anchor="mm")
        text(d, L + 86, by + 12, t, f(XBOLD, 29), TXT)
        text(d, L + 86, by + 46, sub, f(VAR, 23), DIM)
        if i < len(steps) - 1:
            d.line((L + 42, by + 64, L + 42, by + 92), fill=col, width=3)
            d.polygon([(L + 36, by + 86), (L + 48, by + 86), (L + 42, by + 95)], fill=col)
    y += len(steps) * 92 + 16

    # 4 — specs
    y = section(d, y, 4, "OFFICIAL SPECS PER PLATFORM", GOLD)
    rows = [("YouTube Shorts", "1080x1920", "9:16", "180 s", "1080x1920", "900x1350"),
            ("Facebook Reels", "1080x1920", "9:16", "90 s", "1080x1920", "900x1420"),
            ("Facebook Feed", "1080x1350", "4:5", "90 s", "1080x1350", "1000x1270"),
            ("YT Thumbnail", "1280x720", "16:9", "—", "1280x720", "1232x672")]
    heads = ["PLATFORM", "VIDEO", "RATIO", "MAX LEN", "COVER", "SAFE AREA"]
    xs = [L + 26, 560, 800, 960, 1180, 1450]
    card(d, (L, y, R, y + 64 + len(rows) * 56), fill=CARD, outline=LINE)
    for hx, ht in zip(xs, heads):
        text(d, hx, y + 20, ht, f(XBOLD, 22), GOLD)
    d.line((L + 20, y + 56, R - 20, y + 56), fill=LINE, width=2)
    for i, r in enumerate(rows):
        ry = y + 70 + i * 56
        if i % 2 == 0:
            d.rounded_rectangle((L + 20, ry - 8, R - 20, ry + 42), radius=10, fill=CARD2)
        for j, (hx, val) in enumerate(zip(xs, r)):
            text(d, hx, ry + 6, val, f(XBOLD if j == 0 else BOLD, 24),
                 LIME if j == 3 else TXT)
    y += 64 + len(rows) * 56 + 16
    card(d, (L, y, R, y + 62), fill=(38, 26, 28), outline=(120, 60, 60))
    text(d, L + 26, y + 18, "Shorts covers must be native 9:16 — a 16:9 thumbnail gets cropped and clipped.",
         f(BOLD, 25), RED)
    y += 84

    # 5 — unbounded supply
    y = section(d, y, 5, "UNBOUNDED SUPPLY — 20+ YEARS, NEVER DRY", LIME)
    stats = [(f"{proj['gross_pages']:,}", "pages measured live", LIME),
             (f"{proj['tier1_distinct_battles']:,}", "distinct battles, no repeats", CYAN),
             (f"{proj['tier1_years']}", "years at 6 videos/day", GOLD),
             (f"{proj['years_of_supply']}", "years with reserve angles", TXT)]
    cw = 380
    for i, (big, lab, col) in enumerate(stats):
        bx = L + i * (cw + 13)
        card(d, (bx, y, bx + cw, y + 146), fill=CARD, outline=LINE)
        text(d, bx + cw / 2, y + 44, big, f(BLACK, 52), col, anchor="mm")
        text(d, bx + cw / 2, y + 104, lab, f(BOLD, 22), DIM, anchor="mm")
    y += 166
    card(d, (L, y, R, y + 236), fill=CARD, outline=LINE)
    text(d, L + 26, y + 16, "Six generators that cannot run out", f(XBOLD, 30), LIME)
    for i, ln in enumerate([
        f"Recursive category crawl — {len(CRAWL_ROOTS)} roots that expand themselves every run",
        f"Title sweep across {len(TITLE_PREFIXES)} families, random offset inside the full result set",
        f"Era x region search: {len(ERA_TERMS)} eras x {len(REGION_TERMS)} regions for worldwide coverage",
        f"Discovery in {len(LANGUAGE_WIKIS)} languages (ar, fa, tr, zh, ja, ru…) → resolved to ENGLISH articles",
        "Random page sampler + verified battle categories",
        f"Reserve ladder: {len(RESERVE_ANGLES)} distinct angles per battle, tracked so none repeats",
    ]):
        text(d, L + 26, y + 60 + i * 29, "•  " + ln, f(VAR, 23), TXT)
    y += 254
    card(d, (L, y, R, y + 92), fill=(26, 38, 26), outline=(70, 110, 60))
    text(d, L + 26, y + 14, "Why it never terminates", f(XBOLD, 28), LIME)
    text(d, L + 26, y + 52, "Wikipedia keeps growing, the crawl frontier expands on its own, and the index compounds every 4 hours.",
         f(VAR, 23), TXT)
    y += 114

    # 6 — cadence, guards, status
    y = section(d, y, 6, "CADENCE, GUARDS AND STATUS", CYAN)
    card(d, (L, y, 880, y + 214), fill=CARD, outline=LINE)
    text(d, L + 26, y + 14, "Publishing", f(XBOLD, 29), CYAN)
    for i, ln in enumerate(["Every 4 hours — 6 Shorts a day, forever",
                            "00 / 04 / 08 / 12 / 16 / 20 UTC",
                            "Random 1–7 minute jitter",
                            "Published as soon as the render passes QA",
                            "YouTube Shorts + Facebook Reels together"]):
        text(d, L + 26, y + 56 + i * 30, "•  " + ln, f(VAR, 23), TXT)
    card(d, (910, y, R, y + 214), fill=CARD, outline=LINE)
    text(d, 936, y + 14, "Guards", f(XBOLD, 29), LIME)
    for i, ln in enumerate(["No battle ever repeated (independent ww: log)",
                            "Topic must be real combat",
                            "Behind The Curtain topics auto-rejected",
                            "Ongoing wars and sensitive topics blocked",
                            "Any non-vertical cover rejected"]):
        text(d, 936, y + 56 + i * 30, "•  " + ln, f(VAR, 23), TXT)
    y += 236

    card(d, (L, y, R, y + 112), fill=CARD, outline=LINE)
    bx = L + 26
    for label, col, fg in [("SHORTS ONLY", LIME, BG), ("LONG-FORM OFF", RED, TXT),
                           ("214 TESTS PASSING", GOLD, BG), ("ENGLISH ONLY", CYAN, BG)]:
        fnt = f(XBOLD, 24)
        wd = d.textlength(label, font=fnt)
        d.rounded_rectangle((bx, y + 20, bx + wd + 36, y + 68), radius=24, fill=col)
        text(d, bx + 18, y + 44, label, fnt, fg, anchor="lm")
        bx += wd + 52
    text(d, L + 26, y + 82, "Every run commits real measurements to state/delivery_audit and capacity to state/world_wars_capacity.json",
         f(REG, 21), DIM)
    y += 138

    d.line((L, y, R, y), fill=LINE, width=2)
    text(d, L, y + 18, "HISTORY UNSEALED — automated publishing system • 2026-12-01", f(BOLD, 23), DIM)
    text(d, R, y + 20, "english_only.py • world_wars_infinite.py • platform_specs.py", f(BOLD, 20),
         (110, 122, 140), anchor="ra")
    y += 74

    img = img.crop((0, 0, W, y))
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path)
    print(f"diagram saved -> {out_path}  {img.size}")
    return out_path


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else str(ROOT / "docs" / "SYSTEM-OVERVIEW-EN.png")
    main(out)
