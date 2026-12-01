"""Offline smoke test for the V21 CASE-BOARD pipeline (no network, no YouTube).

Run:  .venv/bin/python tools/test_case_board.py
Checks: adaptive 10–50 ladder, duplicate protection, runtime cap/floor, 19:00 ET DST
slots, 10–15s beat cadence, entity understanding, and renders a real chapter +
cold open + book ad with QA strips.
"""
import json
import os
import subprocess
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
import cv2
import imageio_ffmpeg

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
OUT = "/tmp/case_board_test"
os.makedirs(OUT, exist_ok=True)
# Fresh episode registry each test run (production gets a fresh work dir per Actions run).
import glob as _glob
for _f in _glob.glob(os.path.join(OUT, "director_used_*.json")):
    os.remove(_f)

# ---------------------------------------------------------------- unit checks
from longform_v20 import (
    compute_adaptive_chapters, _already_covered, _apply_runtime_cap,
    _topup_script_to_floor, _estimate_runtime_sec, RUNTIME_MAX_SEC,
)
from uploader_v15 import pick_fixed_et_publish_at
from segment_director_v21 import cut_beats, extract_entities, plan_chapter_beats

def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        raise SystemExit(f"FAILED: {name}")

thin = [("Intro", "x" * 3000)]
mid = [("S%d" % i, "x" * 2500) for i in range(6)]
deep = [("S%d" % i, "x" * 4200) for i in range(12)]
check("ladder thin->5ch (~11-13min)", compute_adaptive_chapters(thin) == 5)
check("ladder mid->8..11ch", 8 <= compute_adaptive_chapters(mid) <= 11)
check("ladder deep->19ch (~50min)", compute_adaptive_chapters(deep) == 19)
check("forced clamp max 19", compute_adaptive_chapters(thin, forced_chapters=40) == 19)
check("forced clamp min 5", compute_adaptive_chapters(deep, forced_chapters=3) == 5)

hist = [{"id": "doc:attack_on_pearl_harbor", "title": "Minute by Minute (1941)"}]
check("dedupe exact slug", _already_covered("Attack on Pearl Harbor", hist))
check("dedupe fuzzy variant", _already_covered("Pearl Harbor", hist))
check("dedupe allows new topic", not _already_covered("Cuban Missile Crisis", hist))

results = {i: (f"ch{i}.mp4", 160.0, f"Ch {i}") for i in range(19)}  # 19*160=50.6min + extras
kept, capped = _apply_runtime_cap(results, 19, 40.0, RUNTIME_MAX_SEC)
check("50-min cap engages", capped and 0 in kept and 18 in kept)
check("50-min cap fits", 40.0 + sum(results[k][1] for k in kept) <= RUNTIME_MAX_SEC)
kept2, capped2 = _apply_runtime_cap({i: (f"c{i}", 100.0, "") for i in range(8)}, 8, 40.0)
check("no cap under 50", not capped2 and len(kept2) == 8)

ds = {"sections": [("H", " ".join(
    f"The verified record number {i} confirms a decisive turning point inside the documented operation." for i in range(80)))],
      "chapters": [{"narration": "word " * 200} for _ in range(5)]}
script = {"chapters": ds["chapters"]}
before = _estimate_runtime_sec(script["chapters"])
_topup_script_to_floor(script, ds)
check("10-min floor top-up", _estimate_runtime_sec(script["chapters"]) >= 630 >= before)

# 19:00 ET across DST: summer=23:00Z, winter=00:00Z next day.
s = pick_fixed_et_publish_at(now_utc=datetime(2026, 7, 1, 12, 0, tzinfo=timezone.utc))
w = pick_fixed_et_publish_at(now_utc=datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc))
check("ET summer slot 23:00Z", s == "2026-07-01T23:00:00Z")
check("ET winter slot 00:00Z+1d", w == "2026-12-02T00:00:00Z")
late = pick_fixed_et_publish_at(now_utc=datetime(2026, 12, 1, 23, 30, tzinfo=timezone.utc))
check("late render rolls to next day", late == "2026-12-02T00:00:00Z")

