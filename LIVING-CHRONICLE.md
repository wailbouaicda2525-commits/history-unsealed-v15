# HISTORY UNSEALED — THE CASE BOARD (v2)

Owner-approved **2026-12-01**: the channel keeps its established content (JFK, Pearl Harbor,
World War history, Cold War files, declassified investigations, disasters, modern turning
points) and moves to the **Hamada case-board montage** and **daily long-form-only publishing**.

Design reference: [Hamada's Case (Portfolio 2025) — Hamada SR, Behance gallery 229543797](https://www.behance.net/gallery/229543797/Hamadas-Case-(Portfolio-2025)).
Reference frames are kept in `docs/design_reference/`.

## Screen language (montage)

- Dark concrete wall, warm Edison bulb, hanging rope, heavy vignette.
- One big ivory case sheet pinned to the wall — red push pins, coffee ring, creases.
- The narrated evidence slaps on as a **taped polaroid-style print**: authentic film,
  photograph, satellite map or typed evidence card (aspect ratio preserved).
- **Red yarn grows pin-to-pin on every beat** — the investigation literally connects itself.
- Torn kraft / yellow-memo labels name the live idea in hand-marker type:
  `PERSON • PLACE • WEAPON • DOCUMENT • DATE • ORGANIZATION • NUMBER`.
- Red marker circles and underlines annotate the idea; typewriter captions on a torn
  white strip with word-synced red highlight.
- Source ledger on a pinned kraft note (right); chronology tabs pinned left.
- `DRAMATIC RECONSTRUCTION` stamped on any generated scene (last resort only).
- No expert window, talking head, PIP, waveform, or generic modern HUD.
- Narration leads the mix; pin clicks, paper rips, marker, seal and clock support evidence.

## Semantic visual director (owner rule)

**Every 10–15 seconds** the renderer must understand the idea of the segment being
narrated — person, place, weapon, document, date… — and pin a matching visual:

1. `segment_director_v21.py` cuts ms-aligned narration into sentence-snapped 10–15s beats.
2. It extracts the beat's entities (deterministic gazetteer + name heuristics).
3. It scores the full archival pool (photos with source manifest, verified moving clips,
   Esri satellite maps) against those entities.
4. If the pool lacks a match it **fetches a real archival visual on demand**
   (Wikipedia page image → Commons search, ≤6 fetches/chapter, cached, ledgered).
5. Honest fallback: a typed evidence card / circled satellite map — never unrelated footage.
6. Every chapter emits `beat_plan_chXX.json` (QA artifact) proving the cadence + matches.

## Publishing policy (UNLOCKED by owner 2026-12-01)

- **YouTube = LONG-FORM ONLY.** The Shorts factory is parked (`run_daily_v20.py` self-blocks
  external dispatches; manual owner override only). V30 teaser Shorts stay excluded.
- **Daily at 19:00 US Eastern** — fixed, DST-safe native YouTube `publishAt`
  (`uploader_v15.pick_fixed_et_publish_at`). Workflow starts 12:30 UTC with organic jitter.
- **Runtime 10–50 minutes, adaptive:** a limited topic stays a short ~10–13 min film;
  a deep multi-source dossier grows up to **50:00 HARD MAX** (assembly-time cap trims
  inner chapters; a verified-source top-up honors the 10-min floor). No forced hour.
- **Random daily topic** among never-covered subjects (date-seeded), with permanent
  **topic-duplicate protection** (id slug + fuzzy token fingerprint ≥0.8).
- Same-day double-publish guard stays active.
