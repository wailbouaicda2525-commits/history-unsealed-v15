# THE DAILY ARCHIVE — V15 BEAST 100% Zero-Touch YouTube Autopilot ($0/month)

Autonomous **Tier-1 US / Anglosphere** `On This Day` & Blockbuster Historical Turning Points YouTube factory powered by **V15 BEAST MODE** (`en-US-ChristopherNeural`, Esri Dark 3D Cartography, Real Archival Photography, Oscilloscope + 16-Band Spectrum, Auto High-CTR Thumbnails) — with **100% ZERO topic overlap** with `Behind The Curtain`.

## Publishing Cadence (Fully Automatic — owner policy 2026-12-01)
- **YouTube = LONG-FORM ONLY. 1× Adaptive CASE-BOARD Documentary EVERY DAY (`16:9`, 1920×1080 @ 24fps + Auto High-CTR Thumbnail):**
  `longform_doc_every_2days.yml` → `30 12 * * *` (daily 12:30 UTC build start) → **fixed native YouTube `publishAt` at 19:00 US Eastern every day** (DST-safe `America/New_York`).
  - **Adaptive Runtime 10–50 minutes:** a limited topic stays a short ~10–13 min film; a deep, source-rich topic scales up to **19 chapters / 50:00 HARD MAX** — never forced to an hour, zero fluff padding (verified-source top-up honors the 10-min floor; assembly-time cap trims inner chapters at 50:00).
  - **RANDOM daily topic** among never-covered subjects (date-seeded) + permanent **topic-duplicate protection** (id slug + fuzzy fingerprint) + same-day double-publish guard.
  - **Montage design:** [Hamada's Case (Portfolio 2025) — Behance 229543797](https://www.behance.net/gallery/229543797/Hamadas-Case-(Portfolio-2025)) — detective case board: pinned evidence prints, red yarn, torn-paper entity labels, marker annotations, typewriter captions (see `LIVING-CHRONICLE.md` + `docs/CASE-BOARD-STYLE.md`).
  - **Semantic visual director:** every **10–15 seconds** the narrated idea (PERSON / PLACE / WEAPON / DOCUMENT / DATE / ORG / NUMBER) is understood and a matching archival visual is pinned — fetched on demand from Wikipedia/Commons when missing (`segment_director_v21.py`, per-chapter `beat_plan_chXX.json` QA artifacts).
  - **Variety engine:** the same image NEVER repeats anywhere in the film — an episode-wide flock registry claims every photo/clip exactly once across parallel chapters, beats ≥10.5s swap to a second different photo of the same subject mid-beat, and the harvest pulls up to ~200 distinct photos + 64 verified clips per episode.
  - **Parallel Multi-Core Rendering:** chapters render concurrently across GitHub Actions' 4-vCPU runner; QA strips + beat plans upload as workflow artifacts.
- **Shorts factory PARKED:** `daily_shorts_4x.yml` schedule disabled and `run_daily_v20.py` self-blocks external cron-job.org dispatches under the long-form-only policy (owner override input only). V30 teaser Shorts remain excluded for this channel.

## Required GitHub Secrets (`Settings → Secrets and variables → Actions`)
| Secret | Required | Description |
|---|---|---|
| `YOUTUBE_CLIENT_ID` | **Yes** | Google Cloud OAuth Desktop Client ID (**dedicated free GCP Project #2 for The Daily Archive**) |
| `YOUTUBE_CLIENT_SECRET` | **Yes** | Google Cloud OAuth Desktop Client Secret |
| `YOUTUBE_REFRESH_TOKEN` | **Yes** | Refresh token generated via `python3 get_refresh_token.py` (authorized on `The Daily Archive` channel ONLY) |
| `GEMINI_API_KEY` | Recommended | Free key from `aistudio.google.com` (100% unique investigative scripts) |
| `GROQ_API_KEY` | Optional | Free backup key from `console.groq.com` (`llama-3.3-70b-versatile`) |
| `TELEGRAM_BOT_TOKEN` | Optional | Telegram bot alerts when each Short / Documentary goes live |
| `TELEGRAM_CHAT_ID` | Optional | Your Telegram chat ID |

## Important Quota, Warmup & Free Minutes Setup
1. **Dedicated 2nd Free Google Cloud Project ($0):** Peak day uses `4 × 1,600 + 1,650 = 8,050 / 10,000` free YouTube Data API v3 units. Create a **2nd free Google Cloud Project** strictly for `The Daily Archive` so both channels each get their own `10,000 units/day` quota!
2. **Unlimited Free GitHub Actions Minutes:** Keep this repo **Public** to receive **UNLIMITED free GitHub Actions minutes** (GitHub Secrets stay 100% encrypted and hidden; `.gitignore` blocks all credentials).
3. **One-Time Phone Verification (REQUIRED for >15 min Videos & Custom Thumbnails!):** Verify `The Daily Archive` once at `youtube.com/verify` + unlock Advanced Features in YouTube Studio before turning on full 4 Shorts/day + 20–30 min documentaries.
4. **Important Windows Upload Note:** Push via `git push` (not web drag-and-drop), because GitHub's web uploader skips hidden `.github/workflows/` folders.
