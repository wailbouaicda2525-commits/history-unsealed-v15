# CASE-BOARD MONTAGE SPEC — History Unsealed V21

Owner reference: **Hamada's Case (Portfolio 2025)** by Hamada SR —
https://www.behance.net/gallery/229543797/Hamadas-Case-(Portfolio-2025)
(reference frames: `docs/design_reference/hamada_case_board_reference_01/02.webp`).

The Behance project presents a portfolio as a **detective's evidence wall**. We translate
that exact art direction into the documentary montage, beat by beat.

## Reference → screen mapping

| Behance reference element | Renderer implementation (`case_board_renderer.py`) |
|---|---|
| Dark concrete wall + vignette | Procedural charcoal wall, noise + stains + corner vignette |
| Warm Edison bulb on a cord (top right) | Cord + socket + glowing filament bulb + additive amber halo |
| Thick rope across the top-left corner | Bézier rope with fiber strands and shadow |
| Big white sheet pinned to the wall | Ivory case sheet (−0.5°), drop shadow, coffee ring, crease, 2 red pins |
| Red "Case File #14" tape strip | Red tape masthead `CASE FILE № NNN` + typewriter channel line |
| Polaroid prints with tape + handwritten captions | Evidence print: white border + bottom lip, 2 torn tape corners, top pin; slap-on settle (scale 1.05→1.0, rotation ease) per beat |
| Red push pins + red yarn connecting evidence | Every 10–15s beat drops a pin; yarn segment animates pin-to-pin (0.45s draw, sag, shadow + highlight strands) |
| Torn kraft / yellow memo labels ("Graphic Design", "Illustration") | Entity label strip: `PERSON / PLACE / WEAPON / DOCUMENT / DATE / ORGANIZATION / NUMBER` eyebrow + hand-marker name (Permanent Marker) |
| Red marker circles / arrows / underlines | Jittered double-pass marker ellipse around the live entity (appears +0.42s after the slap), marker underlines in captions |
| Handwritten notes | Caveat hand font on the source-ledger kraft note |
| Typewriter quote on paper ("He is known as…") | Special Elite captions on a torn white strip, word-synced red highlight |
| Framed central poster | The evidence window itself (footage/photo/map/card), aspect preserved |
| Rubber stamps | `VERIFIED` ledger stamp, `UNSEALED` cold-open slam, `DRAMATIC RECONSTRUCTION` when generated |

## Typography

- `fonts/PermanentMarker-Regular.ttf` — marker labels, case-file tape, stamps (Apache 2.0, Google Fonts)
- `fonts/SpecialElite-Regular.ttf` — typewriter captions, ledger, exhibit cards (Apache 2.0, Google Fonts)
- `fonts/Caveat-Var.ttf` — handwritten margin notes (OFL, Google Fonts)
- Montserrat-Bold remains the small UI sans.

## Beat cadence (owner hard rule: 10–15 seconds)

`segment_director_v21.py`:
1. **Cut** — ms-aligned edge-tts words → sentence-snapped beats, target 12s, clamp [10, 15]
   (short tail merges into the previous beat when possible).
2. **Understand** — deterministic entity extraction: titled/capitalized PERSON names,
   PLACE (dossier location + gazetteer + suffixes), WEAPON gazetteer, named DOCUMENT
   patterns ("Warren Report", "Executive Order 9066"), DATE (years, month-day, clock),
   ORGANIZATION gazetteer, NUMBER (money, counts, distances).
3. **Match** — score every asset: entity-token hit ×3, content-token overlap ×0.55,
   type affinity, era bonus, motion preference, reuse penalty (−1.6 per prior use),
   reconstruction penalty (−2). Maps get +2.6 on PLACE beats (red circle on exact coords).
4. **Fetch** — score < 2.0 → Wikipedia REST page image for the entity, else Commons
   bitmap search; ≤6 fetches/chapter, 0.3s politeness, cached + manifested
   (`director_cache/images_manifest.json`), recorded in the beat plan.
5. **Fallback** — typed EXHIBIT card (index-card rules, marker-circled headline,
   keyphrase + topic/year lines). The idea itself is always on screen; never random footage.
6. **Audit** — `beat_plan_chXX.json` per chapter: cadence, entities, asset, score, fetched
   flag, source URL. Uploaded as a workflow artifact for owner QA.

## Sound (narration first)

Beat-locked SFX from the director: `pin` click + `paper_rip` on the slap, `highlight`
marker stroke at +0.42s, `stamp` on the first beat and finale. Existing ducked D-minor
score, tape warmth and ticking clock stay under the voice at −14 LUFS.

## Runtime & publishing policy

- 10:00 floor (verified-source top-up, never fluff) — 50:00 HARD ceiling (assembly cap).
- Daily 19:00 US Eastern fixed `publishAt` (DST-safe); random uncovered topic; permanent
  duplicate protection; same-day double-publish guard; YouTube long-form only.
