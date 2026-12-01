# SHORTS ONLY — YouTube + Facebook, official measurements

**Owner decision, 2026-12-01:** long-form is **cancelled**. History Unsealed publishes
**Shorts only**, on **YouTube Shorts** and **Facebook Reels**, and every asset is produced
at each platform's **official** dimensions.

---

## 1. What was switched off

| Thing | State |
|---|---|
| `longform_v20.py` | Hard self-block at `main()` — returns immediately unless `youtube_policy.longform_enabled=true` |
| `.github/workflows/longform_doc_every_2days.yml` | Daily cron **removed**; job only runs as a manual `dry_run` QA harness |
| `youtube_policy.longform_only` | Deleted from `channel_config.json` |
| 10–50 min adaptive runtime ladder | Superseded — runtime is now bounded by the platform ceilings below |
| `FORCE_SHORT_OVERRIDE` parking gate | Removed — Shorts is the **default** path |

## 2. What is live

`.github/workflows/daily_shorts_4x.yml` — 4 Shorts/day, cron `10 1,13,17,21 * * *`,
60–420 s organic jitter, topic-duplicate protection ON, 19:00 ET prime window preserved.

`run_daily_v20.py` now:
1. scouts the episode (random, never-covered topic),
2. writes the script + voice + real archival video,
3. renders one vertical master,
4. **builds one master per platform** at official specs (`shorts_delivery.build_platform_masters`),
5. **builds one poster per platform** from the continuous-value engine (`build_platform_posters`),
6. verifies every artefact against the official spec (`verify_delivery` → `delivery_report.json`),
7. uploads to YouTube Shorts **and** Facebook Reels.

## 3. Official platform measurements (`platform_specs.py`)

| Platform | Video | Ratio | Max length | Cover | Thumbnail | Centre-safe core |
|---|---|---|---|---|---|---|
| **YouTube Shorts** | 1080×1920 | 9:16 | **180 s** | 1080×1920 | 1280×720, ≤2 MB | 900×1350 |
| **Facebook Reels** | 1080×1920 | 9:16 | **90 s** | 1080×1920 | 1080×1920 | 900×1420 |
| Facebook feed card | 1080×1350 | 4:5 | 90 s | 1080×1350 | — | 1000×1270 |
| YouTube watch thumbnail | 1280×720 | 16:9 | — | — | 1280×720, ≤2 MB | 1232×672 |

Encoding for both publish platforms: MP4, H.264 High, yuv420p, 30 fps, 10 Mbps,
AAC 192 kbps / 48 kHz stereo, `+faststart`.

The episode runtime is capped by the **tightest** ceiling among the publish platforms
(`min(180, 90) − 1 = 89 s`), so one master is legal everywhere; the Reels master is then
hard-trimmed to 90 s regardless.

Safe cores matter: YouTube Shorts chrome eats 180 px top / 390 px bottom, Facebook Reels
eats 250 px top and bottom. The poster engine lays out inside `safe_box(platform)` so no
headline or hero ever lands under the UI.

## 4. Poster engine — continuous values, no templates

`thumbnail_procedural.render_poster(title, kicker, subject, seed, platform, ...)`.

Every parameter is drawn from a **continuous distribution** — there is no template list
and no rotation:

| Parameter | Range |
|---|---|
| structure (hero side / text region) | 0 → 1 |
| name position | continuous inside the text region |
| alignment | 0 → 1 |
| colored stripe | angle ±24°, width, anchor, span 0.62 → 1.0 (full bleed) |
| hue | 0° → 360° |
| zoom | 0.84 → 1.28 |
| frame | 0 → 24 px, ornament 0 → 1 (baroque rosettes) |
| letter size | continuous + auto-fit to the region |
| decorations | count 3 → 9, position / size / rotation continuous |
| **mood** | 0 → 1: lime-grunge paper ↔ red-cinematic stage |
| giant ghost letters | fill ↔ outline, size, rotation |
| accent block | height 0 → 0.22 of the canvas |

`mood` folds the owner's two references into one axis:
* `docs/design_reference/thumbnail_style_ref.png` — lime "Graphics Design" series
* `docs/design_reference/poster_style_ref_red.png` — red "Elite Rankers" series

A decisive sigmoid flips type from black to white as the stage darkens, so **no mood
value produces grey-on-grey**.

**+ AI:** `poster_ai.subject_path()` generates the episode's hero portrait
(Gemini image → repo FLUX/SD key-art tiers → the episode's archival photo as the floor).
`_auto_cutout()` floods the studio backdrop from the image border, so the hero sits *on*
the design instead of inside a grey box, and the drop shadow follows the silhouette.

Determinism: same seed → byte-identical poster; different seed → different design.

## 5. Run it

```bash
.venv/bin/python platform_specs.py                 # print the official table
.venv/bin/python tools/test_shorts_only.py         # 51 checks, no network, no keys
.venv/bin/python run_daily_v20.py --dry-run        # full episode + per-platform delivery
```

Sample output lives in `docs/design_reference/posters/`:
`variety_sheet.jpg` (9 continuous 16:9 designs), `shorts_cover_sheet.jpg` (6 vertical
covers), `platform_set.jpg` (one episode at all four official sizes).
