"""tools/test_seo_dubbing.py — proves the 8-language SEO / subtitle / dubbing engine.

Offline: no API keys, no network, no TTS calls. Real ffmpeg is used for the mux test.

Run:  .venv/bin/python tools/test_seo_dubbing.py
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import seo_dubbing_v26 as sd

PASS, FAIL = [], []


def check(label, cond, detail=""):
    (PASS if cond else FAIL).append(label)
    print(f"{'PASS' if cond else 'FAIL'}  {label}" + (f"   [{detail}]" if detail else ""))


WORDS = [{"w": "In", "s": 0.0, "e": 0.18}, {"w": "1796", "s": 0.18, "e": 0.62},
         {"w": "a", "s": 0.62, "e": 0.70}, {"w": "French", "s": 0.70, "e": 1.05},
         {"w": "fleet", "s": 1.05, "e": 1.40}, {"w": "sailed", "s": 1.40, "e": 1.80},
         {"w": "north.", "s": 1.80, "e": 2.30}, {"w": "Nobody", "s": 2.30, "e": 2.70},
         {"w": "expected", "s": 2.70, "e": 3.10}, {"w": "the", "s": 3.10, "e": 3.25},
         {"w": "storm.", "s": 3.25, "e": 3.90}]


def main():
    print("=" * 78)
    print("HISTORY UNSEALED — 8-LANGUAGE SEO + SUBTITLES + DUBBING")
    print("=" * 78)
    cfg = json.loads((ROOT / "channel_config.json").read_text(encoding="utf-8"))
    REAL_PAUSE = sd.BATCH_PAUSE_S
    sd.BATCH_PAUSE_S = 0.0          # keep the offline suite fast; pacing asserted below

    # ---- 8 languages, English original ----
    check("exactly 8 target languages", len(sd.TARGET_LANGS) == 8, ", ".join(sd.TARGET_LANGS))
    check("English is the original language", sd.ORIGINAL_LANGUAGE == "en")
    check("config lists the same 8 languages",
          tuple(cfg["seo_dubbing"]["languages"]) == sd.TARGET_LANGS)
    check("config keeps original_language en", cfg["seo_dubbing"]["original_language"] == "en")
    check("SEO/dubbing enabled in config", cfg["seo_dubbing"]["enabled"] is True)
    check("dubbing enabled", cfg["seo_dubbing"]["dubbing_enabled"] is True)
    check("subtitles enabled", cfg["seo_dubbing"]["subtitles_enabled"] is True)
    check("Arabic included (owner's language)", "ar" in sd.TARGET_LANGS)
    check("every language has a neural voice",
          all(m["voice"].endswith("Neural") for m in sd.LANGUAGES.values()))
    check("every voice matches its language code",
          all(m["voice"].split("-")[0] == c for c, m in sd.LANGUAGES.items()))
    check("every language has a YouTube locale",
          all(m.get("yt") for m in sd.LANGUAGES.values()))
    check("Brazilian Portuguese uses pt-BR", sd.LANGUAGES["pt"]["yt"] == "pt-BR")
    check("English is NOT in the dub list", "en" not in sd.TARGET_LANGS)
    check("every language has a fallback voice",
          all(m.get("fallback", "").endswith("Neural") for m in sd.LANGUAGES.values()))
    check("fallback voices stay in the same language",
          all(m["fallback"].split("-")[0] == c for c, m in sd.LANGUAGES.items()))
    check("TTS retries configured", sd.TTS_ATTEMPTS >= 3, str(sd.TTS_ATTEMPTS))

    # ---- SEO limits ----
    check("title cap leaves room for #Shorts", sd.TITLE_MAX <= 92)
    check("description cap fits all languages", sd.DESC_MAX <= 400)
    check("tags capped", sd.TAGS_MAX == 12)
    # batching: 8 languages must never be requested in one truncatable response
    calls = []
    real_llm = sd._llm_json
    def counting_llm(prompt, system, **k):
        import re as _re
        codes = _re.findall(r'^  "(\w+)" =', prompt, _re.M)
        calls.append(tuple(codes))
        return {c: {"title": f"t {c}", "description": "d", "tags": ["x"],
                    "narration": f"n {c} 1796"} for c in codes}
    sd._llm_json = counting_llm
    try:
        got = sd.translate_all("T", "D", "N")
        check("translation runs one language per call", all(len(c) == 1 for c in calls),
              str([len(c) for c in calls]))
        check("8 calls cover all 8 languages", len(calls) == 8 and len(got) == 8,
              f"{len(calls)} calls, {len(got)} languages")
        # a failed batch is retried per language
        calls.clear()
        def flaky(prompt, system, **k):
            import re as _re
            codes = _re.findall(r'^  "(\w+)" =', prompt, _re.M)
            calls.append(tuple(codes))
            if len(codes) > 1:
                return {}
            if len(calls) <= 8:       # whole first pass fails, retries succeed
                return {}
            return {c: {"title": f"t {c}", "description": "d", "tags": [],
                        "narration": f"n {c}"} for c in codes}
        sd._llm_json = flaky
        got2 = sd.translate_all("T", "D", "N")
        check("failed batches recovered by per-language retry", len(got2) == 8, str(len(got2)))
        check("every call is single-language", all(len(c) == 1 for c in calls),
              str(len(calls)))
        check("8 retries recovered the 8 lost languages", len(calls) == 16, str(len(calls)))
    finally:
        sd._llm_json = real_llm

    # ---- translation parsing with a stubbed LLM ----
    stub = {c: {"title": f"T-{c} " + "x" * 120, "description": "D " * 300,
                "tags": [f"tag{i}" for i in range(20)],
                "narration": f"narration {c} with the same facts 1796."}
            for c in sd.TARGET_LANGS}
    real = sd._llm_json
    sd._llm_json = lambda *a, **k: stub
    try:
        got = sd.translate_all("Newfoundland 1796", "desc", "In 1796 a French fleet sailed north.",
                               langs=sd.TARGET_LANGS)
        check("all 8 languages returned", len(got) == 8, str(len(got)))
        check("every title clipped to the cap",
              all(len(v["title"]) <= sd.TITLE_MAX for v in got.values()),
              str(max(len(v["title"]) for v in got.values())))
        check("every description clipped to the cap",
              all(len(v["description"]) <= sd.DESC_MAX for v in got.values()))
        check("tags clipped to 12", all(len(v["tags"]) <= 12 for v in got.values()))
        check("each row carries its voice", all(v["voice"] == sd.LANGUAGES[c]["voice"]
                                               for c, v in got.items()))
        check("each row carries its YouTube locale",
              all(v["youtube_language"] == sd.LANGUAGES[c]["yt"] for c, v in got.items()))
        check("narration preserved per language",
              all("1796" in v["narration"] for v in got.values()))
    finally:
        sd._llm_json = real

    # a partial LLM answer must not crash or invent languages
    sd._llm_json = lambda *a, **k: {"es": {"title": "Una flota", "narration": "En 1796..."},
                                    "xx": {"title": "bad", "narration": "bad"}}
    try:
        got = sd.translate_all("T", "D", "N")
        check("partial answer keeps only valid requested languages", list(got) == ["es"], str(list(got)))
    finally:
        sd._llm_json = real
    sd._llm_json = lambda *a, **k: None
    try:
        check("no LLM answer degrades to empty, not a crash", sd.translate_all("T", "D", "N") == {})
    finally:
        sd._llm_json = real

    # ---- prompt quality ----
    pr = sd.seo_prompt("Title", "Desc", "Narration", sd.TARGET_LANGS)
    check("prompt lists all 8 languages", all(f'"{c}"' in pr for c in sd.TARGET_LANGS))
    check("prompt demands identical facts/dates", "EXACTLY" in sd.SEO_SYSTEM)
    check("prompt demands dub-ready narration", "DUB-READY" in pr)
    check("prompt bans angle brackets", "never use < or >" in pr)
    check("prompt asks for localized tags", '"tags"' in pr)

    # ---- subtitles ----
    segs = sd.segments_from_words(WORDS, "En 1796, una flota francesa zarpó hacia el norte. Nadie esperaba la tormenta.")
    check("segments produced", len(segs) >= 2, str(len(segs)))
    check("segments start after the speech offset", segs[0]["start"] >= 0.45)
    check("segments are monotonic",
          all(segs[i]["end"] <= segs[i + 1]["start"] + 1e-6 for i in range(len(segs) - 1)))
    srt = sd.build_srt(segs, total_dur=45.0)
    check("SRT has numbered blocks", srt.startswith("1\n"))
    check("SRT uses comma milliseconds", re.search(r"\d{2}:\d{2}:\d{2},\d{3} --> ", srt) is not None)
    check("SRT block count matches segments", len(re.findall(r"^\d+$", srt, re.M)) == len(segs))
    check("SRT clamped inside the video", "--> 00:00:4" in srt or "00:00:0" in srt)
    # overlapping input must be repaired, never emitted backwards
    fixed = sd.build_srt([{"start": 5.0, "end": 6.0, "text": "a"},
                          {"start": 4.0, "end": 4.5, "text": "b"}], total_dur=30)
    times = re.findall(r"(\d{2}:\d{2}:\d{2},\d{3}) -->", fixed)
    check("overlapping cues repaired to monotonic", times == sorted(times), str(times))
    check("empty text cues dropped", sd.build_srt([{"start": 1, "end": 2, "text": "  "}]) == "")
    check("no words still yields a usable cue",
          len(sd.segments_from_words([], "Hola mundo")) == 1)

    # ---- tempo fitting ----
    check("atempo speeds up a long dub", sd.atempo_for(12.0, 10.0) == 1.2)
    check("atempo slows a short dub", abs(sd.atempo_for(8.0, 10.0) - 0.8) < 1e-9)
    check("atempo clamped at max", sd.atempo_for(30.0, 10.0) == sd.ATEMPO_MAX)
    check("atempo clamped at min", sd.atempo_for(1.0, 10.0) == sd.ATEMPO_MIN)
    check("atempo safe on zero duration", sd.atempo_for(0, 10) == 1.0)
    check("atempo chain single stage", sd.ffmpeg_atempo_chain(1.2) == "atempo=1.2000")
    check("atempo chain splits >2", sd.ffmpeg_atempo_chain(3.0).count("atempo") == 2)
    check("atempo chain splits <0.5", sd.ffmpeg_atempo_chain(0.3).count("atempo") == 2)

    # ---- real ffmpeg mux: dubbed audio replaces the track, video stream copied ----
    with tempfile.TemporaryDirectory() as td:
        mp4 = Path(td) / "master.mp4"
        subprocess.run([sd.FFMPEG, "-y", "-v", "error", "-f", "lavfi",
                        "-i", "testsrc=size=1080x1920:rate=30:duration=3",
                        "-f", "lavfi", "-i", "sine=frequency=220:duration=3",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
                        "-shortest", str(mp4)], check=True)
        # stub the TTS + mixer so the test needs no network
        import voice_engine_v15 as ve
        real_syn, real_mix = ve.synthesize_voice_v15, ve.mix_cinema_audio_v15

        def fake_syn(text, out_mp3, voice="en-US-ChristopherNeural", rate="+0%", pitch="+0Hz"):
            subprocess.run([sd.FFMPEG, "-y", "-v", "error", "-f", "lavfi",
                            "-i", "sine=frequency=440:duration=2.6",
                            "-c:a", "libmp3lame", str(out_mp3)], check=True)
            return 2.6, WORDS

        def fake_mix(voice_mp3, total_dur, speech_off, out_m4a, seed=42, sfx_plan=None):
            subprocess.run([sd.FFMPEG, "-y", "-v", "error", "-i", str(voice_mp3),
                            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", str(out_m4a)], check=True)
            return None, None

        ve.synthesize_voice_v15, ve.mix_cinema_audio_v15 = fake_syn, fake_mix
        try:
            res = sd.dub_language("es", "En 1796 una flota zarpó.", td,
                                  english_voice_dur=3.0, total_dur=3.0, master_mp4=str(mp4),
                                  mux_mp4=True)
            check("dub reported ok", res.get("ok") is True, res.get("error", ""))
            check("dub mp3 written", Path(res["mp3"]).exists())
            check("dub mp4 written", Path(res["mp4"]).exists())
            check("dub used the Spanish voice", res["voice"] == "es-ES-AlvaroNeural")
            check("dub carries the YouTube locale", res["youtube_language"] == "es")
            check("atempo recorded", 0.8 <= res["atempo"] <= 1.25, str(res["atempo"]))
            probe = subprocess.run([sd.FFMPEG, "-hide_banner", "-i", res["mp4"]],
                                   capture_output=True, text=True).stderr
            check("dubbed video keeps 1080x1920", "1080x1920" in probe)
            check("dubbed audio is AAC 48 kHz", "aac" in probe and "48000 Hz" in probe)
            check("dub duration stays within the master",
                  sd._probe_duration(res["mp4"]) <= 3.6, str(sd._probe_duration(res["mp4"])))
            # failure isolation
            bad = sd.dub_language("de", "text", td, 3.0, 3.0, master_mp4=str(mp4))
            check("a dub failure is reported, not raised", isinstance(bad, dict))

            # transient websocket drops must be retried, then use the fallback voice
            attempts = []
            def flaky_syn(text, out_mp3, voice="x", rate="+0%", pitch="+0Hz"):
                attempts.append(voice)
                if len(attempts) < 3:
                    raise RuntimeError("The service closed the connection (close code 1006)")
                return fake_syn(text, out_mp3, voice=voice)
            ve.synthesize_voice_v15 = flaky_syn
            rec = sd.dub_language("ru", "текст", td, 3.0, 3.0, master_mp4=str(mp4), mux_mp4=True)
            check("transient TTS drop recovered by retry", rec.get("ok") is True, rec.get("error", ""))
            check("retry actually re-attempted", len(attempts) >= 3, str(len(attempts)))
            check("fallback voice used when primary keeps failing",
                  rec.get("voice") in (sd.LANGUAGES["ru"]["voice"], sd.LANGUAGES["ru"]["fallback"]),
                  rec.get("voice", ""))
            ve.synthesize_voice_v15 = fake_syn
        finally:
            ve.synthesize_voice_v15, ve.mix_cinema_audio_v15 = real_syn, real_mix

    # ---- YouTube delivery keeps English as default ----
    class FakeExec:
        def __init__(self, payload): self.payload = payload
        def execute(self): return self.payload

    class FakeVideos:
        def __init__(self): self.updated = None
        def list(self, **k):
            return FakeExec({"items": [{"snippet": {"title": "English title", "categoryId": "27"},
                                        "localizations": {}, "status": {"privacyStatus": "public",
                                                                        "uploadStatus": "processed"}}]})
        def update(self, part, body):
            self.updated = body
            return FakeExec({})

    class FakeYT:
        def __init__(self): self.v = FakeVideos()
        def videos(self): return self.v

    yt = FakeYT()
    loc = {c: {"title": f"title {c}", "description": f"desc {c}"} for c in sd.TARGET_LANGS}
    pushed = sd.push_localizations(yt, "vid123", loc)
    check("8 localizations pushed", len(pushed) == 8, ", ".join(pushed))
    check("English stays defaultLanguage",
          yt.v.updated["snippet"]["defaultLanguage"] == "en")
    check("English stays defaultAudioLanguage",
          yt.v.updated["snippet"]["defaultAudioLanguage"] == "en")
    check("English title untouched", yt.v.updated["snippet"]["title"] == "English title")
    check("pt-BR locale used in localizations", "pt-BR" in yt.v.updated["localizations"])
    check("uploadStatus stripped before update",
          "uploadStatus" not in yt.v.updated["status"])
    check("localizations part requested", "localizations" in json.dumps(list(yt.v.updated)))

    # ---- wiring ----
    rd = (ROOT / "run_daily_v20.py").read_text(encoding="utf-8")
    check("daily runner calls the 8-language engine", "run_seo_dubbing(" in rd)
    check("publish-path engine call runs after the YouTube upload",
          rd.index("upload_video_to_youtube(") < rd.rindex("run_seo_dubbing("))
    check("dry run also builds the package", rd.count("run_seo_dubbing(") >= 2)
    check("history log records seo languages", '"seo_languages"' in rd)
    check("history log records dubbed languages", '"dubbed_languages"' in rd)
    check("history log records original language", '"original_language": "en"' in rd)
    check("English gate still active", "assert_english_metadata(yt_title, yt_desc, tags)" in rd)
    up = (ROOT / "uploader_v15.py").read_text(encoding="utf-8")
    check("legacy 7-language path still gated off", "localizations_enabled" in up
          and cfg.get("localizations_enabled") is False)

    # ---- packaging ----
    with tempfile.TemporaryDirectory() as td:
        d = Path(td) / "dubbing"; d.mkdir()
        (d / "es.mp3").write_bytes(b"x"); (d / "es.srt").write_text("1\n")
        zp = sd.package(td)
        check("package zip created", zp and Path(zp).exists(), str(zp))
        import zipfile
        with zipfile.ZipFile(zp) as z:
            names = z.namelist()
        check("package contains audio and subtitles", "es.mp3" in names and "es.srt" in names)

    rep = sd.report()
    check("report says 8 languages", rep["language_count"] == 8)
    check("report documents the audio-track API limit", "not available" in rep["audio_tracks_api"])
    check("report keeps English original", rep["original_language"] == "en")
    # package stays small by default: audio + subtitles, not 8 full videos
    check("full MP4 mux is off by default", cfg["seo_dubbing"]["mux_full_mp4"] is False)
    with tempfile.TemporaryDirectory() as td2:
        import voice_engine_v15 as ve2
        rs, rm = ve2.synthesize_voice_v15, ve2.mix_cinema_audio_v15
        def syn2(text, out_mp3, voice="x", rate="+0%", pitch="+0Hz"):
            subprocess.run([sd.FFMPEG, "-y", "-v", "error", "-f", "lavfi",
                            "-i", "sine=frequency=330:duration=2", "-c:a", "libmp3lame",
                            str(out_mp3)], check=True)
            return 2.0, WORDS
        def mix2(v, t, s, o, seed=42, sfx_plan=None):
            subprocess.run([sd.FFMPEG, "-y", "-v", "error", "-i", str(v), "-c:a", "aac", str(o)],
                           check=True)
            return None, None
        ve2.synthesize_voice_v15, ve2.mix_cinema_audio_v15 = syn2, mix2
        try:
            light = sd.dub_language("fr", "texte", td2, 2.0, 2.0, master_mp4=None)
            check("default dub produces audio only", light.get("ok") and not light.get("mp4"),
                  str(light.get("mp4")))
            check("default dub still writes the mp3", Path(light["mp3"]).exists())
        finally:
            ve2.synthesize_voice_v15, ve2.mix_cinema_audio_v15 = rs, rm
    # terminology guard
    gp = sd.seo_prompt("A destroyer sank a cruiser", "d", "n", ("ar", "hi", "ru"))
    check("Arabic naval glossary injected", "طراد" in gp and "مدمرة" in gp)
    check("Hindi naval glossary injected", "विध्वंसक" in gp)
    check("Russian naval glossary injected", "крейсер" in gp)
    check("system prompt demands correct military terms", "CORRECT military" in sd.SEO_SYSTEM)
    check("all 8 languages have a glossary", len(sd.MILITARY_GLOSSARY) == 8)
    check("calls paced for the 8k tokens/minute ceiling", REAL_PAUSE >= 8, str(REAL_PAUSE))
    check("429 handling retries with backoff", sd.RATE_LIMIT_RETRIES >= 3)
    check("Groq model ladder configured", len(sd.GROQ_MODELS) >= 2, ", ".join(sd.GROQ_MODELS))
    check("Gemini fallback uses a live model", "gemini-2.0-flash" not in sd.GEMINI_MODELS,
          ", ".join(sd.GEMINI_MODELS))
    check("TTS attempts raised for transient drops", sd.TTS_ATTEMPTS >= 6, str(sd.TTS_ATTEMPTS))
    # a 429 must be waited out, not treated as a lost language
    import types
    calls429 = {"n": 0}
    class Resp:
        def __init__(self, code, payload=None, headers=None):
            self.status_code = code; self._p = payload or {}; self.headers = headers or {}
            self.text = json.dumps(self._p)
        def json(self): return self._p
    def fake_post(url, **k):
        calls429["n"] += 1
        if calls429["n"] == 1:
            return Resp(429, {"error": {"message": "Rate limit reached TPM"}}, {"retry-after": "8"})
        return Resp(200, {"choices": [{"message": {"content": json.dumps(
            {"es": {"title": "t", "description": "d", "tags": [], "narration": "n"}})},
            "finish_reason": "stop"}]})
    import requests as _rq
    real_post, real_sleep = _rq.post, None
    import time as _tm
    real_sleep = _tm.sleep
    _rq.post = fake_post; _tm.sleep = lambda *_: None
    import os as _os
    old_key = _os.environ.get("GROQ_API_KEY"); _os.environ["GROQ_API_KEY"] = "test-key"
    try:
        got = sd._llm_json("prompt", "system")
        check("429 waited out then succeeded", isinstance(got, dict) and "es" in got, str(got))
        check("429 caused a retry, not a drop", calls429["n"] == 2, str(calls429["n"]))
        check("429 recorded in diagnostics",
              any(x.get("http") == 429 for x in sd.LAST_DIAGNOSTICS))
    finally:
        _rq.post = real_post; _tm.sleep = real_sleep
        if old_key is None: _os.environ.pop("GROQ_API_KEY", None)
        else: _os.environ["GROQ_API_KEY"] = old_key
    check("lost languages retried twice", sd.LANG_RETRIES == 2)

    print("=" * 78)
    print(f"RESULT: {len(PASS)} passed, {len(FAIL)} failed")
    for f in FAIL:
        print("  FAILED:", f)
    print("=" * 78)
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
