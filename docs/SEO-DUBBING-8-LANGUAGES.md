# 8-language SEO, subtitles and dubbing

English stays the **original and default** language of every video. The eight languages are
**added on top**, never replacing the English master.

## The 8 languages

| Code | Language | Dub voice | YouTube locale |
|---|---|---|---|
| `es` | Spanish | `es-ES-AlvaroNeural` | `es` |
| `pt` | Portuguese (Brazil) | `pt-BR-AntonioNeural` | `pt-BR` |
| `fr` | French | `fr-FR-HenriNeural` | `fr` |
| `de` | German | `de-DE-ConradNeural` | `de` |
| `ar` | Arabic | `ar-SA-HamedNeural` | `ar` |
| `ru` | Russian | `ru-RU-DmitryNeural` | `ru` |
| `hi` | Hindi | `hi-IN-MadhurNeural` | `hi` |
| `id` | Indonesian | `id-ID-ArdiNeural` | `id` |

Chosen for war-history reach **and** RPM: Latin America + Brazil, France, Germany, the Arab
world, Russia, India, Indonesia. Swapping a language is one line in
`channel_config.json → seo_dubbing.languages`; the voice follows automatically.

## What each video gets

1. **SEO** — a localized high-CTR title (≤92 chars, keeps `#Shorts`), a ≤380-char description
   with 3 localized hashtags, and 12 localized search tags. Pushed to YouTube through
   `videos.update` → `localizations`, so a Spanish viewer sees a Spanish title in search and
   on the watch page while `defaultLanguage` / `defaultAudioLanguage` stay `en`.
2. **Subtitles** — the narration is translated, then split into caption-sized cues that
   inherit the **English word timings** (the dub is time-fitted to the English take, so the
   cues stay in sync). Uploaded as real translated tracks via `captions.insert`
   (`youtube.force-ssl` scope, already granted).
3. **Dubbing** — a neural voice per language reads the translated narration, is time-fitted
   with `atempo` (clamped to 0.80–1.25 so it never sounds chipmunked), mixed over the **same
   cinematic bed** as the English version, and muxed with the original video stream using
   `-c:v copy` — no re-render, no quality loss, 1080×1920 preserved.

## Files produced per video

```
<work_dir>/dubbing/
  es.mp3   es.srt   dub_es.mp4
  pt.mp3   pt.srt   dub_pt.mp4
  … (8 languages)
  dub_manifest.json
<work_dir>/dubbing_8_languages.zip
```

The workflow uploads this as the **`dubbing-package`** artifact every run.

## One honest limitation

YouTube's **public Data API cannot attach multi-language audio tracks** — that is a
YouTube Studio feature. So:

* localized **titles/descriptions** → applied automatically ✅
* translated **subtitle tracks** → applied automatically ✅
* dubbed **audio tracks** → generated, packaged, and ready for
  **Studio → Subtitles → Add language → Audio → upload `dubbing/<lang>.mp3`**

The manifest carries `studio_upload_required: true` so this is never silently assumed done.
`dub_<lang>.mp4` is also provided if you prefer publishing a separate localized video.

Facebook Reels has no multi-audio support, so Facebook keeps the English reel; a localized
caption is available behind `seo_dubbing.facebook_localized_caption` (off by default).

## Failure isolation

The whole pass runs **after** the English publish. No API key, no network, a rejected
translation, or a failed voice never blocks or delays the English Short. Each language is
independent — seven can succeed while one is skipped, and the manifest records which.

## Verify

```bash
.venv/bin/python seo_dubbing_v26.py            # language table + sample SRT + tempo math
.venv/bin/python tools/test_seo_dubbing.py     # 78 offline checks (real ffmpeg mux)
```

Test totals: 78 seo-dubbing + 74 english-only + 85 niche + 55 shorts-only = **292 passing**.
