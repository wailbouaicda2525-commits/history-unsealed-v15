"""tools/test_shorts_only.py — proves the SHORTS-ONLY policy and the official measurements.

Run:  .venv/bin/python tools/test_shorts_only.py
No API keys, no network: everything is measured locally (ffmpeg + Pillow).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from platform_specs import (PLATFORMS, PUBLISH_PLATFORMS, POSTER_PLATFORMS, clamp_duration,
                            ffmpeg_video_args, poster_size, safe_box, spec, video_size)
from thumbnail_procedural import render_poster, render_platform_set
from shorts_delivery import build_platform_masters, build_platform_posters, verify_delivery, probe_duration

PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"   [{detail}]" if detail else ""))


def main():
    print("=" * 78)
    print("SHORTS-ONLY POLICY + OFFICIAL PLATFORM MEASUREMENTS")
    print("=" * 78)

    # ---------------- 1. official measurements ----------------
    check("YouTube Shorts video is 1080x1920", video_size("youtube_shorts") == (1080, 1920))
    check("YouTube Shorts ceiling is 180 s", spec("youtube_shorts").max_seconds == 180)
    check("Shorts thumbnail is NATIVE 9:16 (no shelf crop)", spec("youtube_shorts").thumb == (1080, 1920))
    check("watch-page thumbnail platform stays 1280x720", spec("youtube_thumbnail").thumb == (1280, 720))
    check("YouTube thumbnail cap is 2 MB", spec("youtube_shorts").thumb_max_mb == 2.0)
    check("Facebook Reels video is 1080x1920", video_size("facebook_reels") == (1080, 1920))
    check("Facebook Reels ceiling is 90 s", spec("facebook_reels").max_seconds == 90)
    check("Facebook Reels cover is native 9:16", poster_size("facebook_reels") == (1080, 1920))
    check("Facebook feed card is 1080x1350 (4:5)", poster_size("facebook_feed") == (1080, 1350))
    check("both publish platforms are 9:16", all(spec(p).aspect == "9:16" for p in PUBLISH_PLATFORMS))
    check("publish set is YouTube + Facebook", set(PUBLISH_PLATFORMS) == {"youtube_shorts", "facebook_reels"})

    # ---------------- 2. duration ceilings & safe zones ----------------
    check("112 s is trimmed to 90 s for Reels", clamp_duration("facebook_reels", 112.0) == 90.0)
    check("112 s survives on YouTube Shorts", clamp_duration("youtube_shorts", 112.0) == 112.0)
    check("200 s is trimmed to 180 s for Shorts", clamp_duration("youtube_shorts", 200.0) == 180.0)
    for p in POSTER_PLATFORMS:
        w, h = poster_size(p)
        x0, y0, x1, y1 = safe_box(p)
        check(f"{p} safe core sits inside the canvas",
              0 <= x0 < x1 <= w and 0 <= y0 < y1 <= h, f"{x1-x0}x{y1-y0} in {w}x{h}")
    check("Shorts safe core is 900x1350",
          (lambda b: (b[2] - b[0], b[3] - b[1]))(safe_box("youtube_shorts")) == (900, 1350))
    check("Reels safe core is 900x1420",
          (lambda b: (b[2] - b[0], b[3] - b[1]))(safe_box("facebook_reels")) == (900, 1420))
    check("ffmpeg args carry the official resolution",
          "scale=1080:1920" in " ".join(ffmpeg_video_args("facebook_reels")))

    # ---------------- 3. policy: long-form OFF, shorts ON ----------------
    cfg = json.loads((ROOT / "channel_config.json").read_text(encoding="utf-8"))
    pol = cfg.get("youtube_policy", {})
    check("config: shorts_only is true", pol.get("shorts_only") is True)
    check("config: longform_enabled is false", pol.get("longform_enabled") is False)
    check("config: legacy longform_only flag is gone", "longform_only" not in pol)
    check("config: duplicate protection stays ON", pol.get("topic_duplicate_protection") is True)
    check("config: 19:00 ET publish window kept", pol.get("daily_publish_et") == "19:00")
    lf = (ROOT / "longform_v20.py").read_text(encoding="utf-8")
    check("longform_v20.py self-blocks", 'if not cfg.get("youtube_policy", {}).get("longform_enabled", False):' in lf)
    rd = (ROOT / "run_daily_v20.py").read_text(encoding="utf-8")
    check("run_daily_v20.py no longer parks Shorts", "FORCE_SHORT_OVERRIDE" not in rd)
    check("run_daily_v20.py publishes Facebook Reels", "upload_fb_reel" in rd)
    check("run_daily_v20.py uploads the 9:16 cover as Shorts thumbnail",
          'thumbnail_path=posters.get("youtube_shorts")' in rd)
    up = (ROOT / "uploader_v15.py").read_text(encoding="utf-8")
    check("uploader hard-blocks a 16:9 Shorts thumbnail", "YT SHORTS THUMB BLOCKED" in up)
    lfw = (ROOT / ".github/workflows/longform_doc_every_2days.yml").read_text(encoding="utf-8")
    check("long-form workflow schedule is disabled", "\n    - cron:" not in lfw)
    sw = (ROOT / ".github/workflows/daily_shorts_4x.yml").read_text(encoding="utf-8")
    # OWNER 2026-12-02: GitHub schedule deleted; cron-job.org API fires every 4 h.
    check("shorts workflow has NO GitHub schedule", "- cron:" not in sw)
    check("shorts workflow is API-triggered", "workflow_dispatch:" in sw)
    check("shorts publish immediately (no 19:00 pile-up)", "DISABLE_PRIME_SCHEDULE: '1'" in sw)
    check("shorts workflow passes FB credentials", "FB_PAGE_ACCESS_TOKEN" in sw)

    # ---------------- 4. continuous-value poster engine ----------------
    subj = ROOT / "docs/design_reference/demo_subject.png"
    subject = str(subj) if subj.exists() else None
    a = render_poster("THEY EXPECTED GANGSTERS", kicker="GERMANY 1945", subject=subject, seed=42)
    b = render_poster("THEY EXPECTED GANGSTERS", kicker="GERMANY 1945", subject=subject, seed=42)
    c = render_poster("THEY EXPECTED GANGSTERS", kicker="GERMANY 1945", subject=subject, seed=43)
    check("same seed reproduces the identical poster", a.tobytes() == b.tobytes())
    check("a different seed gives a different design", a.tobytes() != c.tobytes())
    hashes = {render_poster("NO SMILING ALLOWED", subject=subject, seed=s).tobytes() for s in range(12)}
    check("12 seeds -> 12 unique designs (no template rotation)", len(hashes) == 12, f"{len(hashes)}/12")
    moods = {render_poster("TEST", subject=subject, seed=5, mood=m).tobytes() for m in (0.0, .25, .5, .75, 1.0)}
    check("mood is a continuous axis (5 moods -> 5 designs)", len(moods) == 5)
    long_title = "THE EXTRAORDINARY UNTOLD STORY OF THE MAYOR THEY MURDERED IN AACHEN"
    lt = render_poster(long_title, kicker="OCCUPIED GERMANY 1944", subject=subject, seed=9)
    check("very long headline still renders 1280x720", lt.size == (1280, 720))

    # ---------------- 5. per-platform poster set ----------------
    with tempfile.TemporaryDirectory() as td:
        posters = build_platform_posters("THE FIRST AMERICANS", "ROETGEN 1944", subject, td, seed=1944)
        for p in POSTER_PLATFORMS:
            from PIL import Image
            with Image.open(posters[p]) as im:
                check(f"poster {p} is exactly {poster_size(p)}", im.size == poster_size(p),
                      f"{im.size[0]}x{im.size[1]}")
            mb = Path(posters[p]).stat().st_size / 1e6
            check(f"poster {p} respects the size cap", mb <= spec(p).thumb_max_mb + .01, f"{mb:.2f} MB")
        check("poster manifest written", (Path(td) / "poster_manifest.json").exists())

        # ---------------- 6. real ffmpeg delivery at official specs ----------------
        src = Path(td) / "src.mp4"
        ff = __import__("imageio_ffmpeg").get_ffmpeg_exe()
        # 112-second 1080x1920 test master: too long for Reels, fine for Shorts
        subprocess.run([ff, "-y", "-f", "lavfi", "-i", "color=c=navy:s=1080x1920:r=30:d=112",
                        "-f", "lavfi", "-i", "sine=frequency=220:duration=112",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
                        str(src)], capture_output=True, timeout=900)
        check("test master created", src.exists())
        masters = build_platform_masters(src, td)
        rep = verify_delivery(masters, posters)
        yt = rep["platforms"]["youtube_shorts"]
        fb = rep["platforms"]["facebook_reels"]
        check("YouTube master keeps 112 s (<=180)", 111.0 <= yt["seconds"] <= 113.0, f"{yt['seconds']}s")
        check("Reels master is hard-trimmed to 90 s", 89.0 <= fb["seconds"] <= 90.1, f"{fb['seconds']}s")
        check("YouTube master is 1080x1920", yt["video"] == "1080x1920", yt["video"])
        check("Reels master is 1080x1920", fb["video"] == "1080x1920", fb["video"])
        check("full delivery report passes", rep["ok"] is True)

    print("=" * 78)
    print(f"RESULT: {len(PASS)} passed, {len(FAIL)} failed")
    if FAIL:
        for f in FAIL:
            print("  FAILED:", f)
    print("=" * 78)
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