# ---------------------------------------------------------------- beat director
NARR = (
    "At 9:00 a.m. on October 16, 1962, President John Kennedy sat in the White House "
    "and studied a secret photograph that could end the world. A U-2 spy plane had "
    "photographed Soviet missile launchers under construction near Havana, Cuba. "
    "Nikita Khrushchev had moved nuclear warheads ninety miles from Florida, and the "
    "Pentagon demanded an immediate strike. Kennedy read the intelligence report twice, "
    "then wrote a careful letter instead. In Washington, the CIA counted forty-two "
    "thousand Soviet troops on the island. A single submarine, B-59, nearly fired its "
    "nuclear torpedo in the Atlantic. The famous blockade began on October 22, 1962, "
    "and for thirteen days the whole planet waited. Inside the Kremlin, Khrushchev "
    "weighed a telegram that offered a way out. By October 28, the missiles were "
    "crated and shipped home, and a secret deal removed American missiles from Turkey."
)
toks = NARR.split()
words, t = [], 0.0
for tk in toks:
    d = 0.34 + (0.22 if tk[-1] in ".,;" else 0.0)
    words.append({"w": tk, "s": t, "e": t + d * 0.92})
    t += d
voice_dur = t
speech_off = 2.0
total_dur = round(round((speech_off + voice_dur + 1.2) * 24) / 24.0, 4)

ev = {
    "wiki_title": "Cuban Missile Crisis", "year": 1962, "location": "WASHINGTON & HAVANA",
    "case_no": 43, "display_date": "OCT 1962",
    "images": [], "map_local": {"path": os.path.join(OUT, "map_local.png"), "px": 700, "py": 500},
}
beats = cut_beats(words, speech_off, voice_dur, total_dur)
spans = [b["end"] - b["start"] for b in beats]
check("beats exist (>=4)", len(beats) >= 4)
check("beat cadence 10-15s", all(9.5 <= s <= 17.5 for s in spans))
import re as _re
ents = []
for sent in _re.split(r"(?<=[.!?])\s+", NARR):  # production extracts per 10–15s beat, not whole script
    ents.extend(extract_entities(sent, ev))
types = {e["type"] for e in ents}
check("understands PERSON", any(e["type"] == "PERSON" and "Kennedy" in e["label"] for e in ents))
check("understands PLACE", "PLACE" in types)
check("understands WEAPON", "WEAPON" in types)
check("understands DOCUMENT", "DOCUMENT" in types)
check("understands DATE", "DATE" in types)
check("understands ORG", "ORGANIZATION" in types)
print("  entities:", [(e["type"], e["label"]) for e in ents[:10]])

# ---------------------------------------------------------------- synthetic assets
img_dir = os.path.join(OUT, "images")
os.makedirs(img_dir, exist_ok=True)
rng = np.random.default_rng(7)
manifest = {}
names = [
    "John_F_Kennedy_president_portrait_1961.jpg",
    "Nikita_Khrushchev_1962_portrait.jpg",
    "U-2_aerial_photograph_missile_site_Cuba_1962.jpg",
    "Havana_Cuba_street_1960.jpg",
    "Pentagon_building_aerial_Washington.jpg",
    "Soviet_submarine_B-59_navy.jpg",
    "Kennedy_letter_document_1962.jpg",
    "White_House_cabinet_room_1962.jpg",
]
photos = []
for i, nm in enumerate(names):
    im = np.full((720, 1080, 3), 60 + i * 12, np.uint8)
    im[:, :, 0] += 30
    noise = rng.normal(0, 14, im.shape)
    im = np.clip(im.astype(np.float32) + noise, 0, 255).astype(np.uint8)
    cv2.circle(im, (300 + i * 60, 360), 150, (int(90 + i * 15), 80, 60), -1)
    cv2.rectangle(im, (100, 500), (900, 640), (40, 45, 55), -1)
    p = os.path.join(img_dir, f"arch_{i+1:02d}.jpg")
    cv2.imwrite(p, im)
    photos.append(p)
    manifest[os.path.abspath(p)] = "https://upload.wikimedia.org/wikipedia/commons/" + nm
