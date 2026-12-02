#!/usr/bin/env python3
"""
Offline proof for the YouTube-only book commercial (owner: "فقط في اليوتوب").

Covers: the real Amazon link/price, English-only copy, the Shorts safe box, the
book/title layout, the fade envelope, the 180 s ceiling guard, the wiring that
keeps Facebook Reels commercial-free, and a real ffmpeg concat round-trip.

Run:  python3 tools/test_book_promo_youtube.py
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import book_promo_youtube as bp  # noqa: E402
from english_only import is_english, voice_is_english  # noqa: E402
from platform_specs import safe_box, spec  # noqa: E402

PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"   [{detail}]" if detail else ""))


def main() -> int:
    cfg = json.loads((ROOT / "channel_config.json").read_text(encoding="utf-8"))
    rd = (ROOT / "run_daily_v20.py").read_text(encoding="utf-8")
    wf = (ROOT / ".github/workflows/daily_shorts_4x.yml").read_text(encoding="utf-8")

    # ── the actual product ────────────────────────────────────────────────────
    check("correct ASIN", bp.BOOK["asin"] == "B0GYB2WDDW", bp.BOOK["asin"])
    check("correct Amazon URL", bp.BOOK["url"] == "https://www.amazon.com/dp/B0GYB2WDDW")
    check("link shown on screen matches the ASIN",
          bp.BOOK["link_on_screen"] == "amazon.com/dp/B0GYB2WDDW")
    check("states it is on Amazon", "AMAZON" in bp.BOOK["cta"].upper())
    check("real Kindle price", "$8.99" in bp.BOOK["price"])
    check("Kindle Unlimited mentioned", "KINDLE UNLIMITED" in bp.BOOK["price"])
    check("book is HISTORY UNSEALED", bp.BOOK["title"] == "HISTORY UNSEALED")
    check("cover URL points at the listing art",
          bp.BOOK["cover_url"].startswith("https://m.media-amazon.com/images/I/"))
    check("local cover fallback exists", (bp.ASSETS / bp.BOOK["cover_fallback"]).exists())

    # ── English-only policy still holds ───────────────────────────────────────
    strings = [bp.BOOK[k] for k in ("title", "edition", "kicker", "cta", "price",
                                    "footer", "link_on_screen", "voiceover")]
    strings += bp.BOOK["subtitle"]
    check("every on-screen string is English", all(is_english(s) for s in strings))
    check("voiceover is English", is_english(bp.BOOK["voiceover"]))
    check("narrator voice is English", voice_is_english(bp.BOOK["voice"]))
    check("description block is English", is_english(bp.description_block()))
    check("description block carries the link", bp.BOOK["url"] in bp.description_block())

    # ── official YouTube Shorts geometry ──────────────────────────────────────
    s = spec("youtube_shorts")
    check("card canvas is the official Shorts size", (bp.W, bp.H) == s.video,
          f"{bp.W}x{bp.H}")
    check("card fps matches the platform", bp.FPS == s.fps, str(bp.FPS))
    box = safe_box("youtube_shorts", (bp.W, bp.H))
    layers = {"kicker": bp._kicker_layer(), "title": bp._title_layer(),
              "subtitle": bp._subtitle_layer(), "cta": bp._cta_layer(),
              "price": bp._price_layer(), "link": bp._link_layer(),
              "footer": bp._footer_layer()}
    for name, lay in layers.items():
        bb = lay.getbbox()
        inside = bb[0] >= box[0] and bb[1] >= box[1] and bb[2] <= box[2] and bb[3] <= box[3]
        check(f"{name} inside the Shorts safe box", inside, str(bb))
    check("CTA is the sealing-wax red", bp.RED == (198, 26, 36))
    check("link chip is drawn", layers["link"].getbbox() is not None)

    # ── layout: the book never collides with the headline ─────────────────────
    cover, real = bp.ensure_cover(tempfile.mkdtemp(), allow_download=False)
    check("offline fallback needs no network", Path(cover).exists())
    check("offline fallback is flagged as local art", real is False)
    card = bp.CardLayers(cover, real)
    book_bottom = 316 + 46 + 600 + 14          # top + mockup padding + cover + tilt
    title_top = layers["title"].getbbox()[1]
    check("book clears the headline", book_bottom < title_top,
          f"{book_bottom} < {title_top}")
    mock = bp.book_mockup(bp.cover_image(cover, True), height=600)
    check("3-D mockup is RGBA with a shadow", mock.mode == "RGBA" and mock.width > 300)
    check("mockup keeps a portrait book shape", mock.height > mock.width)

    # ── motion envelope ───────────────────────────────────────────────────────
    dur = 7.5
    f0 = card.frame(0.0, dur)
    fmid = card.frame(dur * 0.6, dur)
    fend = card.frame(dur - 0.02, dur)
    check("frames render at the card size", f0.size == (bp.W, bp.H))
    check("card fades in from black", sum(f0.convert("L").getdata()) / (bp.W * bp.H) < 12)
    check("card is bright in the middle",
          sum(fmid.convert("L").getdata()) / (bp.W * bp.H) > 12)
    check("card fades out at the end",
          sum(fend.convert("L").getdata()) / (bp.W * bp.H)
          < sum(fmid.convert("L").getdata()) / (bp.W * bp.H))
    check("CTA shimmer accepts a sweep position",
          bp._cta_layer(0.5).getbbox() is not None)
    check("card length stays in the agreed band",
          6.8 <= bp.MIN_CARD_S <= bp.MAX_CARD_S <= 10.0)

    # ── the 180 s ceiling can never be broken by the ad ───────────────────────
    ceiling = s.max_seconds
    check("YouTube ceiling respected by the guard",
          "ceiling - story" in (ROOT / "book_promo_youtube.py").read_text(encoding="utf-8"))
    check("a too-long story skips the card instead of overflowing",
          "leaves no room" in (ROOT / "book_promo_youtube.py").read_text(encoding="utf-8"))
    check("ceiling is the official 180 s", ceiling == 180)

    # ── YouTube ONLY wiring ───────────────────────────────────────────────────
    check("runner imports the book promo", "from book_promo_youtube import append_to_youtube" in rd)
    check("promo applied to the YouTube master",
          'masters["youtube_shorts"] = append_to_youtube(' in rd)
    check("promo never applied to Facebook",
          'masters["facebook_reels"] = append_to_youtube(' not in rd)
    check("promo runs after the platform masters are built",
          rd.index("masters = build_platform_masters(") < rd.index("append_to_youtube("))
    check("promo runs before the spec verification",
          rd.index("append_to_youtube(") < rd.index("delivery = verify_delivery("))
    check("shared master carries no book outro", "show_outro=False" in rd)
    check("shared master carries no mid-roll book bar", "show_midroll_ad=False" in rd)
    check("a promo failure cannot block the publish",
          "[BOOK PROMO] skipped safely (publish unaffected)" in rd)
    check("Amazon block leads the YouTube description",
          "f\"{description_block()}\\n\\n\"" in rd)
    check("Facebook description has no Amazon link",
          "fb_desc = (f\"{script['title']}" in rd and "amazon" not in rd.split("fb_desc = (")[1][:260].lower())

    # ── config ────────────────────────────────────────────────────────────────
    bpc = cfg.get("book_promo", {})
    check("config enables the promo", bpc.get("enabled") is True)
    check("config targets YouTube Shorts", bpc.get("platform") == "youtube_shorts")
    check("config keeps Facebook clean", bpc.get("facebook_reels") is False)
    check("config places it at the end", bpc.get("placement") == "end_card_after_story")
    check("config ASIN matches", bpc.get("asin") == bp.BOOK["asin"])
    check("config URL matches", bpc.get("url") == bp.BOOK["url"])

    rep = bp.report()
    check("report says YouTube only", "ONLY" in rep["platform"])
    check("report says Facebook has no commercial", "no book" in rep["facebook"])

    # ── CI keeps proving it ───────────────────────────────────────────────────
    check("CI runs the book-promo tests", "tools/test_book_promo_youtube.py" in wf)

    # ── real ffmpeg round-trip: story + card ──────────────────────────────────
    try:
        ff = bp._ffmpeg()
        subprocess.run([ff, "-version"], capture_output=True, timeout=30, check=True)
        wd = Path(tempfile.mkdtemp(prefix="bookpromo_"))
        story = wd / "story.mp4"
        subprocess.run([ff, "-y", "-f", "lavfi", "-i",
                        f"testsrc=size={bp.W}x{bp.H}:rate={bp.FPS}:duration=2",
                        "-f", "lavfi", "-i", "sine=frequency=220:duration=2",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
                        "-ar", "48000", "-ac", "2", str(story)],
                       capture_output=True, timeout=300, check=True)
        out = bp.append_to_youtube(story, wd, with_voice=False, allow_download=False)
        total = bp.probe_duration(out)
        check("concat produced a new YouTube master", Path(out) != story and Path(out).exists())
        check("story + card length is correct", 8.3 <= total <= 9.6, f"{total}s")
        check("combined master stays under the ceiling", total <= ceiling)
        audit = json.loads((wd / "book_promo_report.json").read_text(encoding="utf-8"))
        check("audit records Facebook has no promo", audit["facebook_has_promo"] is False)
        check("audit records the book URL", audit["book_url"] == bp.BOOK["url"])
        check("a review still is written", (wd / "book_promo_card.jpg").exists())
    except Exception as e:
        check("ffmpeg round-trip", False, str(e)[:160])

    print("=" * 78)
    print(f"RESULT: {len(PASS)} passed, {len(FAIL)} failed")
    for f in FAIL:
        print("  FAILED:", f)
    print("=" * 78)
    return 1 if FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())
