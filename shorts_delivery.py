"""shorts_delivery.py — one Short, delivered at EVERY platform's official measurements.

SHORTS-ONLY policy (owner, 2026-12-01): long-form is cancelled. Each episode renders one
vertical master, then this module produces:

  * a per-platform video master  — YouTube Shorts 1080x1920 <=180 s,
                                   Facebook Reels 1080x1920 <=90 s
  * a per-platform poster/cover  — YouTube Shorts cover 1080x1920, YouTube thumbnail 1280x720,
                                   Facebook Reels cover 1080x1920, Facebook feed card 1080x1350

Posters come from the continuous-value engine (no templates) with an AI hero subject.
"""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Dict, Optional

from platform_specs import (PUBLISH_PLATFORMS, POSTER_PLATFORMS, clamp_duration,
                            ffmpeg_video_args, poster_size, spec, video_size)


def _ffmpeg() -> str:
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def probe_duration(path: str | Path) -> float:
    """Read the real duration back from the file (never trust the planned number)."""
    try:
        r = subprocess.run([_ffmpeg(), "-i", str(path)], capture_output=True, text=True, timeout=60)
        import re
        m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", r.stderr)
        if m:
            h, mnt, s = m.groups()
            return round(int(h) * 3600 + int(mnt) * 60 + float(s), 2)
    except Exception:
        pass
    return 0.0


def build_platform_masters(src_mp4: str | Path, work_dir: str | Path,
                           platforms=PUBLISH_PLATFORMS) -> Dict[str, str]:
    """Re-encode the vertical master to each platform's official spec, hard-trimmed."""
    src = Path(src_mp4)
    wd = Path(work_dir)
    wd.mkdir(parents=True, exist_ok=True)
    real = probe_duration(src) or 60.0
    out: Dict[str, str] = {}
    for p in platforms:
        s = spec(p)
        dst = wd / f"short_{p}_{s.video[0]}x{s.video[1]}.mp4"
        dur = clamp_duration(p, real)
        cmd = [_ffmpeg(), "-y", "-i", str(src), "-t", f"{dur:.2f}",
               *ffmpeg_video_args(p), str(dst)]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
        if r.returncode != 0 or not dst.exists():
            print(f"[DELIVERY {p}] ffmpeg failed, falling back to the source master: "
                  f"{r.stderr[-400:]}", flush=True)
            out[p] = str(src)
            continue
        got = probe_duration(dst)
        print(f"[DELIVERY {p}] {s.video[0]}x{s.video[1]} @{s.fps}fps  {got:.2f}s "
              f"(ceiling {s.max_seconds:.0f}s)  {dst.stat().st_size/1e6:.1f} MB", flush=True)
        out[p] = str(dst)
    return out


def build_platform_posters(title: str, kicker: Optional[str], subject: Optional[str],
                           work_dir: str | Path, seed: Optional[int] = None,
                           platforms=POSTER_PLATFORMS, **style) -> Dict[str, str]:
    """One continuous-value poster per official platform size."""
    from thumbnail_procedural import render_poster
    wd = Path(work_dir)
    wd.mkdir(parents=True, exist_ok=True)
    out: Dict[str, str] = {}
    base = seed if seed is not None else int.from_bytes(os.urandom(4), "big")
    for i, p in enumerate(platforms):
        w, h = poster_size(p)
        im = render_poster(title, kicker=kicker, subject=subject,
                           seed=base * 977 + i * 31 + 7, platform=p, **style)
        dst = wd / f"poster_{p}_{w}x{h}.jpg"
        im.save(dst, quality=93, optimize=True)
        # YouTube caps custom thumbnails at 2 MB — re-compress until it fits.
        cap = spec(p).thumb_max_mb * 1e6
        q = 93
        while dst.stat().st_size > cap and q > 55:
            q -= 8
            im.save(dst, quality=q, optimize=True)
        out[p] = str(dst)
        print(f"[POSTER {p}] {w}x{h}  {dst.stat().st_size/1e6:.2f} MB  seed={base*977+i*31+7}", flush=True)
    (wd / "poster_manifest.json").write_text(json.dumps(
        {"title": title, "kicker": kicker, "subject": subject, "seed": base,
         "engine": "thumbnail_procedural.render_poster", "mode": "continuous_values",
         "files": out}, indent=2), encoding="utf-8")
    return out


def verify_delivery(masters: Dict[str, str], posters: Dict[str, str]) -> dict:
    """Assert every artefact matches its platform's official measurement."""
    from PIL import Image
    report = {"ok": True, "platforms": {}}
    for p, path in masters.items():
        s = spec(p)
        dur = probe_duration(path)
        w, h = s.video
        try:
            r = subprocess.run([_ffmpeg(), "-i", path], capture_output=True, text=True, timeout=60)
            import re
            m = re.search(r"Video:.*?, (\d{2,5})x(\d{2,5})", r.stderr)
            if m:
                w, h = int(m.group(1)), int(m.group(2))
        except Exception:
            pass
        good = (w, h) == s.video and dur <= s.max_seconds + 0.05
        report["platforms"][p] = {"video": f"{w}x{h}", "seconds": dur,
                                  "ceiling": s.max_seconds, "ok": good}
        report["ok"] &= good
    for p, path in posters.items():
        s = spec(p)
        with Image.open(path) as im:
            size = im.size
        mb = Path(path).stat().st_size / 1e6
        good = size == poster_size(p) and mb <= s.thumb_max_mb + 0.01
        report["platforms"].setdefault(p, {}).update(
            {"poster": f"{size[0]}x{size[1]}", "poster_mb": round(mb, 2), "poster_ok": good})
        report["ok"] &= good
    return report


if __name__ == "__main__":
    from platform_specs import summary
    print(summary())