json.dump(manifest, open(os.path.join(img_dir, "images_manifest.json"), "w"), indent=1)
ev["images"] = photos

map_img = np.full((1000, 1400, 3), (38, 30, 22), np.uint8)
cv2.circle(map_img, (700, 500), 260, (60, 70, 40), -1)
cv2.imwrite(ev["map_local"]["path"], map_img)

clip_path = os.path.join(OUT, "clip_archive.mp4")
subprocess.run([FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i",
                "testsrc2=size=1280x720:rate=24:duration=9", "-c:v", "libx264",
                "-preset", "ultrafast", "-pix_fmt", "yuv420p", clip_path], check=True)
clips = [{"path": clip_path, "source": "internet_archive", "tag": "Soviet missile launcher convoy Cuba 1962 naval quarantine",
          "source_url": "https://archive.org/details/cuban_missile_crisis_1962", "is_archival": True, "exact_story": True,
          "source_start_sec": 12.0}]

os.environ["DIRECTOR_FETCH"] = "0"  # offline test
beats, sfx = plan_chapter_beats(words, speech_off, voice_dur, total_dur, ev, photos, clips,
                                work_dir=os.path.join(OUT, "ch_01"), chapter_idx=0, allow_fetch=False, seed=1962)
check("every beat has a visual", all(b["kind"] in ("video", "photo", "map", "card") for b in beats))
check("semantic matches beat random", sum(1 for b in beats if b["score"] >= 2.0) >= max(1, len(beats) - 2))
print("  beat kinds:", [(round(b["start"], 1), round(b["end"], 1), b["kind"], b["entity"]["type"], b["entity"]["label"]) for b in beats])

# ---------------------------------------------------------------- audio + render
voice_mp3 = os.path.join(OUT, "voice.mp3")
subprocess.run([FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i",
                f"anullsrc=r=44100:cl=mono", "-t", f"{voice_dur:.2f}", "-c:a", "libmp3lame", voice_mp3], check=True)
from voice_engine_v15 import mix_cinema_audio_v15
audio_m4a = os.path.join(OUT, "audio.m4a")
tot_d = round(round((speech_off + voice_dur + 1.2) * 24) / 24.0, 4)
mix_cinema_audio_v15(voice_mp3, tot_d, speech_off, audio_m4a, seed=1962, sfx_plan=sfx)

from case_board_renderer import render_case_board_chapter, render_case_board_cold_open, render_case_board_book_ad
script_ch = {"chapter_title": "The Photograph That Could End the World", "narration": NARR}
ch_mp4 = os.path.join(OUT, "chapter_test.mp4")
dur = render_case_board_chapter(ev, script_ch, voice_dur, words, audio_m4a, ch_mp4, beats=beats,
                                video_clips=clips, show_outro=False, show_midroll_ad=True,
                                qa_out=os.path.join(OUT, "chapter_qa.jpg"), speech_off=speech_off)
check("chapter rendered", os.path.exists(ch_mp4) and abs(dur - tot_d) < 0.1)

def fake_synth(text, out_mp3, voice=None, rate=None, pitch=None):
    wd = max(2.0, len(text.split()) / 2.6)
    subprocess.run([FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
                    "-t", f"{wd:.2f}", "-c:a", "libmp3lame", out_mp3], check=True)
    return wd, []

doc_script = {"video_title": "The 13 Days Humanity Nearly Ended in Nuclear Fire",
              "thumb_teaser": "BURIED IN VAULTS FOR 40 YEARS",
              "chapters": [{"hook_teaser": "At nine a.m., a photograph landed on the president's desk that could end the world."}]}
co_mp4, co_dur, co_txt = render_case_board_cold_open(ev, doc_script, {"mode": "daily_archive"},
                                                   os.path.join(OUT, "cold_open"), fake_synth, mix_cinema_audio_v15)
