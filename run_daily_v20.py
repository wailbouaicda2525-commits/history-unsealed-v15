"""
run_daily_v20.py — 100% Autonomous V20 CINEMA BEAST Daily 9:16 Short Factory
Upgrades V15 -> V20:
  - Live 2026 Groq Showrunner (qwen/qwen3.8-27b + openai/gpt-oss-120b)
  - 4-Source Real Moving Video Scout (Pixabay HD/4K + Internet Archive NARA/Prelinger + Wikimedia + NASA)
  - Explosive 3-Second Real-Video Cold Open Hook
  - Dual Real-Video Split-Screen + Johnny Harris Live-Highlighted Dossier + 3D Book Collector's Promo Outro!
"""
import os
import json
import argparse
from datetime import datetime, timezone

from scout_v15 import scout_event
from scriptwriter_v20 import write_script_v20
from video_scout_v20 import scout_real_videos_v20
from voice_engine_v15 import synthesize_voice_v15, mix_cinema_audio_v15
from renderer_v20_cinema import render_v20_cinema, pick_best_thumb_photos, generate_v21_shorts_thumbnail
from uploader_v15 import upload_video_to_youtube, send_telegram
from platform_specs import PUBLISH_PLATFORMS, POSTER_PLATFORMS, spec, clamp_duration
from shorts_delivery import build_platform_masters, build_platform_posters, verify_delivery
from poster_ai import subject_path


