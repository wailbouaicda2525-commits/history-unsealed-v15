"""platform_specs.py — OFFICIAL per-platform dimensions for the SHORTS-ONLY policy.

OWNER POLICY (2026-12-01): long-form is CANCELLED. History Unsealed publishes SHORTS
only, on YouTube Shorts AND Facebook Reels, each with its own official measurements.

Every number here is a platform requirement, not a house style choice:
  * YouTube Shorts .... 1080x1920 (9:16), <= 180 s (3 min since 2024-10-15),
                        custom thumbnail 1280x720 (16:9, <= 2 MB),
                        Shorts cover 1080x1920 (9:16), safe core 900x1350.
  * Facebook Reels .... 1080x1920 (9:16), <= 90 s, cover 1080x1920,
                        safe core 1080x1420 (top/bottom 250 px eaten by UI).
  * Facebook feed ..... 1080x1350 (4:5) portrait card — the highest-reach feed shape.
  * YouTube thumbnail . 1280x720 (16:9) — standard watch-page miniature.

Usage:
    from platform_specs import spec, video_size, poster_size, safe_box, clamp_duration
    video_size("youtube_shorts")     -> (1080, 1920)
    poster_size("facebook_reels")    -> (1080, 1920)
    clamp_duration("facebook_reels", 112.0) -> 90.0
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Tuple


@dataclass(frozen=True)
class PlatformSpec:
    key: str
    label: str
    video: Tuple[int, int]              # official upload resolution (W, H)
    aspect: str
    max_seconds: float                  # hard platform ceiling
    target_seconds: float               # house target inside that ceiling
    fps: int
    vcodec: str = "libx264"
    acodec: str = "aac"
    video_bitrate: str = "10M"
    audio_bitrate: str = "192k"
    audio_rate: int = 48000
    max_file_mb: int = 4096
    cover: Tuple[int, int] = (1080, 1920)   # native vertical cover / poster
    thumb: Tuple[int, int] = (1280, 720)    # 16:9 miniature (watch page / feed share)
    thumb_max_mb: float = 2.0
    # UI overlays: pixels eaten by the platform chrome, measured from each edge.
    safe_insets: Tuple[int, int, int, int] = (0, 0, 0, 0)  # top, right, bottom, left
    hashtags: str = ""
    notes: str = ""


PLATFORMS: Dict[str, PlatformSpec] = {
    "youtube_shorts": PlatformSpec(
        key="youtube_shorts",
        label="YouTube Shorts",
        video=(1080, 1920),
        aspect="9:16",
        max_seconds=180.0,
        target_seconds=58.0,
        fps=30,
        video_bitrate="10M",
        max_file_mb=10240,
        cover=(1080, 1920),
        # CRITICAL: a Short's custom thumbnail MUST be native 9:16. Uploading a 16:9
        # 1280x720 miniature makes YouTube centre-crop it on the Shorts shelf, which
        # chops the headline in half. The vertical cover IS the Shorts thumbnail.
        thumb=(1080, 1920),
        thumb_max_mb=2.0,
        safe_insets=(180, 90, 390, 90),   # -> 900x1350 centre-safe core
        hashtags="#Shorts #HistoryUnsealed #USHistory #UntoldHistory",
        notes="Vertical + <=180 s is what makes YouTube classify the upload as a Short. "
              "Thumbnail must be 9:16, never a cropped 16:9.",
    ),
    "facebook_reels": PlatformSpec(
        key="facebook_reels",
        label="Facebook Reels",
        video=(1080, 1920),
        aspect="9:16",
        max_seconds=90.0,
        target_seconds=58.0,
        fps=30,
        video_bitrate="10M",
        max_file_mb=4096,
        cover=(1080, 1920),
        thumb=(1080, 1920),
        thumb_max_mb=4.0,
        safe_insets=(250, 120, 250, 60),  # -> 900x1420 centre-safe core
        hashtags="#Reels #HistoryUnsealed #USHistory #UntoldHistory",
        notes="Reels ceiling is 90 s — never ship the 180 s YouTube cut here.",
    ),
    "facebook_feed": PlatformSpec(
        key="facebook_feed",
        label="Facebook Feed card",
        video=(1080, 1350),
        aspect="4:5",
        max_seconds=90.0,
        target_seconds=45.0,
        fps=30,
        cover=(1080, 1350),
        thumb=(1080, 1350),
        thumb_max_mb=4.0,
        safe_insets=(40, 40, 40, 40),
        hashtags="#HistoryUnsealed #USHistory",
        notes="4:5 portrait takes the most vertical space in the Facebook feed.",
    ),
    "youtube_thumbnail": PlatformSpec(
        key="youtube_thumbnail",
        label="YouTube watch-page thumbnail",
        video=(1280, 720),
        aspect="16:9",
        max_seconds=0.0,
        target_seconds=0.0,
        fps=30,
        cover=(1280, 720),
        thumb=(1280, 720),
        thumb_max_mb=2.0,
        safe_insets=(24, 24, 24, 24),
        notes="16:9 miniature, JPG/PNG under 2 MB.",
    ),
}

# What the autopilot actually publishes every day (owner: YouTube + Facebook, Shorts only).
PUBLISH_PLATFORMS = ("youtube_shorts", "facebook_reels")
# Every poster/cover the studio renders for one episode.
POSTER_PLATFORMS = ("youtube_shorts", "youtube_thumbnail", "facebook_reels", "facebook_feed")


def spec(platform: str) -> PlatformSpec:
    try:
        return PLATFORMS[platform]
    except KeyError:
        raise KeyError(f"unknown platform {platform!r}; known: {', '.join(PLATFORMS)}") from None


def video_size(platform: str) -> Tuple[int, int]:
    return spec(platform).video


def poster_size(platform: str) -> Tuple[int, int]:
    return spec(platform).cover


def thumb_size(platform: str) -> Tuple[int, int]:
    return spec(platform).thumb


def safe_box(platform: str, size: Tuple[int, int] | None = None) -> Tuple[int, int, int, int]:
    """(x0, y0, x1, y1) region that platform chrome will never cover, for a given canvas."""
    s = spec(platform)
    w, h = size or s.cover
    st, sr, sb, sl = s.safe_insets
    # insets are defined on the official canvas; scale them if we render another size
    kx, ky = w / s.cover[0], h / s.cover[1]
    x0, y0 = int(sl * kx), int(st * ky)
    x1, y1 = int(w - sr * kx), int(h - sb * ky)
    if x1 - x0 < w * 0.35 or y1 - y0 < h * 0.35:      # never let insets eat the canvas
        x0, y0, x1, y1 = int(w * 0.08), int(h * 0.10), int(w * 0.92), int(h * 0.90)
    return x0, y0, x1, y1


def clamp_duration(platform: str, seconds: float) -> float:
    """Hard-trim a runtime to the platform ceiling (never exceeds the official max)."""
    return round(min(float(seconds), spec(platform).max_seconds), 2)


def fits(platform: str, seconds: float, size: Tuple[int, int] | None = None) -> bool:
    s = spec(platform)
    w, h = size or s.video
    return (w, h) == s.video and seconds <= s.max_seconds + 0.05


def ffmpeg_video_args(platform: str) -> list[str]:
    s = spec(platform)
    w, h = s.video
    return [
        "-vf", f"scale={w}:{h}:force_original_aspect_ratio=decrease,"
               f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:black,setsar=1",
        "-r", str(s.fps),
        "-c:v", s.vcodec, "-profile:v", "high", "-pix_fmt", "yuv420p",
        "-b:v", s.video_bitrate, "-maxrate", s.video_bitrate, "-bufsize", "20M",
        "-c:a", s.acodec, "-b:a", s.audio_bitrate, "-ar", str(s.audio_rate), "-ac", "2",
        "-movflags", "+faststart",
    ]


def summary() -> str:
    rows = ["platform            | video       | ratio | max s | cover       | thumb      | safe core"]
    for k in POSTER_PLATFORMS:
        s = spec(k)
        x0, y0, x1, y1 = safe_box(k)
        rows.append(
            f"{s.label:<20}| {s.video[0]}x{s.video[1]:<7}| {s.aspect:<5} | {s.max_seconds:<5.0f} | "
            f"{s.cover[0]}x{s.cover[1]:<7}| {s.thumb[0]}x{s.thumb[1]:<6}| {x1-x0}x{y1-y0}"
        )
    return "\n".join(rows)


if __name__ == "__main__":
    print(summary())
