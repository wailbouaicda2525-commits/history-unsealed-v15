"""Render a ~2-minute OFFLINE demo of the V21 case-board + variety engine.

Run:  .venv/bin/python tools/make_demo_video.py
Output: /tmp/case_board_demo/demo_2min.mp4  (placeholder plates + score/SFX + captions;
production builds use real archival photos and real narration via GitHub Actions).

Purpose: show the owner rule in action for two full minutes — many DIFFERENT photos,
mid-beat swaps on the same subject, and zero repeats anywhere in the film.
"""
import glob
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
import cv2
import imageio_ffmpeg

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
OUT = "/tmp/case_board_demo"
os.makedirs(OUT, exist_ok=True)
for f in glob.glob(os.path.join(OUT, "director_used_*.json")):
    os.remove(f)

# ~355 words -> ~120s of narration timing (0.34s/word + punctuation pauses).
NARR = (
    "At nine a.m. on October sixteenth, nineteen sixty-two, President John Kennedy sat inside the White House "
    "and studied a secret photograph. The single image on his desk, taken that morning, could end the world. "
    "Hours earlier, a U-2 spy plane had crossed eighty thousand feet above Cuba. Its cameras caught Soviet "
    "missile launchers under construction near San Cristobal, hidden beneath palm trees and camouflage nets. "
    "Ninety miles from Florida, the streets of Havana carried on as if nothing had changed at all. But American "
    "analysts now counted forty-two thousand Soviet troops already stationed on the island. "
    "In Moscow, Nikita Khrushchev had gambled everything he had. He believed nuclear warheads placed so close to "
    "Washington would finally balance the missiles America had aimed at the Soviet Union from Europe. "
    "The Pentagon demanded an immediate air strike without delay. Generals argued that the missile launchers "
    "must be destroyed before they could fire, even if the attack killed Soviet engineers and Cuban civilians. "
    "Kennedy refused to decide alone that night. Inside the cabinet room, the ExComm committee debated until "
    "dawn, while the President read the CIA intelligence report twice and wrote a careful letter instead. "
    "Deep in the Atlantic, a single Soviet submarine, B-59, nearly fired its nuclear torpedo at the fleet. Only "
    "the calm refusal of officer Vasili Arkhipov stopped the launch, and perhaps saved the entire planet. "
    "On October twenty-second, Kennedy announced a naval quarantine of Cuba. American destroyers formed a steel "
    "line across the ocean, and for thirteen days the world waited while Soviet ships sailed toward them. "
    "At the United Nations, Adlai Stevenson confronted the Soviet ambassador with enlarged photographs of the "
    "missile sites. The evidence was undeniable, and the Security Council watched the superpowers collide. "
    "Finally a telegram from Khrushchev offered a way out of the crisis. The missiles were crated and shipped "
    "home, while a secret deal quietly removed American Jupiter missiles from Turkey. The thirteen days were over."
)
toks = NARR.split()
words, t = [], 0.0
for tk in toks:
    d = 0.34 + (0.22 if tk[-1] in ".,;" else 0.0)
    words.append({"w": tk, "s": t, "e": t + d * 0.92})
    t += d
voice_dur = t
speech_off = 2.0
OUTRO_LEN = 4.2  # demo ends with the subscribe outro card (audio must cover it, like production)
total_dur = round(round((speech_off + voice_dur + OUTRO_LEN + 0.35) * 24) / 24.0, 4)
print(f"narration {len(toks)} words -> voice {voice_dur:.1f}s, total {total_dur:.1f}s")