def main():
    cfg = json.load(open("channel_config.json", encoding="utf-8"))
    # OWNER POLICY (2026-12-01): LONG-FORM CANCELLED — SHORTS ONLY, on YouTube Shorts AND
    # Facebook Reels, each delivered at its own official dimensions (platform_specs.py).
    # The Shorts factory is the DEFAULT path now; it only stops if the owner turns it off.
    if not cfg.get("youtube_policy", {}).get("shorts_only", True):
        print("[SHORTS DISABLED] youtube_policy.shorts_only is false in channel_config.json. "
              "Nothing to publish.", flush=True)
        return
    ap = argparse.ArgumentParser()
    ap.add_argument("--month", type=int, default=0)
    ap.add_argument("--day", type=int, default=0)
    ap.add_argument("--topic", default="", help="Optional topic override")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--out-mp4", default="/tmp/v20_daily_work/daily_short_v20.mp4")
    ap.add_argument("--qa-out", default="/tmp/v20_daily_work/daily_short_v20_qa.jpg")
    args = ap.parse_args()

    dry = args.dry_run or (os.environ.get("DRY_RUN", "false").lower() == "true")
    privacy = os.environ.get("PRIVACY_STATUS", "public").strip() or "public"

    # ONE VIDEO PER 4-HOUR SLOT. The GitHub cron is primary; the owner's external API cron
    # (GH_DISPATCH_PAT) is a backup that can land in the same window. Whoever gets there
    # first publishes, the other exits cleanly — never two videos in one slot.
    from publish_slot_lock import guard as slot_guard, record_publish
    if slot_guard(dry_run=dry):
        return
    work_dir = os.path.dirname(os.path.abspath(args.out_mp4))
    os.makedirs(work_dir, exist_ok=True)

    now = datetime.now(timezone.utc)
    month = args.month or now.month
    day = args.day or now.day

    print(f"=== {cfg['channel_name']} [V20 CINEMA BEAST] — {month:02d}/{day:02d} (mode={cfg['mode']}, dry_run={dry}) ===")
    ev = scout_event(
        mode=cfg["mode"], month=month, day=day,
        topic_override=args.topic or None,
        history_path="state/history_log.json",
        work_dir=work_dir, channel_name=cfg["channel_name"],
    )
    script = write_script_v20(ev)

    # 🔥 V20: Scout 5 VERIFIED REAL MOVING VIDEO CLIPS (Internet Archive + Wikimedia/NASA + Pixabay HD/4K!)
    video_clips = scout_real_videos_v20(ev, script, work_dir=work_dir, vertical=True, target_clips=5, dur_sec=7.5)

    # ENGLISH-ONLY: the spoken track must be an English voice reading English text.
    from english_only import assert_english, assert_english_voice
    assert_english(script["narration"], "narration")
    # VOICE ROTATION (20 free voices, random per video, zero decalage via WordBoundary)
    try:
        from voice_rotation import pick_voice_for_event
        vr_cfg = cfg.get("voice_rotation", {})
        if vr_cfg.get("enabled", True):
            chosen_voice = pick_voice_for_event(ev)
        else:
            chosen_voice = cfg["voice"]
    except Exception:
        chosen_voice = cfg["voice"]
    assert_english_voice(chosen_voice)
    print(f"[VOICE ROTATION] {chosen_voice} (pool=20, random, no repeat)", flush=True)
    try:
        from montage_rotation import _load_last as _last_montage
        _mm = _last_montage()
        if _mm:
            print(f"[MONTAGE ROTATION] queued for next render: {_mm} will be replaced by fresh random pick", flush=True)
    except Exception:
        pass

    voice_mp3 = os.path.join(work_dir, "voice_v20.mp3")
    audio_m4a = os.path.join(work_dir, "audio_v20.m4a")
    voice_dur, words = synthesize_voice_v15(
        script["narration"], voice_mp3,
        voice=chosen_voice, rate=cfg.get("voice_rate", "+4%"), pitch=cfg.get("voice_pitch", "-2Hz"),
    )

    speech_off = 0.45
    # Runtime is bounded by the TIGHTEST official ceiling among the publish platforms
    # (Facebook Reels 90 s vs YouTube Shorts 180 s), so one master is legal everywhere.
    ceiling = min(spec(p).max_seconds for p in PUBLISH_PLATFORMS)
    total_dur = min(ceiling - 1.0, round(speech_off + voice_dur + 4.55, 2))
    b = [0.0, 0.22, 0.44, 0.64, 0.82, 1.0]
    sfx_plan = [
        (0.10, "braaam", 0.46, 0.50),
        (total_dur * 0.10, "dive", 0.34, 0.50),
        (total_dur * 0.16, "sonar", 0.30, 0.56),
        (total_dur * b[1] - 0.18, "whoosh", 0.36, 0.50),
        (total_dur * (b[1] + 0.095), "shutter", 0.38, 0.52),
        (total_dur * (b[1] + 0.15), "stamp", 0.44, 0.58),
        (total_dur * b[2] - 0.18, "whoosh", 0.36, 0.50),
        (total_dur * (b[2] + 0.05), "paper", 0.34, 0.46),
        (total_dur * (b[2] + 0.11), "paper", 0.28, 0.54),
        (total_dur * b[3] - 0.18, "whoosh", 0.36, 0.50),
        (total_dur * (b[3] + 0.085), "glitch", 0.34, 0.50),
        (total_dur * b[4] - 0.18, "whoosh", 0.36, 0.50),
        (total_dur * b[4] + 0.08, "braaam", 0.36, 0.50),
        (max(1.0, total_dur - 4.2), "shutter", 0.36, 0.50),
    ]
    env30, spec30 = mix_cinema_audio_v15(
        voice_mp3, total_dur, speech_off, audio_m4a,
        seed=ev["year"] * 17 + ev["day"], sfx_plan=sfx_plan,
    )

    render_v20_cinema(
        ev, script, voice_dur, words, audio_m4a, env30, spec30,
        args.out_mp4, video_clips=video_clips, vertical=True, qa_out=args.qa_out,
        # OWNER 2026-12-02: the book commercial is YouTube-ONLY, so the shared master
        # carries no book ad at all. Facebook Reels = pure story. YouTube gets the
        # dedicated end card from book_promo_youtube.py after the masters are built.
        show_outro=False, show_midroll_ad=False,
    )

    # 🎨 CONTINUOUS-VALUE POSTER ENGINE (+ AI hero subject) — one poster per official
    # platform size. No templates: structure, name position, alignment, stripe, hue,
    # zoom, frame, letter size and decorations are all drawn from continuous ranges.
    t_hero, _t_sec = pick_best_thumb_photos(ev.get("images", []))
    hero_subject = subject_path(
        script["title"], work_dir, era=str(ev.get("year", "")), location=ev.get("location", ""),
        archival_photo=t_hero, use_ai=cfg.get("poster_engine", {}).get("ai_subject", True),
    )
    posters = build_platform_posters(
        script.get("thumb_white") or script["title"],
        kicker=script.get("thumb_pill") or str(ev["year"]),
        subject=hero_subject, work_dir=work_dir,
        seed=ev["year"] * 1000 + ev["day"] * 31 + now.day,
        platforms=POSTER_PLATFORMS,
    )

    # 📐 PER-PLATFORM VIDEO MASTERS — official resolution, fps, codec and duration ceiling.
    masters = build_platform_masters(args.out_mp4, work_dir, platforms=PUBLISH_PLATFORMS)

    # 📚 BOOK COMMERCIAL — YOUTUBE ONLY (owner: "فقط في اليوتوب").
    # A cinematic end card for HISTORY UNSEALED (Amazon B0GYB2WDDW) is CONCATENATED
    # after the YouTube story: real cover in 3-D, "OUT NOW ON AMAZON", the price and
    # the link on screen, narrator CTA. The Facebook master is never touched.
    bp = cfg.get("book_promo", {})
    if "youtube_shorts" in masters and bp.get("enabled", True):
        try:
            from book_promo_youtube import append_to_youtube
            masters["youtube_shorts"] = append_to_youtube(
                masters["youtube_shorts"], work_dir,
                with_voice=bool(bp.get("voiceover", True)),
                voice=chosen_voice)
        except Exception as e:
            print(f"[BOOK PROMO] skipped safely (publish unaffected): {e}", flush=True)

    delivery = verify_delivery(masters, posters)
    json.dump(delivery, open(os.path.join(work_dir, "delivery_report.json"), "w"), indent=2)
    print(f"[DELIVERY] official-spec check: {'PASS' if delivery['ok'] else 'FAIL'}", flush=True)

    yt_title = f"{script['title']} #Shorts"
    if len(yt_title) > 100:
        yt_title = script["title"][:91].rsplit(" ", 1)[0] + " #Shorts"
    from book_promo_youtube import description_block
    yt_desc = (
        f"{description_block()}\n\n"
        f"{cfg['description_footer']}\n\n"
        f"---\n"
        f"{script['title']}\n"
        f"Date: {ev['display_date']} | Location: {ev['location']}\n\n"
        f"{script['narration']}\n\n"
        f"{'Source Archive: ' + ev['wiki_url'] + chr(10) if ev.get('wiki_url') else ''}"
        f"{cfg['hashtags']}"
    )
    tags = list(dict.fromkeys([t.strip() for t in (script.get("tags", []) + ["history", "war history", "military history", "shorts", "documentary"]) if t.strip()]))

    # ENGLISH-ONLY metadata gate, applied before either platform is touched.
    from english_only import assert_english_metadata
    assert_english_metadata(yt_title, yt_desc, tags)
    print("[ENGLISH ONLY] narration, captions, title, description and tags verified: en", flush=True)

    if dry:
        print(f"[DRY RUN] Skipping uploads. Title={yt_title}")
        print(f"[DRY RUN] Real Video Sources: {[c['source'] for c in video_clips]}")
        print(f"[DRY RUN] Masters: {masters}")
        print(f"[DRY RUN] Posters: {posters}")
        print(f"[DRY RUN] Official-spec check: {'PASS' if delivery['ok'] else 'FAIL'} | QA={args.qa_out}")
        # Dry runs still build the full 8-language SEO + subtitle + dub package, so the
        # owner can review every language before anything is published.
        try:
            sd = cfg.get("seo_dubbing", {})
            if sd.get("enabled", True):
                from seo_dubbing_v26 import run_seo_dubbing, package, TARGET_LANGS
                dm = run_seo_dubbing(
                    script, ev, work_dir, masters["youtube_shorts"],
                    english_voice_dur=voice_dur, total_dur=total_dur, words=words,
                    speech_off=speech_off, video_id=None,
                    langs=tuple(sd.get("languages") or TARGET_LANGS),
                    enabled=True, do_dub=bool(sd.get("dubbing_enabled", True)),
                    do_captions=bool(sd.get("subtitles_enabled", True)),
                    mux_mp4=bool(sd.get("mux_full_mp4", False)))
                zp = package(work_dir)
                print(f"[DRY RUN] 8-language package: {zp} | "
                      f"SEO={len(dm.get('seo') or {})} dubs={len(dm.get('dubs') or {})}", flush=True)
        except Exception as e:
            print(f"[DRY RUN] SEO/dubbing skipped safely: {e}", flush=True)
        return

    # ---- YOUTUBE SHORTS (1080x1920, <=180 s, NATIVE 9:16 custom thumbnail) ----
    # Never hand YouTube a 16:9 miniature for a Short: the Shorts shelf centre-crops it
    # and slices the headline. The vertical cover is the correct Shorts thumbnail.
    vid = upload_video_to_youtube(
        masters["youtube_shorts"], yt_title, yt_desc, tags, privacy=privacy,
        thumbnail_path=posters.get("youtube_shorts"),
    )

    # ---- FACEBOOK REELS (1080x1920, <=90 s, native 9:16 cover) ----
    fb_id = None
    if "facebook_reels" in masters:
        try:
            from publisher_facebook_v21 import upload_fb_reel, fb_is_configured
            if fb_is_configured():
                fb_desc = (f"{script['title']}\n{ev['display_date']} • {ev['location']}\n\n"
                           f"{spec('facebook_reels').hashtags}")
                fb_id = upload_fb_reel(masters["facebook_reels"], script["title"], fb_desc,
                                       thumb_path=posters.get("facebook_reels"))
                print(f"[FACEBOOK REELS] published id={fb_id}", flush=True)
            else:
                print("[FACEBOOK REELS] skipped — FB_PAGE_ID / FB_PAGE_ACCESS_TOKEN not set.", flush=True)
        except Exception as e:
            print(f"[FACEBOOK REELS] upload failed (YouTube publish is unaffected): {e}", flush=True)
    # ---- 8-LANGUAGE SEO + SUBTITLES + DUBBING (English stays the original) ----
    # Runs AFTER the English publish so a translation/dub failure can never block it.
    dub_manifest = {}
    try:
        sd = cfg.get("seo_dubbing", {})
        from seo_dubbing_v26 import run_seo_dubbing, package, TARGET_LANGS
        langs = tuple(sd.get("languages") or TARGET_LANGS)
        dub_manifest = run_seo_dubbing(
            script, ev, work_dir, masters["youtube_shorts"],
            english_voice_dur=voice_dur, total_dur=total_dur, words=words,
            speech_off=speech_off, video_id=vid, langs=langs,
            enabled=bool(sd.get("enabled", True)),
            do_dub=bool(sd.get("dubbing_enabled", True)),
            do_captions=bool(sd.get("subtitles_enabled", True)),
            mux_mp4=bool(sd.get("mux_full_mp4", False)),
        )
        zp = package(work_dir)
        if zp:
            dub_manifest["package_zip"] = zp
            print(f"[SEO-DUB] package: {zp}", flush=True)
        json.dump(dub_manifest, open(os.path.join(work_dir, "dub_manifest.json"), "w"),
                  indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"[SEO-DUB] skipped safely (English publish unaffected): {e}", flush=True)

    os.makedirs("state", exist_ok=True)
    hp = "state/history_log.json"
    hist = json.load(open(hp)) if os.path.exists(hp) else []
    hist.append({
        "id": ev["id"],
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "title": script["title"],
        "video_id": vid,
        "facebook_reel_id": fb_id,
        "voice": chosen_voice,
        "montage": (lambda: __import__("json").loads(open("state/last_montage.json").read()).get("name") if __import__("pathlib").Path("state/last_montage.json").exists() else "random")(),
        "platforms": list(masters.keys()),
        "format": "shorts_only",
        "original_language": "en",
        "seo_languages": sorted((dub_manifest.get("seo") or {}).keys()),
        "dubbed_languages": sorted(k for k, v in (dub_manifest.get("dubs") or {}).items() if v.get("ok")),
        "subtitle_languages": sorted((dub_manifest.get("subtitles") or {}).keys()),
    })
    json.dump(hist[-5000:], open(hp, "w"), indent=2)
    slot_rec = record_publish(vid, script["title"], facebook_reel_id=fb_id)
    print(f"[SLOT LOCK] recorded slot {slot_rec['slot']} "
          f"(trigger={slot_rec['trigger']}, video={vid})", flush=True)

    yt_url = f"https://youtube.com/shorts/{vid}"
    send_telegram(
        f"🔥 <b>{cfg['channel_name']} — SHORT LIVE (Shorts-only policy)!</b>\n"
        f"🎬 <b>{script['title']}</b>\n"
        f"📐 YouTube Shorts 1080×1920 ≤180s • Facebook Reels 1080×1920 ≤90s\n"
        f"🎥 Story-Locked Videos: {len(video_clips)} ({', '.join(set(c['source'] for c in video_clips))})\n"
        f"📍 {ev['display_date']} • {ev['location']}\n"
        f"🧠 Script: {script.get('source', 'v20.5')}\n"
        f"🔗 {yt_url}\n"
        f"{'📘 Facebook Reel: ' + str(fb_id) if fb_id else '📘 Facebook Reel: not published'}"
    )


if __name__ == "__main__":
    main()