check("cold open rendered", os.path.exists(co_mp4) and co_dur > 4)

ad_mp3 = os.path.join(OUT, "ad_voice.mp3")
fake_synth("Enjoying this investigation? Both official collector's books are available now on Amazon. "
           "Grab them using the links in the description below. Now, back to the story.", ad_mp3)
ad_dur = render_case_board_book_ad("daily_archive", "HISTORY UNSEALED", ad_mp3, 9.0,
                                   os.path.join(OUT, "book_ad.mp4"), os.path.join(OUT, "book_ad"), mix_cinema_audio_v15)
check("book ad rendered", os.path.exists(os.path.join(OUT, "book_ad.mp4")) and ad_dur >= 8.5)

# ---------------------------------------------------------------- episode no-repeat + second shot
# Owner rule: LOTS of different photos, the SAME image never repeats across the whole film,
# even while the narration stays on one subject. Simulate 3 parallel-style chapters sharing
# one episode registry and prove every real photo/clip is claimed exactly once.
ep_dir = os.path.join(OUT, "episode")
os.makedirs(ep_dir, exist_ok=True)
reg = os.path.join(ep_dir, "director_used_doc_cuban_missile_crisis.json")
if os.path.exists(reg):
    os.remove(reg)
ep_img_dir = os.path.join(ep_dir, "images")
os.makedirs(ep_img_dir, exist_ok=True)
ep_manifest = {}
ep_photos = []
for i in range(22):
    im = np.full((720, 1080, 3), 50 + (i * 7) % 150, np.uint8)
    cv2.circle(im, (200 + (i * 37) % 700, 360), 120, (int(60 + i * 5), 90, 70), -1)
    p = os.path.join(ep_img_dir, f"arch_{i+1:02d}.jpg")
    cv2.imwrite(p, im)
    ep_photos.append(p)
    ep_manifest[os.path.abspath(p)] = f"https://upload.wikimedia.org/wikipedia/commons/Cuban_missile_crisis_detail_{i+1:02d}_1962.jpg"
json.dump(ep_manifest, open(os.path.join(ep_img_dir, "images_manifest.json"), "w"), indent=1)
ep_ev = dict(ev)
ep_ev["id"] = "doc:cuban_missile_crisis"
ep_ev["images"] = ep_photos
ep_clips = [dict(clips[0], path=clip_path, tag=f"Soviet missile convoy Cuba detail {k} 1962") for k in range(2)]

all_real_paths = []
per_chapter_paths = []
shot2_count = 0
for ci in range(3):
    cdir = os.path.join(ep_dir, f"ch_{ci+1:02d}")
    bts, _ = plan_chapter_beats(words, speech_off, voice_dur, total_dur, ep_ev, ep_photos, ep_clips,
                                work_dir=cdir, chapter_idx=ci, allow_fetch=False, seed=1962)
    ch_paths = []
    for b in bts:
        if b.get("path") and b["kind"] in ("photo", "video"):
            ch_paths.append(b["path"]); all_real_paths.append(b["path"])
        s2 = b.get("shot2")
        if s2 and s2.get("path"):
            ch_paths.append(s2["path"]); all_real_paths.append(s2["path"]); shot2_count += 1
    per_chapter_paths.append(ch_paths)

check("no photo/clip repeats across the WHOLE episode", len(all_real_paths) == len(set(all_real_paths)))
check("no photo repeats WITHIN any chapter", all(len(c) == len(set(c)) for c in per_chapter_paths))
check("mid-beat second shots present (variety on one subject)", shot2_count >= 1)
check("registry recorded the claims", os.path.exists(reg) and len(json.load(open(reg))["paths"]) == len(set(all_real_paths)))
print(f"  episode: {len(all_real_paths)} distinct real visuals across 3 chapters, {shot2_count} mid-beat swaps, 0 repeats")

print("\nALL CHECKS PASSED ✔")
print("QA strip:", os.path.join(OUT, "chapter_qa.jpg"))
