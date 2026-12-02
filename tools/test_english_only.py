"""tools/test_english_only.py — proves every published surface is ENGLISH.

Owner rule: the content must be English. Foreign-language Wikipedias are only a discovery
technique; nothing non-English may reach narration, captions, posters or metadata.

Run:  .venv/bin/python tools/test_english_only.py     (offline, no keys, no network)
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from english_only import (CONTENT_LANGUAGE, NonEnglishContent, assert_english,
                          assert_english_metadata, assert_english_script,
                          assert_english_voice, foreign_scripts, has_emoji,
                          is_english, latin_ratio, report, voice_is_english)
import world_wars_infinite as wwi

PASS, FAIL = [], []


def check(label, cond, detail=""):
    (PASS if cond else FAIL).append(label)
    print(f"{'PASS' if cond else 'FAIL'}  {label}" + (f"   [{detail}]" if detail else ""))


def raises(fn, *a, **k):
    try:
        fn(*a, **k)
        return False
    except NonEnglishContent:
        return True
    except Exception:
        return False


def main():
    print("=" * 78)
    print("HISTORY UNSEALED — ENGLISH-ONLY CONTENT POLICY")
    print("=" * 78)

    cfg = json.loads((ROOT / "channel_config.json").read_text(encoding="utf-8"))

    # ---- policy is declared ----
    check("config declares content_language = en", cfg.get("content_language") == "en", str(cfg.get("content_language")))
    check("config declares english_only = true", cfg.get("english_only") is True)
    check("metadata localisation is disabled", cfg.get("localizations_enabled") is False)
    check("language policy documented in config", "language_policy" in cfg)
    check("module constant is en", CONTENT_LANGUAGE == "en")

    # ---- voice ----
    check("configured voice is English", voice_is_english(cfg["voice"]), cfg["voice"])
    check("English voice accepted", assert_english_voice("en-US-ChristopherNeural") == "en-US-ChristopherNeural")
    check("British English voice accepted", voice_is_english("en-GB-RyanNeural"))
    check("Arabic voice rejected", raises(assert_english_voice, "ar-DZ-HamedNeural"))
    check("French voice rejected", raises(assert_english_voice, "fr-FR-HenriNeural"))
    check("Russian voice rejected", raises(assert_english_voice, "ru-RU-DmitryNeural"))

    # ---- detector: English accepted, including real accented place names ----
    for t in ["How 300 Spartans Stopped a Million-Strong Army",
              "The guns fell silent at 11 a.m. on 11 November 1918.",
              "Königgrätz, Sébastopol and Łódź decided the campaign.",
              "Operation Barbarossa: 3 million men, 1,000 miles of front.",
              "Rorke's Drift — 139 men held the mission station."]:
        check(f"English accepted: {t[:38]}...", is_english(t))

    # ---- detector: every foreign script rejected ----
    foreign = {
        "Arabic": "معركة حطين عام 1187",
        "Persian": "نبرد مرند",
        "Cyrillic": "Бородинское сражение 1812",
        "Greek": "Μάχη των Θερμοπυλών",
        "Hebrew": "קרב ירושלים",
        "Chinese": "关原之战",
        "Japanese": "関ヶ原の戦い",
        "Korean": "살수대첩",
        "Devanagari": "पानीपत का युद्ध",
        "Thai": "ยุทธการอยุธยา",
    }
    for name, t in foreign.items():
        check(f"{name} rejected by is_english", not is_english(t))
        check(f"{name} raises on assert_english", raises(assert_english, t, name))
    check("foreign scripts are named in the error", "Arabic" in foreign_scripts("معركة"))
    check("mixed English+Arabic rejected", not is_english("The battle of حطين was decisive"))
    check("accented Latin is 100% Latin", latin_ratio("Königgrätz Sébastopol") == 1.0)
    check("emoji detected", has_emoji("Great victory 🎬"))
    check("plain English has no emoji", not has_emoji("Great victory"))

    # ---- script gate ----
    good = {"title": "The Night Rome Burned", "narration": "In 64 AD the fire began near the Circus Maximus.",
            "thumb_white": "ROME BURNS", "captions": ["The fire began", "Nine days of flame"]}
    check("clean English script passes", assert_english_script(good) is good)
    check("script language tagged en after generation",
          'out["language"] = "en"' in (ROOT / "scriptwriter_v20.py").read_text(encoding="utf-8"))
    bad_title = dict(good, title="معركة حطين")
    check("Arabic title blocked", raises(assert_english_script, bad_title))
    bad_narr = dict(good, narration="بدأت المعركة عند الفجر")
    check("Arabic narration blocked", raises(assert_english_script, bad_narr))
    bad_caps = dict(good, captions=["The fire began", "九日間の炎"])
    check("Japanese caption blocked", raises(assert_english_script, bad_caps))
    bad_thumb = dict(good, thumb_white="РОМ ГОРИТ")
    check("Cyrillic poster copy blocked", raises(assert_english_script, bad_thumb))
    emoji_script = dict(good, title="Rome Burns 🔥")
    check("emoji title blocked by house style", raises(assert_english_script, emoji_script))
    nested = dict(good, segments=[{"text": "The fire began"}, {"text": "النار اشتعلت"}])
    check("nested segment text blocked", raises(assert_english_script, nested))

    # ---- metadata gate ----
    check("English metadata passes",
          assert_english_metadata("Thermopylae #Shorts", "480 BC. The pass held.", ["history", "war history"]) is None)
    check("Arabic title blocked at publish", raises(assert_english_metadata, "ثرموبايلي #Shorts", "desc"))
    check("Arabic description blocked at publish", raises(assert_english_metadata, "Title", "وصف المعركة"))
    check("foreign tag blocked at publish", raises(assert_english_metadata, "Title", "desc", ["history", "تاريخ"]))

    # ---- gates are actually wired into the pipeline ----
    sw = (ROOT / "scriptwriter_v20.py").read_text(encoding="utf-8")
    check("scriptwriter imports the gate", "from english_only import assert_english_script" in sw)
    check("scriptwriter calls the gate before returning", sw.index("assert_english_script(out)") < sw.index("return out", sw.index("assert_english_script(out)")))
    rd = (ROOT / "run_daily_v20.py").read_text(encoding="utf-8")
    check("daily runner validates narration", 'assert_english(script["narration"], "narration")' in rd)
    check("daily runner validates the voice", "assert_english_voice(cfg[\"voice\"])" in rd)
    check("daily runner validates publish metadata", "assert_english_metadata(yt_title, yt_desc, tags)" in rd)
    up = (ROOT / "uploader_v15.py").read_text(encoding="utf-8")
    check("YouTube uploader validates metadata", "assert_english_metadata(title, description, tags)" in up)
    check("YouTube uploader keeps defaultLanguage en", '"defaultLanguage": "en"' in up)
    check("YouTube uploader keeps defaultAudioLanguage en", '"defaultAudioLanguage": "en"' in up)
    check("7-language localisation is gated by config", 'localizations_enabled' in up)
    fb = (ROOT / "publisher_facebook_v21.py").read_text(encoding="utf-8")
    check("Facebook Reels validates metadata", "assert_english_metadata(title, description)" in fb)
    inf = (ROOT / "world_wars_infinite.py").read_text(encoding="utf-8")
    check("infinite picker rejects foreign titles", "if not is_english(title):" in inf)
    check("cross-language discovery keeps English titles only", "kept = [t for t in mapped if is_english(t)]" in inf)

    # ---- prompts demand English ----
    check("short prompt demands plain spoken English", "Plain spoken English ONLY" in sw)
    check("military-history niche block present", "NICHE" in sw or "military" in sw.lower())

    # ---- discovery stays multilingual while content stays English ----
    check("11 discovery languages still wired", len(wwi.LANGUAGE_WIKIS) == 11)
    real_api = wwi._api

    def fake_api(params, timeout=15, lang="en"):
        if params.get("list") == "search":
            if params.get("srinfo") == "totalhits":
                return {"query": {"searchinfo": {"totalhits": 900}}}
            return {"query": {"search": [{"title": "معركة حطين"}, {"title": "معركة اليرموك"}, {"title": "حصار القدس"}]}}
        if params.get("prop") == "langlinks":
            return {"query": {"pages": {
                "1": {"langlinks": [{"*": "Battle of Hattin"}]},
                "2": {"langlinks": [{"*": "Battle of Yarmouk"}]},
                "3": {"langlinks": [{"*": "Siege of Jerusalem (1187)"}]},
            }}}
        return {}

    wwi._api = fake_api
    try:
        got = wwi.cross_language_candidates(random.Random(11), rounds=1)
        check("Arabic discovery yields English article titles",
              len(got) == 3 and all(is_english(t) for t in got), ", ".join(got))
        check("every mapped title is publishable English",
              all(assert_english(t, "discovery") for t in got))
    finally:
        wwi._api = real_api

    # a foreign title with no English article must be dropped, not published
    def no_english_api(params, timeout=15, lang="en"):
        if params.get("list") == "search":
            if params.get("srinfo") == "totalhits":
                return {"query": {"searchinfo": {"totalhits": 50}}}
            return {"query": {"search": [{"title": "معركة محلية"}]}}
        if params.get("prop") == "langlinks":
            return {"query": {"pages": {"1": {"title": "معركة محلية"}}}}   # no langlinks
        return {}

    wwi._api = no_english_api
    try:
        got = wwi.cross_language_candidates(random.Random(5), rounds=1)
        check("foreign-only battle with no English article is dropped", got == [], str(got))
    finally:
        wwi._api = real_api

    # ---- self report ----
    rep = report()
    check("self-report says English only", rep["english_only"] is True and rep["content_language"] == "en")
    check("self-report accepts accented Latin", rep["accepts_accented_latin"] is True)
    check("self-report rejects Arabic/Cyrillic/CJK",
          rep["rejects_arabic"] and rep["rejects_cyrillic"] and rep["rejects_cjk"])

    print("=" * 78)
    print(f"RESULT: {len(PASS)} passed, {len(FAIL)} failed")
    for f in FAIL:
        print("  FAILED:", f)
    print("=" * 78)
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