# 18 distinct placeholder plates, each with a burned caption so swaps are unmistakable.
PLATES = [
    ("John_F_Kennedy_president_portrait_1961.jpg",        "KENNEDY - PORTRAIT 1961",      (70, 60, 90)),
    ("John_F_Kennedy_oval_office_address_1962.jpg",       "KENNEDY - OVAL OFFICE",        (60, 75, 105)),
    ("U-2_spy_plane_aerial_recon_photograph_1962.jpg",    "U-2 RECON PHOTO",              (95, 95, 95)),
    ("Soviet_missile_site_San_Cristobal_Cuba_1962.jpg",   "SAN CRISTOBAL MISSILE SITE",   (75, 90, 70)),
    ("Havana_Cuba_street_scene_1960.jpg",                 "HAVANA STREETS 1960",          (55, 85, 120)),
    ("Soviet_troops_Cuba_island_1962.jpg",                "SOVIET TROOPS ON CUBA",        (65, 80, 85)),
    ("Nikita_Khrushchev_portrait_1962.jpg",               "KHRUSHCHEV - PORTRAIT",        (85, 65, 75)),
    ("Nikita_Khrushchev_kremlin_meeting_1962.jpg",        "KHRUSHCHEV - KREMLIN",         (95, 70, 60)),
    ("Pentagon_building_aerial_Washington_1962.jpg",      "THE PENTAGON",                 (80, 85, 90)),
    ("Soviet_missile_launchers_Cuba_1962.jpg",            "MISSILE LAUNCHERS",            (60, 70, 95)),
    ("ExComm_meeting_White_House_cabinet_room_1962.jpg",  "EXCOMM MEETING",               (75, 80, 110)),
    ("CIA_intelligence_report_document_1962.jpg",         "CIA INTELLIGENCE REPORT",      (100, 95, 80)),
    ("Soviet_submarine_B-59_Atlantic_1962.jpg",           "SUBMARINE B-59",               (90, 75, 55)),
    ("Vasili_Arkhipov_soviet_naval_officer_1962.jpg",     "VASILI ARKHIPOV",              (70, 60, 80)),
    ("US_Navy_destroyer_quarantine_line_Atlantic_1962.jpg", "QUARANTINE LINE",            (95, 85, 65)),
    ("Adlai_Stevenson_United_Nations_Security_Council_1962.jpg", "UN SECURITY COUNCIL",   (85, 90, 100)),
    ("Khrushchev_telegram_letter_document_1962.jpg",      "THE TELEGRAM",                 (105, 100, 85)),
    ("Jupiter_missiles_Turkey_secret_deal_1962.jpg",      "JUPITER MISSILES - TURKEY",    (75, 85, 95)),
]
img_dir = os.path.join(OUT, "images")
os.makedirs(img_dir, exist_ok=True)
rng = np.random.default_rng(43)
manifest, photos = {}, []
for i, (nm, cap, base) in enumerate(PLATES):
    im = np.full((720, 1080, 3), base, np.uint8)
    im = np.clip(im.astype(np.float32) + rng.normal(0, 12, im.shape), 0, 255).astype(np.uint8)
    # distinct composition per plate
    cx, cy = 250 + (i * 97) % 600, 220 + (i * 53) % 260
    cv2.circle(im, (cx, cy), 130 + (i % 4) * 25, (int(base[0] * 1.5) % 255, int(base[1] * 1.4) % 255, int(base[2] * 1.3) % 255), -1)
    cv2.rectangle(im, (80, 480 + (i % 3) * 20), (1000, 600), (35, 38, 45), -1)
    if i % 2:
        cv2.line(im, (0, 100 + i * 15), (1080, 400 + i * 10), (200, 200, 200), 3)
    cv2.rectangle(im, (60, 640), (1020, 700), (15, 15, 15), -1)
    cv2.putText(im, cap, (75, 682), cv2.FONT_HERSHEY_SIMPLEX, 0.85, (235, 235, 235), 2, cv2.LINE_AA)
    p = os.path.join(img_dir, f"arch_{i+1:02d}.jpg")
    cv2.imwrite(p, im)
    photos.append(p)
    manifest[os.path.abspath(p)] = "https://upload.wikimedia.org/wikipedia/commons/" + nm
json.dump(manifest, open(os.path.join(img_dir, "images_manifest.json"), "w"), indent=1)

map_img = np.full((1000, 1400, 3), (38, 30, 22), np.uint8)
cv2.circle(map_img, (700, 500), 260, (60, 70, 40), -1)
cv2.circle(map_img, (420, 300), 90, (50, 60, 55), -1)
map_path = os.path.join(OUT, "map_local.png")
cv2.imwrite(map_path, map_img)

ev = {
    "id": "doc:cuban_missile_crisis",
    "wiki_title": "Cuban Missile Crisis", "year": 1962, "location": "WASHINGTON & HAVANA",
    "case_no": 43, "display_date": "OCT 1962",
    "images": photos, "map_local": {"path": map_path, "px": 700, "py": 500},
}

os.environ["DIRECTOR_FETCH"] = "0"  # offline demo
from segment_director_v21 import plan_chapter_beats
beats, sfx = plan_chapter_beats(words, speech_off, voice_dur, total_dur, ev, photos, [],
                                work_dir=os.path.join(OUT, "ch_01"), chapter_idx=0,
                                allow_fetch=False, seed=1962)

# audio: cinematic score + beat-locked SFX (narration track silent in offline demo)
voice_mp3 = os.path.join(OUT, "voice.mp3")
subprocess.run([FFMPEG, "-y", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
                "-t", f"{voice_dur:.2f}", "-c:a", "libmp3lame", voice_mp3], check=True)
from voice_engine_v15 import mix_cinema_audio_v15
audio_m4a = os.path.join(OUT, "audio.m4a")
mix_cinema_audio_v15(voice_mp3, total_dur, speech_off, audio_m4a, seed=1962, sfx_plan=sfx)

from case_board_renderer import render_case_board_chapter
script_ch = {"chapter_title": "The Photograph That Could End the World", "narration": NARR}
out_mp4 = os.path.join(OUT, "demo_2min.mp4")
dur = render_case_board_chapter(ev, script_ch, voice_dur, words, audio_m4a, out_mp4, beats=beats,
                                video_clips=[], show_outro=True, show_midroll_ad=True,
                                qa_out=os.path.join(OUT, "demo_qa.jpg"), speech_off=speech_off)

used = []
for b in beats:
    if b.get("path"):
        used.append(b["path"])
    if b.get("shot2") and b["shot2"].get("path"):
        used.append(b["shot2"]["path"])
print(f"\nDEMO OK: {out_mp4} ({dur:.1f}s)")
print(f"beats={len(beats)}  distinct visuals={len(set(used))}  repeats={len(used) - len(set(used))}")
for b in beats:
    s2 = b.get("shot2")
    print(f"  {b['start']:6.1f}-{b['end']:6.1f} {b['kind']:5s} {b['entity']['label'][:30]:30s}"
          + (f"  +swap@{(b['start']+b['end'])/2:.1f}" if s2 else ""))
