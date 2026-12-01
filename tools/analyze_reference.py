"""Capture a reference video every N seconds and build labeled contact sheets for analysis.

Run:  .venv/bin/python tools/analyze_reference.py <video_path> [interval_sec] [out_dir]
Defaults: interval=5s, out_dir=/tmp/reference_analysis

Outputs:
  frames/f_0001.jpg ...      one frame every `interval` seconds (480px wide, timestamp burned)
  sheets/sheet_01.jpg ...    5x5 contact sheets (25 frames each) with timestamps, for fast review
  stats.json                 per-frame brightness / dominant-color / scene-cut hints
  probe.txt                  duration / resolution / fps

This is the owner's "دير كابيتير على كل 5 ثواني و حلل" step: systematic frame capture so the
montage style (framing, color grade, text, maps, pacing) can be analyzed frame-by-frame.
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
import cv2
import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()


def probe(path):
    r = subprocess.run([FFMPEG, "-i", path], capture_output=True, text=True)
    return r.stderr


def fmt_ts(sec):
    return f"{int(sec)//60:02d}:{int(sec)%60:02d}"


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        raise SystemExit("usage: analyze_reference.py <video_path> [interval_sec] [out_dir]")
    video = sys.argv[1]
    interval = float(sys.argv[2]) if len(sys.argv) > 2 else 5.0
    out = sys.argv[3] if len(sys.argv) > 3 else "/tmp/reference_analysis"
    fdir = os.path.join(out, "frames")
    sdir = os.path.join(out, "sheets")
    os.makedirs(fdir, exist_ok=True)
    os.makedirs(sdir, exist_ok=True)

    info = probe(video)
    open(os.path.join(out, "probe.txt"), "w").write(info)
    dur = None
    for line in info.splitlines():
        if "Duration" in line:
            t = line.split("Duration:")[1].split(",")[0].strip()
            h, m, s = t.split(":")
            dur = int(h) * 3600 + int(m) * 60 + float(s)
    print(f"video: {video}\nduration: {dur}s -> ~{int(dur/interval)+1} frames @ {interval}s")

    # Extract one frame every `interval` seconds, scaled to 480px wide.
    subprocess.run([FFMPEG, "-y", "-v", "error", "-i", video,
                    "-vf", f"fps=1/{interval},scale=480:-2",
                    "-q:v", "3", os.path.join(fdir, "f_%04d.jpg")], check=True)
    frames = sorted(f for f in os.listdir(fdir) if f.endswith(".jpg"))
    print(f"extracted {len(frames)} frames")

    # Per-frame stats + burn timestamp; collect thumbnails for contact sheets.
    try:
        font = ImageFont.truetype("fonts/SpecialElite-Regular.ttf", 20)
    except Exception:
        font = ImageFont.load_default()
    stats, thumbs = [], []
    prev_hist = None
    for i, fn in enumerate(frames):
        sec = i * interval
        p = os.path.join(fdir, fn)
        im = cv2.imread(p)
        hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)
        bright = float(hsv[:, :, 2].mean())
        sat = float(hsv[:, :, 1].mean())
        hist = cv2.calcHist([hsv], [0, 1], None, [12, 8], [0, 180, 0, 256])
        cv2.normalize(hist, hist)
        cut = float(cv2.compareHist(prev_hist, hist, cv2.HISTCMP_BHATTACHARYYA)) if prev_hist is not None else 0.0
        prev_hist = hist
        # dominant color (BGR mean) as a hex swatch
        b, g, r = [int(x) for x in im.reshape(-1, 3).mean(0)]
        stats.append({"i": i, "t": fmt_ts(sec), "sec": sec, "brightness": round(bright, 1),
                      "saturation": round(sat, 1), "mean_rgb": [r, g, b], "scene_change": round(cut, 3)})
        # burn timestamp on a copy for the contact sheet
        pil = Image.open(p).convert("RGB")
        d = ImageDraw.Draw(pil)
        d.rectangle((0, 0, 96, 26), fill=(0, 0, 0))
        d.text((6, 3), fmt_ts(sec), fill=(255, 220, 0), font=font)
        thumbs.append(pil)

    # Contact sheets: 5 cols x 5 rows = 25 frames per sheet.
    cols, rows = 5, 5
    tw, th = thumbs[0].size
    pad = 4
    per = cols * rows
    nsheets = (len(thumbs) + per - 1) // per
    for s in range(nsheets):
        sheet = Image.new("RGB", (cols * (tw + pad) + pad, rows * (th + pad) + pad), (18, 18, 18))
        for k in range(per):
            idx = s * per + k
            if idx >= len(thumbs):
                break
            x = pad + (k % cols) * (tw + pad)
            y = pad + (k // cols) * (th + pad)
            sheet.paste(thumbs[idx], (x, y))
        sheet.save(os.path.join(sdir, f"sheet_{s+1:02d}.jpg"), quality=88)
    json.dump({"video": video, "duration": dur, "interval": interval,
               "frame_count": len(frames), "sheets": nsheets, "frames": stats},
              open(os.path.join(out, "stats.json"), "w"), indent=1)
    print(f"contact sheets: {nsheets} -> {sdir}")
    print(f"stats: {os.path.join(out, 'stats.json')}")
    # quick pacing summary
    cuts = [f["t"] for f in stats if f["scene_change"] > 0.45]
    print(f"strong scene changes (>0.45) at: {', '.join(cuts[:40])}")
    avg_b = sum(f["brightness"] for f in stats) / max(1, len(stats))
    avg_s = sum(f["saturation"] for f in stats) / max(1, len(stats))
    print(f"avg brightness={avg_b:.0f}/255  avg saturation={avg_s:.0f}/255  (low sat = desaturated/graded look)")

    # markdown summary for the GitHub job summary / owner review
    md = [
        "## Reference frame analysis",
        f"- Source: `{os.path.basename(video)}`",
        f"- Duration: **{dur:.0f}s** ({fmt_ts(dur)})",
        f"- Capture interval: every **{interval:g}s**",
        f"- Frames captured: **{len(frames)}**",
        f"- Contact sheets: **{nsheets}** (5×5, timestamp burned on each frame)",
        f"- Avg brightness: **{avg_b:.0f}/255** · avg saturation: **{avg_s:.0f}/255** "
        f"({'desaturated / graded look' if avg_s < 90 else 'fairly saturated'})",
        f"- Strong scene changes (>0.45): **{len(cuts)}** "
        f"(≈ one cut every {dur/max(1,len(cuts)):.1f}s)" if cuts else "- Strong scene changes: 0",
        "",
        "Download the **reference-frames** artifact for the contact sheets + timestamped frames.",
    ]
    open(os.path.join(out, "summary.md"), "w").write("\n".join(md) + "\n")


if __name__ == "__main__":
    main()
