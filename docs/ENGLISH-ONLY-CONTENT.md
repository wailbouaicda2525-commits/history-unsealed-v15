# English-only content — the channel's hardest rule

Owner instruction: **"محتوى بالإنجليزية هدا هو الاهم"** — the content must be English.
This is enforced in code, not by convention.

## What is English

| Surface | Guarantee |
|---|---|
| Narration (spoken) | `assert_english_script` in `scriptwriter_v20.write_script_v20` before the script is returned |
| Voice | `assert_english_voice(cfg["voice"])` — the neural voice must start with `en-`; currently `en-US-ChristopherNeural` |
| On-screen captions | every caption / segment / beat validated by the same script gate |
| Poster / thumbnail copy | `title`, `thumb_white`, `thumb_red`, `kicker`, `eyebrow`, `cta` validated |
| YouTube title + description + tags | `assert_english_metadata` in `run_daily_v20` **and** again inside `uploader_v15.upload_video_to_youtube` |
| YouTube language fields | `defaultLanguage: "en"`, `defaultAudioLanguage: "en"` |
| Facebook Reels title + description | `assert_english_metadata` inside `publisher_facebook_v21.upload_fb_reel` |
| Metadata localisation | **OFF** (`localizations_enabled: false`). The old automatic 7-language title/description translation no longer runs. |

## What is *not* a content language

Discovery consults **11 foreign-language Wikipedias** (Arabic, French, German, Spanish,
Italian, Polish, Russian, Turkish, Persian, Chinese, Japanese). That is only a **search
technique** used to find battles the English title families never surface:

1. search the foreign wiki in its own language (`معركة`, `نبرد`, `Muharebesi`, `战役`, `の戦い` …)
2. resolve every hit to its **English article** through `prop=langlinks&lllang=en`
3. drop any hit that has no English article, and any title that is not English
4. build the dossier, script, captions and posters from the **English** article only

So multilingual discovery increases the supply without ever changing the content language.

## The gate

`english_only.py`:

* `is_english(text)` — no forbidden script, ≥97 % Latin letters
* `assert_english(text, label)` — raises `NonEnglishContent` instead of publishing
* `assert_english_script(script)` — every spoken and on-screen surface, including nested segments
* `assert_english_metadata(title, description, tags)`
* `assert_english_voice(voice)`

18 script families are blocked: Arabic (+ supplements and presentation forms), Hebrew,
Cyrillic, Greek, Devanagari, Bengali, Thai, Japanese kana, CJK ideographs, Hangul.

**Accented Latin is still allowed**, because real battle names need it:
`Königgrätz`, `Sébastopol`, `Łódź`, `Đà Nẵng`. Emoji are rejected from script copy by house style.

## Failure behaviour

A non-English script or metadata set raises before any upload happens. YouTube is never
touched with foreign copy, and Facebook is gated independently, so one platform cannot
leak what the other blocked.

## Verify

```bash
.venv/bin/python english_only.py                 # policy self-report
.venv/bin/python tools/test_english_only.py      # 74 offline checks
```

The workflow runs both **before** producing the video, on every scheduled publish.

Test totals: `test_english_only.py` 74 + `test_world_wars_niche.py` 85 +
`test_shorts_only.py` 55 = **214 passing**.
