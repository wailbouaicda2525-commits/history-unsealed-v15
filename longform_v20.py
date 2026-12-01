"""
longform_v20.py — V21 CASE-BOARD ADAPTIVE DOCUMENTARY ENGINE (10–50 MIN • 1920x1080 24fps)
Owner policy (2026-12-01):
  * DAILY auto-publish at 19:00 US Eastern (native YouTube publishAt, DST-safe).
  * RANDOM unused-topic selection with permanent topic-duplicate protection.
  * Adaptive runtime: a limited topic stays a short ~10–13 min film; a deep, source-rich
    topic grows into a documentary up to 50 minutes MAX — never forced to an hour.
  * Montage design: Hamada SR "Hamada's Case (Portfolio 2025)" (Behance 229543797) —
    detective case board, pinned evidence, red yarn, torn paper, marker annotations.
  * Every 10–15 seconds the semantic visual director understands the narrated idea
    (PERSON / PLACE / WEAPON / DOCUMENT / DATE / ORG / NUMBER) and pins a matching
    visual — fetching a real archival one on demand when the pool lacks it.
Upgrades over V15:
  1. STRICT STORY-LOCKED REAL MOVING VIDEO CLIPS (Exact Wikipedia/Commons/NASA/Internet Archive
     footage of THAT EXACT EVENT + Groq AI Picture Editor Judge >= 8/10 approving era-matched Pixabay HD B-Roll!)
  2. LIVE 2026 GROQ SHOWRUNNER (qwen/qwen3.8-27b primary + openai/gpt-oss-120b backup — zero 404s!)
  3. FULL TRIPLE BOOK MARKETING FUNNEL ('Unsealed Archives Press'):
       - Mid-Video FULL-SCREEN Narrated 2-Book Commercial Break right at the halfway mark!
       - Sleek floating Book Promo note in Chapters 2 & N-1!
       - Full 2-Book Collector's Finale Outro on the final chapter!
  4. EXACT CLICKABLE YOUTUBE TIMELINE CHAPTERS (00:00 format matched to actual rendered chapter durations!)
  5. VIRAL SPLIT-SCREEN REAL-ARCHIVAL THUMBNAIL (auto-picks real archival human/event photos via face+contrast
     scoring, crimson diagonal slash, massive WHITE+RED impact headline, tilted red archival stamp!)
"""
import os
import re
import gc
import ssl
import json
import time
import random
import shutil
import argparse
import subprocess
import urllib.request
import urllib.parse
from datetime import datetime, timezone
from concurrent.futures import ProcessPoolExecutor, as_completed

try:
    import imageio_ffmpeg
    FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:
    FFMPEG = shutil.which("ffmpeg") or "ffmpeg"

from scout_v15 import (
    _get_json, _clean_summary, fetch_extra_page_images, download_clean_images,
    harvest_commons_topic_images,
    stitch_esri_dark_map, _pick_origin_vector, _haversine_km,
    BTC_SECRET_CATALOG, discover_live_wiki_topic_tuple,
)
from scriptwriter_v20 import _extract_json, _trim_words
from voice_engine_v15 import synthesize_voice_v15, mix_cinema_audio_v15
from video_scout_v20 import scout_real_videos_v20
from renderer_v20_cinema import (
    render_v20_cinema,
    render_midroll_book_commercial_16x9,
    pick_best_thumb_photos,
    generate_v20_thumbnail,
)
from uploader_v15 import upload_video_to_youtube, send_telegram, pick_us_prime_publish_at
from supernova_core import force_dry_run, scheduled_build_is_held
from living_chronicle_core import write_living_chronicle_manifest
from case_board_renderer import (
    render_case_board_chapter,
    render_case_board_cold_open,
    render_case_board_book_ad,
)
from segment_director_v21 import plan_chapter_beats
from v100_living_archive import (
    build_episode_plan,
    release_gate_allows,
    script_directive,
    write_source_ledger,
)

SSL_CTX = ssl.create_default_context()
UA = "UnsealedArchivesV20/2.5 (https://youtube.com/@behindthecurtainworld)"

# CHANNEL 2 ('HISTORY UNSEALED') DEDICATED 36-EPISODE US/WORLD BLOCKBUSTER DEEP-DIVE CATALOG
DAILY_ARCHIVE_LONGFORM_CATALOG = [
    ("Assassination of John F. Kennedy", "1963", "DALLAS, TEXAS", 32.7793, -96.8085, "Inside the 6 Seconds in Dallas That Changed America Forever"),
    ("Attack on Pearl Harbor", "1941", "PEARL HARBOR, HAWAII", 21.365, -157.950, "Minute by Minute: The Morning That Dragged America Into WWII"),
    ("Apollo 11", "1969", "HOUSTON, TEXAS", 29.559, -95.090, "1202 Alarm: How Apollo 11 Nearly Aborted Seconds Before Landing"),
    ("Sinking of the Titanic", "1912", "NORTH ATLANTIC OCEAN", 41.732, -49.947, "The Fatal Chain of Mistakes That Sank the Unsinkable Titanic"),
    ("Normandy landings", "1944", "NORMANDY, FRANCE", 49.370, -0.880, "D-Day Declassified: The Logistics and Deception Behind June 6, 1944"),
    ("Year Without a Summer", "1816", "NEW ENGLAND, USA", 42.360, -71.058, "The Terrifying 1816 Summer When Snow Fell in July and Starved the World"),
    ("Great Stink", "1858", "LONDON, ENGLAND", 51.507, -0.127, "What Daily Life Was Really Like in Victorian London (1837–1901)"),
    ("Great Depression in the United States", "1932", "CHICAGO & DUST BOWL, USA", 41.878, -87.630, "What Ordinary Americans Really Ate During the Great Depression (1929–1939)"),
    ("Rationing in the United Kingdom", "1942", "LONDON, ENGLAND", 51.507, -0.127, "What Families Really Ate and Endured in Britain During World War II (1939–1954)"),
    ("Dust Bowl", "1935", "OKLAHOMA PANHANDLE, USA", 36.733, -101.481, "What Daily Survival Was Really Like Inside the 1930s Dust Bowl (1931–1939)"),
    ("Ghost Army", "1944", "NORMANDY, FRANCE", 49.182, -0.370, "Inside the Secret Inflatable Tank Army That Fooled Hitler's Best Generals"),
    ("Cuban Missile Crisis", "1962", "WASHINGTON & HAVANA", 23.114, -82.367, "The 13 Terrifying Days Humanity Nearly Ended in Nuclear Fire"),
    ("Watergate scandal", "1972", "WASHINGTON, D.C.", 38.900, -77.055, "The Midnight Break-In That Brought Down an American President"),
    ("Wall Street crash of 1929", "1929", "NEW YORK CITY, USA", 40.707, -74.011, "Black Tuesday: How Wall Street Collapsed and Triggered the Great Depression"),
    ("Space Shuttle Challenger disaster", "1986", "CAPE CANAVERAL, FLORIDA", 28.573, -80.649, "73 Seconds After Liftoff: The Ignored Warnings Behind Challenger"),
    ("Hindenburg disaster", "1937", "LAKEHURST, NEW JERSEY", 40.033, -74.353, "34 Seconds in New Jersey: What Really Destroyed the Hindenburg"),
    ("Sinking of the RMS Lusitania", "1915", "CELTIC SEA, IRELAND", 51.417, -8.550, "18 Minutes to Sink: The Torpedo That Shifted World War I"),
    ("Operation Eagle Claw", "1980", "DESERT ONE, IRAN", 33.073, 55.892, "Desert One: Inside the Secret U.S. Hostage Rescue Mission Gone Wrong"),
    ("Isabella Stewart Gardner Museum theft", "1990", "BOSTON, MASSACHUSETTS", 42.338, -71.099, "81 Minutes in Boston: The $500 Million Art Heist Never Solved"),
    ("Great Brink's Robbery", "1950", "BOSTON, MASSACHUSETTS", 42.366, -71.055, "The Crime of the Century: Inside the 1950 Boston Armored Vault Heist"),
    ("1906 San Francisco earthquake", "1906", "SAN FRANCISCO, CALIFORNIA", 37.775, -122.419, "5:12 AM: The Earthquake and 3-Day Firestorm That Rebuilt San Francisco"),
    ("Great Chicago Fire", "1871", "CHICAGO, ILLINOIS", 41.878, -87.630, "30 Hours of Fire: How Chicago Burned to the Ground in 1871"),
    ("Hoover Dam", "1931", "BLACK CANYON, NEVADA", 36.016, -114.738, "Taming the Colorado: The Extreme Engineering Behind Hoover Dam"),
    ("Panama Canal", "1914", "PANAMA ISTHMUS", 9.080, -79.680, "Dividing Two Continents: The Impossible Construction of the Panama Canal"),
    ("First transcontinental railroad", "1869", "PROMONTORY SUMMIT, UTAH", 41.618, -112.548, "1,912 Miles of Iron: The Race That Connected America Coast to Coast"),
    ("Dyatlov Pass incident", "1959", "URAL MOUNTAINS, USSR", 61.755, 59.463, "Dead Mountain: Re-Examining the Mysterious 1959 Ural Expedition"),
    ("Tunguska event", "1908", "SIBERIA, RUSSIA", 60.886, 101.894, "80 Million Flattened Trees: The Mystery Blast of 1908"),
    ("Roanoke Colony", "1590", "ROANOKE ISLAND, USA", 35.937, -75.710, "CROATOAN: Inside America's Oldest Unsolved Colonial Mystery"),
    ("Discovery of the tomb of Tutankhamun", "1922", "VALLEY OF THE KINGS, EGYPT", 25.740, 32.601, "Wonderful Things: Inside the 1922 Opening of King Tut's Sealed Tomb"),
    ("Eruption of Mount Vesuvius in 79 AD", "79", "POMPEII, ITALY", 40.750, 14.487, "24 Hours in Pompeii: Reconstructing the Ancient Eruption Hour by Hour"),
    ("1980 eruption of Mount St. Helens", "1980", "SKAMANIA COUNTY, WASHINGTON", 46.191, -122.195, "8:32 AM in Washington: The Morning Mount St. Helens Blew Apart"),
    ("Battle of Gettysburg", "1863", "GETTYSBURG, PENNSYLVANIA", 39.812, -77.225, "Three Days in July: Inside the Turning Point of the American Civil War"),
    ("Golden Gate Bridge", "1937", "SAN FRANCISCO, CALIFORNIA", 37.819, -122.478, "Impossible Steel: How Workers Built the Golden Gate Bridge"),
    ("Wright brothers", "1903", "KITTY HAWK, NORTH CAROLINA", 36.017, -75.667, "12 Seconds in North Carolina: How Two Brothers Solved Human Flight"),
    ("Apollo 8", "1968", "HOUSTON, TEXAS", 29.559, -95.090, "Earthrise 1968: NASA's Most Audacious Gamble to Orbit the Moon"),
    ("Voyager program", "1977", "PASADENA, CALIFORNIA", 34.200, -118.171, "The Grand Tour: How Two 1977 Probes Escaped the Solar System"),
    ("Amelia Earhart", "1937", "HOWLAND ISLAND, PACIFIC", 0.806, -176.618, "Last Transmission: Inside the Search for Amelia Earhart"),
    ("California Gold Rush", "1848", "COLOMA, CALIFORNIA", 38.800, -120.892, "1849: How a Single Flake of Gold Transformed the American West"),
    ("Louisiana Purchase", "1803", "NEW ORLEANS, LOUISIANA", 29.951, -90.071, "Three Cents an Acre: The Secret Diplomacy That Doubled America"),
    ("Spirit of St. Louis", "1927", "LONG ISLAND TO PARIS", 40.727, -73.605, "33.5 Hours Alone: Charles Lindbergh's Impossible Flight Across the Atlantic"),
    ("SS Edmund Fitzgerald", "1975", "LAKE SUPERIOR, USA", 46.998, -85.110, "The Wreck of the Edmund Fitzgerald: Reconstructing the Final Storm"),
    ("ARPANET", "1969", "LOS ANGELES, CALIFORNIA", 34.069, -118.443, "LO: Inside the Cold War Computer Network That Invented the Internet"),
]

OUTLINE_SYSTEM_PROMPT_V20 = """You are the executive showrunner for a flagship Netflix / Warnoctis / LEMMiNO / Johnny Harris style long-form YouTube history documentary channel targeting Tier-1 US audiences.
Given a verified historical topic and its real Wikipedia section map, design a gripping multi-chapter documentary blueprint with the EXACT target chapter count requested.
Each chapter title MUST read like a compelling clickable YouTube chapter on the timeline (e.g. 'The buses on the hill', 'Six seconds in Dallas', 'The secret cable snaps', 'Adenauer in Moscow' — vivid, concrete, chronological!).

VIRAL CTR THUMBNAIL + TITLE SYNERGY RULES:
- `thumb_white` + `thumb_red` MUST total ONLY 3 to 4 GIANT PUNCHY WORDS (never a full sentence, never repeating the YouTube title!).
- Create an irresistible curiosity gap between the YouTube title and the 3-4 word miniature headline!
- `thumb_teaser` is a razor-sharp 3-5 word curiosity strip for the bottom of the thumbnail (<= 34 chars, ALL CAPS, e.g. 'BURIED FOR 40 YEARS' or 'THE UNTOLD TRUE ARCHIVE').

Return ONLY valid JSON:
{
  "video_title": "Ultra-CTR US YouTube Browse Title 42-68 chars STRICT MAX (MUST end on a complete phrase, NEVER cut off on 'The/That/Of/In') — MUST use proven Warnoctis-tier human/everyday-life documentary hooks (e.g. 'What Daily Life Was Really Like in ... (1945–1958)', 'What Ordinary People Really Ate in ...', 'Why Surviving ... Was Nearly Impossible'). STRICTLY FORBID vague clichés ('Changed the Fate of a Nation') or boring textbook quiz questions ('1956: How Deep Was...')!",
  "thumb_white": "FIRST 1-3 SHORT WHITE WORDS <= 16 chars (ALL CAPS, e.g. 'THE CIA STOLE A' or '3 SECONDS TO')",
  "thumb_red": "1-2 EXPLOSIVE POWER WORDS <= 13 chars (ALL CAPS, e.g. 'SOVIET SUB' or 'EXTINCTION')",
  "thumb_stamp": "SHORT ARCHIVAL STAMP <= 16 chars (ALL CAPS, e.g. 'CIA ARCHIVE' or 'DECLASSIFIED')",
  "thumb_pill": "SHORT YEAR/DATE TAG <= 14 chars (e.g. '1968 -> 1974' or 'OCT 1962')",
  "thumb_teaser": "CURIOSITY TEASER STRIP <= 34 chars (ALL CAPS, e.g. 'BURIED IN VAULTS FOR 40 YEARS')",
  "video_queries_broll": [
    "1-2 concrete visual nouns for Pixabay B-roll matching this EXACT era/setting",
    "1-2 concrete visual nouns for tension/atmosphere",
    "1-2 concrete visual nouns for investigation/command",
    "1-2 concrete visual nouns for climax/aftermath"
  ],
  "tags": ["history documentary", "full documentary", "us history", "6-10 high-RPM SEO tags"],
  "outline": [
    {"chapter_title": "100% UNIQUE Vivid YouTube Chapter Title <= 40 chars (NEVER repeat any chapter title!)", "focus": "1-sentence investigative angle for this chapter"}
  ]
}"""

CHAPTER_SYSTEM_PROMPT_V20 = """You are writing ONE deep narrative chapter of a flagship Netflix / LEMMiNO / Johnny Harris style YouTube documentary targeting Tier-1 US audiences.
RULES:
1. STRICTLY factual and grounded in the provided verified historical dossier. Plain spoken English ONLY inside narration (NO brackets, NO stage directions, NO markdown, NO hashtags).
2. Write 345 to 405 spoken words (~2.3 to 2.6 minutes spoken!) with vivid investigative storytelling, exact dates, real names, real numbers, human tension, and a smooth hook into the next chapter.
3. IF THIS IS CHAPTER 1 (OPENING CHAPTER): NEVER start with "Welcome", "In history", "On this day", or dry background! Start IMMEDIATELY with a 10-15 second Netflix In-Media-Res Cold Open — drop the viewer straight into the exact clock time, terrified room, or impossible turning point, create a massive open loop, and then pivot smoothly ("To understand how the world reached that terrifying second, we have to rewind...")!
4. Return ONLY valid JSON matching this EXACT schema:
{
  "chapter_title": "Vivid Clickable YouTube Chapter Title <= 40 chars",
  "hook_top": "2-3 WORD DRAMATIC CHAPTER SLAM (ALL CAPS)",
  "hook_sub": "SHORT CONTEXT LINE <= 32 chars (ALL CAPS)",
  "hook_teaser": "CURIOSITY OPEN-LOOP STRIP <= 40 chars (ALL CAPS)",
  "newspaper_headline": "DRAMATIC 4-6 WORD ARCHIVE HEADLINE (ALL CAPS)",
  "narration": "345-405 word deeply engaging, richly detailed factual chapter narration in plain spoken English (vivid storytelling, zero filler).",
  "polaroid_caption": "ARCHIVAL EVIDENCE CAPTION <= 42 chars (ALL CAPS)",
  "stamp_line1": "1-2 WORD RED STAMP (ALL CAPS)",
  "stamp_line2": "SHORT SUB-STAMP <= 22 chars (ALL CAPS)",
  "forensic_header": "CLASSIFIED DOSSIER HEADER <= 38 chars (ALL CAPS)",
  "forensic_lines": [
    "LINE 1: Key verified date/codename <= 42 chars",
    "LINE 2: Key verified turning point <= 42 chars",
    "LINE 3: Key verified aftermath/fact <= 42 chars"
  ],
  "split_left_label": "LABEL A <= 18 chars (ALL CAPS)",
  "split_right_label": "LABEL B <= 18 chars (ALL CAPS)",
  "climax_stat_label": "EYEBROW <= 26 chars (ALL CAPS)",
  "climax_stat_big": "PUNCHY NUMBER/YEAR <= 18 chars (ALL CAPS)",
  "climax_stat_sub": "CONTEXT <= 38 chars (ALL CAPS)"
}"""


def _fetch_full_wiki_sections(wiki_title):
    api = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode({
        "action": "query", "titles": wiki_title, "prop": "extracts",
        "explaintext": "1", "format": "json"
    })
    data = _get_json(api, timeout=25)
    full_text = ""
    for p in data.get("query", {}).get("pages", {}).values():
        full_text = p.get("extract") or ""
        break

    skip_heads = {
        "see also", "references", "notes", "bibliography", "further reading",
        "external links", "sources", "citations", "footnotes", "explanatory notes",
        "gallery", "in popular culture", "memorials", "commemoration",
    }
    sections = []
    cur_head = "Introduction"
    cur_lines = []
    for line in full_text.splitlines():
        m = re.match(r"^==+\s*(.+?)\s*==+$", line.strip())
        if m:
            body = re.sub(r"\s+", " ", " ".join(cur_lines)).strip()
            if len(body) > 120 and cur_head.lower() not in skip_heads:
                sections.append((cur_head, body))
            cur_head = m.group(1).strip()
            cur_lines = []
        else:
            if line.strip():
                cur_lines.append(line.strip())
    body = re.sub(r"\s+", " ", " ".join(cur_lines)).strip()
    if len(body) > 120 and cur_head.lower() not in skip_heads:
        sections.append((cur_head, body))
    return sections


def _fetch_linked_titles(wiki_title, limit=10):
    try:
        api = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode({
            "action": "query", "titles": wiki_title, "prop": "links",
            "plnamespace": "0", "pllimit": "30", "format": "json"
        })
        data = _get_json(api, timeout=12)
        titles = []
        for p in data.get("query", {}).get("pages", {}).values():
            for lk in p.get("links", []):
                t = lk.get("title", "")
                if t and not any(b in t.lower() for b in ("list of", "isbn", "identifier", "archive", "category", "disambiguation")):
                    titles.append(t)
        return titles[:limit]
    except Exception:
        return []


# Owner runtime policy: 10 minutes minimum, 50 minutes HARD maximum.
RUNTIME_MIN_SEC = 10 * 60
RUNTIME_MAX_SEC = 50 * 60
MIN_CHAPTERS, MAX_CHAPTERS = 5, 19


def compute_adaptive_chapters(sections, forced_chapters=0):
    """Depth-proportional runtime: limited topic -> short film (~10–13 min);
    deep multi-source dossier -> flagship documentary (up to ~50 min MAX)."""
    if forced_chapters and forced_chapters >= 3:
        return max(MIN_CHAPTERS, min(MAX_CHAPTERS, forced_chapters))
    total_chars = sum(len(b) for _, b in sections)
    n_sec = len(sections)
    if total_chars >= 42000 and n_sec >= 12:
        return 19  # ~46–50 min flagship case-board epic (hard-capped at assembly)
    if total_chars >= 30000 and n_sec >= 10:
        return 17  # ~41–46 min deep documentary
    if total_chars >= 20000 and n_sec >= 7:
        return 14  # ~34–38 min deep documentary
    if total_chars >= 12000:
        return 11  # ~26–30 min focused documentary
    if total_chars >= 6500:
        return 8   # ~19–22 min compact documentary
    return 5       # ~11–13 min short dossier — limited topics STAY short


def _topic_slug(title):
    return re.sub(r"[^a-z0-9]+", "_", str(title).lower()).strip("_")


def _topic_fingerprint(title):
    """Normalized token set for fuzzy duplicate protection (Pearl Harbor == Attack on Pearl Harbor)."""
    stop = {"the", "of", "a", "an", "on", "in", "at", "and", "attack", "sinking",
            "eruption", "discovery", "battle", "great", "incident", "event",
            "disaster", "scandal", "program", "first", "us", "rms", "ss", "ad",
            "in_the", "united", "states", "american"}
    toks = {t for t in re.findall(r"[a-z0-9]+", str(title).lower()) if t not in stop and len(t) >= 3}
    return toks


def _resolve_wiki_title(keyword):
    """Resolve a free-form brief keyword to a real Wikipedia article title (or None)."""
    try:
        api = "https://en.wikipedia.org/api/rest_v1/page/summary/" + urllib.parse.quote(str(keyword).replace(" ", "_"))
        p = _get_json(api, timeout=12)
        if p.get("type") in ("standard", "https://mediawiki.org/wiki/HyperSwitch/errors/not_found"):
            t = p.get("title")
            if t and p.get("type") == "standard":
                return t
    except Exception:
        pass
    try:
        api = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode({
            "action": "query", "list": "search", "srsearch": str(keyword), "srlimit": "1", "format": "json",
        })
        data = _get_json(api, timeout=12)
        hits = data.get("query", {}).get("search", [])
        if hits:
            return hits[0].get("title")
    except Exception:
        pass
    return None


def _already_covered(title, hist):
    """Permanent topic-duplicate protection: exact id slug OR >=0.8 token overlap."""
    fp = _topic_fingerprint(title)
    if not fp:
        return False
    slug = _topic_slug(title)
    for item in hist or []:
        hid = str(item.get("id", ""))
        hslug = hid.split(":", 1)[-1]
        if hslug == slug:
            return True
        hfp = _topic_fingerprint(hslug.replace("_", " ")) | _topic_fingerprint(item.get("wiki_title", ""))
        if hfp and len(fp & hfp) / max(1, len(fp | hfp)) >= 0.8:
            return True
    return False


def scout_deep_documentary_v20(cfg, topic_override=None, forced_chapters=0, history_path="state/longform_log.json", work_dir="/tmp/v20_longform"):
    os.makedirs(work_dir, exist_ok=True)
    used_ids = set()
    if os.path.exists(history_path):
        try:
            used_ids = {item["id"] for item in json.load(open(history_path))}
        except Exception:
            pass

    catalog = BTC_SECRET_CATALOG if cfg["mode"] == "behind_the_curtain" else DAILY_ARCHIVE_LONGFORM_CATALOG
    hist = []
    if os.path.exists(history_path):
        try:
            hist = json.load(open(history_path, encoding="utf-8"))
        except Exception:
            hist = []
    chosen = None
    if topic_override:
        for item in catalog:
            if topic_override.lower() in item[0].lower():
                chosen = item
                break
        if chosen is None:
            # Winner-Clone briefs may name topics outside the curated catalog — honor them
            # only if the topic has never been covered (duplicate protection stays ON).
            if not _already_covered(topic_override, hist):
                resolved = _resolve_wiki_title(topic_override)
                if resolved and not _already_covered(resolved, hist):
                    chosen = (resolved, "", "UNITED STATES", 38.9072, -77.0369, f"The True Untold Story Behind {resolved}")
                else:
                    print(f"[WINNER-CLONE] Brief '{topic_override}' did not resolve to a fresh Wikipedia article; falling back to random uncovered topic.")
    if chosen is None:
        # OWNER POLICY: daily RANDOM pick among never-covered topics (date-seeded, reproducible).
        unused = []
        for item in catalog:
            cid = f"doc:{_topic_slug(item[0])}"
            if cid not in used_ids and not _already_covered(item[0], hist):
                unused.append(item)
        if unused:
            day_seed = int(datetime.now(timezone.utc).strftime("%Y%m%d"))
            chosen = random.Random(day_seed).choice(unused)
            print(f"[RANDOM TOPIC] {len(unused)} uncovered topics remain; date-seeded pick -> '{chosen[0]}'")
    if chosen is None:
        print(f"[DEEP SCOUT V21] Curated catalog finished ({len(catalog)} episodes); engaging 365-Day Infinite Live Discovery...")
        live_t = discover_live_wiki_topic_tuple(cfg["mode"], used_ids, min_summary_chars=320, require_deep=True, id_prefix="doc")
        if live_t and not _already_covered(live_t[0], hist):
            chosen = live_t
    if chosen is None:
        raise RuntimeError("[TOPIC DUPLICATE PROTECTION] Every candidate topic is already covered; refusing to repeat. Discovery will retry next run.")

    wiki_title, year_str, loc_label, lat, lon, hook_hint = chosen
    doc_id = f"doc:{re.sub(r'[^a-z0-9]+', '_', wiki_title.lower())}"
    yr_m = re.search(r"\d+", str(year_str))
    yr_int = int(yr_m.group(0)) if yr_m else 1969

    api_sum = "https://en.wikipedia.org/api/rest_v1/page/summary/" + urllib.parse.quote(wiki_title.replace(" ", "_"))
    p_sum = _get_json(api_sum, timeout=15)
    summary_text = _clean_summary(p_sum.get("extract") or hook_hint)
    coords = p_sum.get("coordinates") or {}
    if "lat" in coords and "lon" in coords:
        lat, lon = float(coords["lat"]), float(coords["lon"])
    sections = _fetch_full_wiki_sections(wiki_title)
    # Runtime floor (>=10 min): if the main article is thin, deepen the dossier with REAL
    # extracts from its own linked articles instead of padding with fluff.
    extra_sources = []
    if sum(len(b) for _, b in sections) < 9000:
        for lt in _fetch_linked_titles(wiki_title, limit=6)[:4]:
            try:
                for head, body in _fetch_full_wiki_sections(lt)[:3]:
                    if len(body) > 200:
                        sections.append((f"{lt} — {head}", body[:4000]))
                extra_sources.append("https://en.wikipedia.org/wiki/" + urllib.parse.quote(lt.replace(" ", "_")))
            except Exception:
                continue
            if sum(len(b) for _, b in sections) >= 14000:
                break
        if extra_sources:
            print(f"[DOSSIER DEEPENED] +{len(extra_sources)} linked primary articles to honor the 10-min floor honestly.")
    target_chapters = compute_adaptive_chapters(sections, forced_chapters=forced_chapters)

    img_urls = []
    seen_keys = set()

    def _add_u(u):
        if not u or u.lower().endswith((".svg", ".gif")):
            return
        base = re.sub(r"^\d+px-", "", u.split("?")[0].split("/")[-1].lower())
        if base not in seen_keys:
            seen_keys.add(base)
            img_urls.append(u)

    src0 = (p_sum.get("originalimage") or {}).get("source") or (p_sum.get("thumbnail") or {}).get("source")
    _add_u(src0)
    # VARIETY ENGINE: pull a BROAD gallery so the no-repeat director never reuses a photo —
    # many linked articles + a wide Commons harvest of the topic itself (different angles,
    # details, people, places, documents of the SAME subject).
    search_titles = [wiki_title] + _fetch_linked_titles(wiki_title, limit=14)
    for u in fetch_extra_page_images(search_titles[:5], max_imgs=26):
        _add_u(u)
    for u in fetch_extra_page_images(search_titles[5:11], max_imgs=26):
        _add_u(u)
    for u in harvest_commons_topic_images(wiki_title, yr_int, max_imgs=90):
        _add_u(u)

    imgs_dir = os.path.join(work_dir, "images")
    if os.path.exists(imgs_dir):
        for fn in os.listdir(imgs_dir):
            os.remove(os.path.join(imgs_dir, fn))
    # ~10 distinct photos per chapter so every 10–15s beat (and its mid-beat second shot)
    # gets a fresh image; the episode registry guarantees none repeats across the film.
    target_imgs = min(200, max(48, target_chapters * 10))
    saved_imgs = download_clean_images(img_urls, imgs_dir, target_count=target_imgs)
    if len(saved_imgs) < 4:
        raise RuntimeError(f"Insufficient archival photos for deep documentary '{wiki_title}'")

    olat, olon, oname = _pick_origin_vector(lat, lon)
    dist_km = _haversine_km(olat, olon, lat, lon)
    macro_png, mpx, mpy, mmw, mmh = stitch_esri_dark_map(lat, lon, os.path.join(work_dir, "map_macro.png"), zoom=4, cols=6, rows=5)
    local_png, lpx, lpy, lmw, lmh = stitch_esri_dark_map(lat, lon, os.path.join(work_dir, "map_local.png"), zoom=8, cols=6, rows=6)

    now = datetime.now(timezone.utc)
    total_chars = sum(len(b) for _, b in sections)
    wiki_page_url = p_sum.get("content_urls", {}).get("desktop", {}).get("page", "")
    dossier = {
        "id": doc_id,
        "wiki_title": wiki_title,
        "title": wiki_title,
        "wiki_url": wiki_page_url,
        "channel_name": cfg["channel_name"],
        "mode": cfg["mode"],
        "date_label": f"FULL DOCUMENTARY • {yr_int}",
        "display_date": str(yr_int),
        "month": now.month,
        "day": now.day,
        "month_name": now.strftime("%B"),
        "year": yr_int,
        "hook_hint": hook_hint,
        "summary": summary_text,
        "sections": sections,
        "target_chapters": target_chapters,
        "total_dossier_chars": total_chars,
        "location": loc_label.upper()[:30],
        "lat": round(lat, 4),
        "lon": round(lon, 4),
        "origin_name": oname,
        "dist_km": dist_km,
        "images": saved_imgs,
        "images_dir": imgs_dir,
        "case_no": len(used_ids) + 1,
        "map_macro": {"path": macro_png, "px": mpx, "py": mpy, "w": mmw, "h": mmh},
        "map_local": {"path": local_png, "px": lpx, "py": lpy, "w": lmw, "h": lmh},
        "sources": [wiki_page_url] + extra_sources,
    }
    print(f"[V21 DEEP SCOUT OK] [{yr_int}] {wiki_title} | {total_chars:,} chars -> {target_chapters} chapters (~{target_chapters * 2.45:.0f} min target, 10–50 policy) | {len(saved_imgs)} archival photos")
    return dossier


def _call_llm_json_v20(system_prompt, user_prompt, timeout=55):
    """2026 Verified Priority: Groq (qwen/qwen3.8-27b -> openai/gpt-oss-120b) -> Gemini."""
    groq_key = os.environ.get("GROQ_API_KEY", "").strip()
    gem_key = os.environ.get("GEMINI_API_KEY", "").strip()

    if groq_key:
        url = "https://api.groq.com/openai/v1/chat/completions"
        for model in ("openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b"):
            payload = {
                "model": model,
                "temperature": 0.72,
                "max_tokens": 4200,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt + _empire_v30_boost()},
                ],
            }
            if "gpt-oss" in model:
                payload["reasoning_effort"] = "low"
            else:
                payload["response_format"] = {"type": "json_object"}
            req = urllib.request.Request(
                url, data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json", "Authorization": f"Bearer {groq_key}", "User-Agent": UA},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX) as r:
                    data = json.loads(r.read().decode("utf-8"))
                return _extract_json(data["choices"][0]["message"].get("content", "")), f"groq:{model}"
            except Exception as e:
                print(f"[LONGFORM-V20 LLM] Groq {model} skipped: {e}")

    if gem_key:
        for model in ("gemini-2.5-flash", "gemini-2.0-flash"):
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={gem_key}"
            payload = {
                "contents": [{"parts": [{"text": f"{system_prompt}\n\n{user_prompt}"}]}],
                "generationConfig": {"temperature": 0.72, "responseMimeType": "application/json"},
            }
            req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json", "User-Agent": UA}, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX) as r:
                    data = json.loads(r.read().decode("utf-8"))
                return _extract_json(data["candidates"][0]["content"]["parts"][0]["text"]), f"gemini:{model}"
            except Exception as e:
                print(f"[LONGFORM-V20 LLM] Gemini {model} skipped: {e}")
    return None, None


def _slice_dossier_into_buckets(dossier, n_ch):
    sec_list = dossier["sections"] or [("Overview", dossier["summary"])]
    flat_sents = []
    for head, body in sec_list:
        clean = re.sub(r"\([^)]*\)|\[\d+\]", "", body)
        clean = re.sub(r"\s+", " ", clean).strip()
        sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", clean) if 32 <= len(s.strip()) <= 280]
        for s in sents:
            flat_sents.append((head, s))
    if not flat_sents:
        flat_sents = [("Overview", dossier["summary"])]
    buckets = []
    tot = len(flat_sents)
    for i in range(n_ch):
        a = int(i * tot / n_ch)
        b = int((i + 1) * tot / n_ch) if i < n_ch - 1 else tot
        chunk = flat_sents[a:b] or flat_sents[max(0, a - 4):min(tot, a + 4)] or flat_sents[:6]
        buckets.append(chunk)
    return buckets


def _clean_doc_title_v20(txt, year=None, max_c=92):
    """V20.7.2: Guarantees complete YouTube documentary titles with ZERO mid-word cutoff or unclosed '('."""
    s = re.sub(r"\s+", " ", str(txt or "")).strip(" ,.;:-–—")
    if len(s) > max_c:
        # Try replacing '(YYYY Full Documentary)' with clean '(YYYY)' first
        s2 = re.sub(r"\s*\((\d{4})\s+Full\s+Documentary\)\s*$", r" (\1)", s, flags=re.I)
        if len(s2) <= max_c:
            s = s2
        else:
            no_par = re.sub(r"\s*\([^)]*\)\s*$", "", s).strip(" ,.;:-–—")
            if 28 <= len(no_par) <= max_c:
                s = no_par
            else:
                s = _trim_words(s, max_c)
    if s.count("(") > s.count(")"):
        s = s.rsplit("(", 1)[0].strip(" ,.;:-–—")
    if s.count("[") > s.count("]"):
        s = s.rsplit("[", 1)[0].strip(" ,.;:-–—")
    dangling = {"a", "an", "the", "of", "in", "to", "for", "with", "and", "or", "by", "from", "on", "at", "that", "who", "which", "full"}
    parts = s.split()
    while len(parts) > 3 and parts[-1].lower().strip(".,:;-–—") in dangling:
        parts.pop()
    out = " ".join(parts).strip(" ,.;:-–—")
    if year and str(year) not in out and len(out) + len(str(year)) + 3 <= max_c:
        out = f"{out} ({year})"
    return out


def _dedupe_chapter_titles_v20(chapters):
    """V20.7.2: Guarantees 100% UNIQUE clickable YouTube Chapter labels (ZERO repeated headings like 'Construction' x3!)."""
    phase_suffixes = [
        "The Breakthrough",
        "Inside the Operation",
        "Rising Tension",
        "The Turning Point",
        "Hidden Complications",
        "Point of No Return",
        "The Fallout",
        "Declassified Aftermath",
    ]
    dangling = {"a", "an", "the", "of", "in", "to", "for", "with", "and", "or", "by", "from", "on", "at"}

    def _clean_prefix(txt, lim):
        p = _trim_words(txt, lim).split()
        while len(p) > 1 and p[-1].lower().strip(".,:;-–—") in dangling:
            p.pop()
        return " ".join(p)

    seen = {}
    used_norm = set()
    for idx, ch in enumerate(chapters):
        base = re.sub(r"\s+", " ", str(ch.get("chapter_title") or f"Chapter {idx + 1}")).strip(" ,.;:-–—")
        norm = base.lower()
        if norm not in used_norm:
            used_norm.add(norm)
            seen[norm] = 1
            ch["chapter_title"] = _trim_words(base, 42)
            continue

        seen[norm] = seen.get(norm, 1) + 1
        occ = seen[norm]
        narr = str(ch.get("narration") or "")
        yr_m = re.search(r"\b(1[5-9]\d{2}|20[0-2]\d)\b", narr)
        cand = ""
        if yr_m and yr_m.group(1) not in base:
            cand = f"{_clean_prefix(base, 22)}: {yr_m.group(1)} Escalation"
        if not cand or cand.lower() in used_norm:
            suf = phase_suffixes[(occ - 2 + idx) % len(phase_suffixes)]
            cand = f"{_clean_prefix(base, 18)}: {suf}"
        if cand.lower() in used_norm:
            cand = f"{_clean_prefix(base, 26)} — Part {occ}"
        ch["chapter_title"] = _trim_words(cand, 42)
        used_norm.add(ch["chapter_title"].lower())
    return chapters


def _fallback_adaptive_script_v20(dossier):
    n_ch = dossier["target_chapters"]
    buckets = _slice_dossier_into_buckets(dossier, n_ch)
    arc_names = [
        "The Opening Mystery", "Hidden Origins", "The Secret Blueprint", "Escalation",
        "Behind Closed Doors", "Critical Countdown", "Point of No Return", "The Turning Point",
        "Inside The Crisis", "Hidden Revelations", "The Investigation", "Unanswered Questions",
        "Fallout & Cover-Up", "Declassified Legacy",
    ]
    chapters = []
    for i, slice_i in enumerate(buckets):
        ch_head = slice_i[0][0] if slice_i[0][0] != "Introduction" else arc_names[i % len(arc_names)]
        ch_title = _trim_words(ch_head, 36)
        raw_txt = " ".join(s for _, s in slice_i)
        words = raw_txt.split()
        if len(words) > 285:
            raw_txt = " ".join(words[:280]).rsplit(".", 1)[0] + "."
        if i == 0:
            narr = f"{dossier['hook_hint']}. {raw_txt}"
        elif i == n_ch - 1:
            narr = f"{raw_txt} Subscribe to {dossier['channel_name'].title()} and unlock the full illustrated collector's edition using the link below."
        else:
            narr = f"{raw_txt}"

        num_m = re.search(r"(\$[\d,]+(?:\s*(?:million|billion))?|\b\d{1,3}(?:,\d{3})+\b|\b\d+\s*(?:miles|feet|hours|days|years|men|bombs|minutes)\b)", raw_txt, re.I)
        stat_b = num_m.group(1).upper()[:18] if num_m else str(dossier["year"])
        chapters.append({
            "chapter_title": ch_title,
            "hook_top": _trim_words(ch_title, 22).upper(),
            "hook_sub": f"CHAPTER {i+1:02d} • {dossier['year']} • {dossier['location'][:16]}",
            "newspaper_headline": _trim_words(f"{ch_title}: {dossier['wiki_title']}", 42).upper(),
            "narration": narr,
            "polaroid_caption": f"CHAPTER {i+1:02d} • {dossier['wiki_title'][:26].upper()}",
            "stamp_line1": "DECLASSIFIED" if i % 2 == 0 else "TOP SECRET",
            "stamp_line2": f"CHAPTER {i+1:02d} • {dossier['year']}",
            "forensic_header": f"DOSSIER PART {i+1:02d} • {ch_title[:20].upper()}",
            "forensic_lines": [
                f"CHAPTER {i+1:02d}: {ch_title[:30].upper()}",
                f"LOCATION: {dossier['location'][:30]}",
                f"FACT: {_trim_words(slice_i[0][1], 40).upper()}",
            ],
            "split_left_label": f"ARCHIVE FILE {i+1}A",
            "split_right_label": f"EVIDENCE {i+1}B",
            "climax_stat_label": f"CHAPTER {i+1:02d} • {dossier['year']}",
            "climax_stat_big": stat_b,
            "climax_stat_sub": f"SECTOR: {dossier['location'][:26]}",
        })

    chapters = _dedupe_chapter_titles_v20(chapters)
    wt = dossier["wiki_title"].upper().split()
    raw_doc_t = f"{dossier['hook_hint']} ({dossier['year']} Full Documentary)"
    if len(raw_doc_t) > 92:
        raw_doc_t = f"{dossier['hook_hint']} ({dossier['year']})"
    return {
        "video_title": _clean_doc_title_v20(raw_doc_t, year=dossier["year"], max_c=92),
        "thumb_white": _trim_words(" ".join(wt[:-1]) if len(wt) > 1 else "THE SECRET OF", 18).upper(),
        "thumb_red": _trim_words(wt[-1] if wt else str(dossier["year"]), 14).upper(),
        "thumb_stamp": "CIA ARCHIVE" if dossier["mode"] == "behind_the_curtain" else "HISTORY UNSEALED",
        "thumb_pill": str(dossier["year"]),
        "thumb_teaser": "THE DECLASSIFIED ARCHIVAL FILE" if dossier["mode"] == "behind_the_curtain" else "FULL ARCHIVAL DOCUMENTARY",
        "video_queries_broll": [],
        "tags": ["history documentary", "full documentary", "us history", "cold war", "declassified", dossier["wiki_title"].lower(), str(dossier["year"])],
        "chapters": chapters,
    }


def build_longform_script_v20(dossier):
    n_ch = dossier["target_chapters"]
    fb = _fallback_adaptive_script_v20(dossier)
    if not (os.environ.get("GROQ_API_KEY", "").strip() or os.environ.get("GEMINI_API_KEY", "").strip()):
        fb["provider"] = "v20-deterministic-fallback"
        return fb

    sec_index = "\n".join(f"- {h}: {b[:220]}" for h, b in dossier["sections"][:18])
    _v100_dir = script_directive(dossier.get("v100_plan", {})) if dossier.get("v100_plan") else ""
    outline_prompt = (
        f"{_v100_dir}\n"
        f"CHANNEL: {dossier['channel_name']}\n"
        f"SUBJECT: {dossier['wiki_title']} ({dossier['year']})\n"
        f"LOCATION: {dossier['location']}\n"
        f"HOOK ANGLE: {dossier['hook_hint']}\n"
        f"EXACT CHAPTER COUNT REQUIRED: {n_ch}\n\n"
        f"VERIFIED WIKIPEDIA SECTION MAP:\n{sec_index}"
    )
    bp, prov = _call_llm_json_v20(OUTLINE_SYSTEM_PROMPT_V20, outline_prompt, timeout=50)
    if not bp or not isinstance(bp.get("outline"), list) or len(bp["outline"]) < max(3, n_ch - 2):
        fb["provider"] = "v20-deterministic-fallback"
        return fb

    outline = bp["outline"][:n_ch]
    while len(outline) < n_ch:
        outline.append({"chapter_title": fb["chapters"][len(outline)]["chapter_title"], "focus": "Verified turning point and aftermath."})

    buckets = _slice_dossier_into_buckets(dossier, n_ch)
    final_chapters = []
    prev_closing = ""
    for i in range(n_ch):
        slice_txt = " ".join(f"[{h}] {s}" for h, s in buckets[i])[:4200]
        ch_plan = outline[i]
        ch_prompt = (
            f"{_v100_dir}\n"
            f"DOCUMENTARY TITLE: {bp.get('video_title', fb['video_title'])}\n"
            f"CHANNEL: {dossier['channel_name']} | SUBJECT: {dossier['wiki_title']} ({dossier['year']})\n"
            f"CHAPTER {i+1} OF {n_ch}: {ch_plan.get('chapter_title', fb['chapters'][i]['chapter_title'])}\n"
            f"ANGLE: {ch_plan.get('focus', '')}\n"
            f"{'OPENING CHAPTER: Start immediately with an unforgettable cold-open hook!' if i == 0 else ''}"
            f"{'FINAL CHAPTER: Deliver an unforgettable conclusion & mention our official illustrated book in the description.' if i == n_ch - 1 else 'End with a smooth investigative hook into the next chapter.'}\n"
            f"{('PREVIOUS CHAPTER ENDED WITH: ' + prev_closing) if prev_closing else ''}\n\n"
            f"VERIFIED ARCHIVAL FACTS FOR THIS CHAPTER:\n{slice_txt}"
        )
        ch_res, ch_prov = _call_llm_json_v20(CHAPTER_SYSTEM_PROMPT_V20, ch_prompt, timeout=50)
        fb_ch = fb["chapters"][i]
        if ch_res and isinstance(ch_res, dict) and len(str(ch_res.get("narration", "")).split()) >= 110:
            for ck, cv in fb_ch.items():
                if not ch_res.get(ck):
                    ch_res[ck] = cv
            ch_res["narration"] = re.sub(r"[\[\]\*#_`]", "", str(ch_res["narration"])).strip()
            ch_res["chapter_title"] = _trim_words(ch_res["chapter_title"], 40)
            final_chapters.append(ch_res)
            prov = ch_prov or prov
        else:
            final_chapters.append(fb_ch)
        prev_closing = final_chapters[-1]["narration"][-220:]
        time.sleep(0.9)

    final_chapters = _dedupe_chapter_titles_v20(final_chapters)
    if final_chapters:
        last_narr = str(final_chapters[-1].get("narration", "")).strip()
        if "amazon" not in last_narr[-240:].lower():
            closing_book = (
                " Both of our official full-color illustrated collector's books — The Declassified Vault, available now in Paperback and Kindle, and History Unsealed — are waiting for you on Amazon. Tap both links in the description below to own the complete 172-page archive."
                if dossier.get("mode") == "behind_the_curtain"
                else " Both of our official full-color illustrated collector's books — History Unsealed, and our Cold War companion The Declassified Vault in Paperback and Kindle — are available now on Amazon. Tap both links in the description below to own the complete 172-page archive."
            )
            final_chapters[-1]["narration"] = (last_narr.rstrip() + closing_book).strip()
    res = {
        "video_title": _clean_doc_title_v20(bp.get("video_title") or fb["video_title"], year=dossier["year"], max_c=92),
        "thumb_white": _trim_words(bp.get("thumb_white") or fb["thumb_white"], 18).upper(),
        "thumb_red": _trim_words(bp.get("thumb_red") or fb["thumb_red"], 14).upper(),
        "thumb_stamp": _trim_words(bp.get("thumb_stamp") or fb["thumb_stamp"], 16).upper(),
        "thumb_pill": _trim_words(bp.get("thumb_pill") or fb["thumb_pill"], 15).upper(),
        "thumb_teaser": _trim_words(bp.get("thumb_teaser") or fb["thumb_teaser"], 36).upper(),
        "video_queries_broll": bp.get("video_queries_broll") or [],
        "tags": bp.get("tags") or fb["tags"],
        "chapters": final_chapters,
        "provider": prov or "v20-hybrid",
    }
    # Propagate viral miniature headline & teaser onto Chapter 1 so Frame-0 Cold Open matches the miniature!
    if res["chapters"]:
        res["chapters"][0]["thumb_white"] = res["thumb_white"]
        res["chapters"][0]["thumb_red"] = res["thumb_red"]
        res["chapters"][0]["thumb_pill"] = res["thumb_pill"]
        res["chapters"][0]["hook_teaser"] = res["chapters"][0].get("hook_teaser") or res["thumb_teaser"]
    tot_w = sum(len(c["narration"].split()) for c in res["chapters"])
    print(f"[V21 LONGFORM SCRIPT OK via {res['provider']}] '{res['video_title']}' | {n_ch} chapters | {tot_w} words (~{tot_w/150:.1f} min)")
    return res


def _estimate_runtime_sec(chapters):
    words = sum(len(str(c.get("narration", "")).split()) for c in chapters)
    # ~152 wpm (Christopher +3%) + per-chapter breaths + cold open + mid-roll break.
    return words / 152.0 * 60.0 + len(chapters) * 3.2 + 26.0


def _topup_script_to_floor(doc_script, dossier, floor_sec=RUNTIME_MIN_SEC + 30):
    """Honest 10-minute floor: append UNUSED verified dossier sentences (real sources),
    never fluff, never repeating a sentence already narrated."""
    chapters = doc_script.get("chapters") or []
    if not chapters:
        return doc_script
    est = _estimate_runtime_sec(chapters)
    if est >= floor_sec:
        return doc_script
    used_txt = " ".join(str(c.get("narration", "")) for c in chapters).lower()
    spare = []
    for _head, body in dossier.get("sections", []):
        clean = re.sub(r"\([^)]*\)|\[\d+\]", "", str(body))
        for s in re.split(r"(?<=[.!?])\s+", clean):
            s = s.strip()
            if 60 <= len(s) <= 260 and s[:48].lower() not in used_txt:
                spare.append(s)
    targets = chapters[:-1] if len(chapters) > 1 else chapters
    i = 0
    while est < floor_sec and spare:
        ch = targets[i % len(targets)]
        s = spare.pop(0)
        ch["narration"] = str(ch["narration"]).rstrip() + " " + s
        used_txt += " " + s.lower()
        est = _estimate_runtime_sec(chapters)
        i += 1
    print(f"[RUNTIME FLOOR] Verified-source top-up applied -> estimated {est / 60:.1f} min (policy floor 10 min).")
    return doc_script


def _apply_runtime_cap(results, total_ch, extra_sec, max_sec=RUNTIME_MAX_SEC):
    """HARD 50-minute ceiling: if the rendered film runs long, drop inner chapters
    (never the cold open, opening chapter, finale or book break) until it fits."""
    kept = list(range(total_ch))

    def projected(ks):
        return extra_sec + sum(results[k][1] for k in ks)

    if projected(kept) <= max_sec:
        return kept, False
    center = (total_ch - 1) / 2.0
    droppable = sorted((k for k in kept if k not in (0, total_ch - 1)), key=lambda k: abs(k - center))
    dropped = []
    for k in droppable:
        if projected(kept) <= max_sec:
            break
        kept.remove(k)
        dropped.append(k + 1)
    print(f"[RUNTIME CAP 50:00] Trimmed inner chapters {dropped} -> {projected(kept) / 60:.1f} min final cut.")
    return kept, True


def fmt_ts(sec):
    return f"{int(sec // 60):02d}:{int(sec % 60):02d}"


def _render_chapter_v20_job(job):
    """Parallel multi-core V21 CASE-BOARD Chapter Worker.

    Every 10–15s the semantic director understands the narrated idea (person, place,
    weapon, document, date...) and pins the matching visual; the red yarn grows beat
    to beat exactly like the owner-approved Hamada case-board montage reference.
    """
    idx, total_ch, ch, ch_ev, ch_videos, cfg, cdir = job
    os.makedirs(cdir, exist_ok=True)
    is_final = (idx == total_ch - 1)
    # Show sleek non-intrusive pinned Book note on Chapter 2 & Penultimate Chapter!
    show_banner = (idx == 1) or (idx == max(2, total_ch - 2) and not is_final)

    voice_mp3 = os.path.join(cdir, "voice.mp3")
    audio_m4a = os.path.join(cdir, "audio.m4a")
    ch_mp4 = os.path.join(cdir, f"ch{idx+1:02d}_case_board_1080p.mp4")

    v_dur, words = synthesize_voice_v15(
        ch["narration"], voice_mp3,
        voice=cfg["voice"], rate=cfg.get("voice_rate", "+2%"), pitch=cfg.get("voice_pitch", "-2Hz"),
    )
    # The case board takes a two-second breath (pin + paper) before narration begins.
    speech_off = 2.0
    outro_len = 4.2 if is_final else 0.0
    raw_d = speech_off + v_dur + (outro_len + 0.35 if is_final else 1.2)
    # Snap strictly to exact 24fps frame boundary so audio & video match across all chapters!
    tot_d = round(round(raw_d * 24) / 24.0, 4)

    # SEMANTIC VISUAL DIRECTOR: 10–15s beats, entity understanding, on-demand archival fetch.
    photo_pool = ch_ev.get("all_images") or ch_ev.get("images") or []
    beats, sfx_plan = plan_chapter_beats(
        words, speech_off, v_dur, tot_d, ch_ev, photo_pool, ch_videos,
        work_dir=cdir, chapter_idx=idx,
        allow_fetch=True, seed=ch_ev["year"],
    )
    if is_final:
        sfx_plan.append((tot_d - outro_len - 0.2, "stamp", 0.18, 0.50))

    mix_cinema_audio_v15(voice_mp3, tot_d, speech_off, audio_m4a, seed=ch_ev["year"] + idx * 19, sfx_plan=sfx_plan)
    # HISTORY UNSEALED CASE BOARD: pinned evidence, red yarn, torn-paper entity labels,
    # typewriter captions, source ledger note — Hamada's Case (Portfolio 2025) language.
    actual_d = render_case_board_chapter(
        ch_ev, ch, v_dur, words, audio_m4a, ch_mp4,
        beats=beats, video_clips=ch_videos, show_outro=is_final, show_midroll_ad=show_banner,
        qa_out=os.path.join(cdir, "case_board_qa.jpg"), speech_off=speech_off,
    )
    for tmpf in (voice_mp3, audio_m4a):
        try:
            if os.path.exists(tmpf):
                os.remove(tmpf)
        except Exception:
            pass
    gc.collect()
    return idx, ch_mp4, actual_d, ch["chapter_title"]


def main():
    cfg = json.load(open("channel_config.json"))
    # OWNER POLICY (2026-12-01): LONG-FORM IS CANCELLED. History Unsealed publishes
    # SHORTS ONLY (YouTube Shorts + Facebook Reels, each at its official dimensions).
    # This hard gate keeps the long-form renderer dead even if an old scheduler,
    # workflow_dispatch or cron-job.org job still fires it.
    if not cfg.get("youtube_policy", {}).get("longform_enabled", False):
        print("[LONG-FORM DISABLED] Owner cancelled long-form on 2026-12-01. "
              "Shorts-only policy is active: run run_daily_v20.py (YouTube Shorts + Facebook Reels). "
              "Set youtube_policy.longform_enabled=true in channel_config.json to revive this path.",
              flush=True)
        return
    ap = argparse.ArgumentParser()
    ap.add_argument("--topic", default="", help="Optional specific topic override")
    ap.add_argument("--chapters", type=int, default=0, help="0 = auto-adaptive (5-19 chapters -> 10-50 min; thin topics stay short, deep topics go long)")
    ap.add_argument("--workers", type=int, default=0, help="0 = auto parallel workers")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--work-dir", default="/tmp/v20_longform_work")
    args = ap.parse_args()

    requested_dry = args.dry_run or (os.environ.get("DRY_RUN", "false").lower() == "true")
    dry = force_dry_run(requested_dry)
    privacy = os.environ.get("PRIVACY_STATUS", "public").strip() or "public"
    if scheduled_build_is_held():
        print("[PUBLISH LOCK] Scheduled production is paused by policy. Manual QA builds only; zero publishing.", flush=True)
        return
    forced_ch = args.chapters or int(os.environ.get("TARGET_CHAPTERS", "0") or "0")
    workers = args.workers if args.workers > 0 else min(3, max(1, (os.cpu_count() or 2) - 1))
    os.makedirs(args.work_dir, exist_ok=True)
    # V100 launch safety: user approved the engine, but explicitly forbade any video launch before tomorrow.
    if not release_gate_allows(dry_run=dry):
        print("[V100] Production held cleanly; the next scheduled run will start after the release gate.")
        return

    print(f"=== {cfg['channel_name']} [V21 CASE BOARD — HAMADA MONTAGE / 10–50 MIN / DAILY 19:00 ET] (workers={workers}, dry_run={dry}) ===")
    write_living_chronicle_manifest(
        "state/living_chronicle_build_manifest.json", cfg["channel_name"],
        {"mode": "manual_qa" if dry else "production", "publish_locked": dry},
    )
    # Same-day UTC dedupe guard on scheduled runs (prevents cron-job.org + GitHub schedule double-upload!)
    today_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if (not dry) and (not (args.topic or "").strip()) and os.environ.get("GITHUB_EVENT_NAME") == "schedule":
        try:
            _hist = json.load(open("state/longform_log.json")) if os.path.exists("state/longform_log.json") else []
            if any(str(x.get("date", "")).startswith(today_utc) for x in _hist):
                print(f"[DAILY GUARD] Already published a Long-Form documentary today ({today_utc}) -> skipping duplicate cleanly.")
                return
        except Exception:
            pass
    topic_override_eff = args.topic or None
    used_winner_brief = False
    if not topic_override_eff and os.path.exists("state/v30_next_longform_brief.json"):
        try:
            _vb = json.load(open("state/v30_next_longform_brief.json", encoding="utf-8"))
            if not _vb.get("consumed") and _vb.get("wiki_or_topic_keyword"):
                topic_override_eff = _vb["wiki_or_topic_keyword"]
                used_winner_brief = True
                print(f"[V30 WINNER-CLONE] Auto-targeting viral Short topic: {topic_override_eff!r}", flush=True)
        except Exception:
            pass
    dossier = scout_deep_documentary_v20(cfg, topic_override=topic_override_eff, forced_chapters=forced_ch, work_dir=args.work_dir)
    v100_plan = build_episode_plan(
        dossier["wiki_title"], dossier["year"], "history_unsealed", args.work_dir,
        history_path="state/v100_narrative_history.json",
    )
    dossier["v100_plan"] = v100_plan
    dossier["v100_archive_first"] = True
    doc_script = build_longform_script_v20(dossier)
    doc_script = _topup_script_to_floor(doc_script, dossier)

    # V100 ARCHIVE-FIRST: many distinct exact-event cuts; stock atmosphere is a strictly capped fallback.
    vdir = os.path.join(args.work_dir, "real_videos_16x9")
    v100_clip_target = min(64, max(32, dossier["target_chapters"] * 3))
    real_videos = scout_real_videos_v20(
        dossier, doc_script, vdir, vertical=False,
        target_clips=v100_clip_target, dur_sec=11.5,
    )
    write_source_ledger(real_videos, "state/v100_source_ledger_last.json", v100_plan)

    all_imgs = dossier["images"]
    n_imgs = len(all_imgs)
    total_ch = len(doc_script["chapters"])

    # 🎨 PRIORITY #1 — DEDICATED AI-GENERATED IDEA-1 THUMBNAIL KEY-ART (runs FIRST while ZeroGPU FLUX.1 is 100% fresh!)
    _priority_ai_thumb_bg = os.path.join(args.work_dir, "v20_viral_thumb_1280x720.clean_bg.jpg")
    try:
        from pathlib import Path as _PThumb
        import thumbnail_v40_idea1 as _v40_tmod
        _thumb_topic_prompt = (
            f"{dossier.get('wiki_title', '')} ({dossier.get('year', '')}, {dossier.get('location', '')}) — "
            f"{doc_script.get('video_title', '')} {doc_script.get('thumb_white', '')} {doc_script.get('thumb_red', '')}"
        ).strip()
        _got_ai_bg = _v40_tmod.generate_idea1_keyart_gemini(
            _thumb_topic_prompt,
            cfg["channel_name"],
            _PThumb(_priority_ai_thumb_bg),
            aspect="16:9",
            allow_stock_fallback=False,
        )
        if _got_ai_bg and _got_ai_bg.exists():
            print(f"[PRIORITY #1 AI THUMBNAIL ART READY] {_got_ai_bg} (dedicated AI key-art!)", flush=True)
    except Exception as _ai_te:
        print(f"[PRIORITY #1 AI THUMBNAIL WARN] {_ai_te}", flush=True)

    # V100: reconstruction is LAST RESORT. Generate labeled AI hero scenes only when real archive coverage is genuinely thin.
    _v41_ch_pool = []
    if len(real_videos) < max(10, total_ch):
        try:
            import thumbnail_v40_idea1 as _v41_lf_mod
            _v41_ch_pool = _v41_lf_mod.generate_v41_chapter_hero_scenes(
                dossier, doc_script["chapters"], os.path.join(args.work_dir, "v41_chapter_scenes"), max_unique=5
            )
            print("[V100 RECONSTRUCTION] Sparse archive detected; generated scenes will be labeled DRAMATIC RECONSTRUCTION.", flush=True)
        except Exception as _v41_lfe:
            print(f"[V100 RECONSTRUCTION WARN] {_v41_lfe}", flush=True)
    else:
        print(f"[V100 ARCHIVE-FIRST] {len(real_videos)} verified moving clips found — inside-video AI reconstruction disabled.", flush=True)
    jobs = []
    for idx, ch in enumerate(doc_script["chapters"]):
        cdir = os.path.join(args.work_dir, f"ch_{idx+1:02d}")
        ch_imgs = [all_imgs[(idx * 2 + k) % n_imgs] for k in range(4)]
        ch_ev = dict(dossier)
        # The semantic director scores the FULL archival pool per beat, not just 4 photos.
        ch_ev["all_images"] = all_imgs
        if _v41_ch_pool:
            _n_p = len(_v41_ch_pool)
            ch_ev["v41_ai_scenes"] = [_v41_ch_pool[(idx + k) % _n_p] for k in range(min(3, _n_p))]
        ch_ev["images"] = ch_imgs
        ch_ev["display_date"] = f"CH {idx+1:02d} • {ch['chapter_title'][:22].upper()}"
        # Rotate real verified videos across chapters so every chapter stays fresh!
        if real_videos:
            # Pass the FULL verified clip pool to every chapter; the episode no-repeat registry
            # claims each clip exactly once, so no moving plate ever repeats across the film.
            ch_vids = list(real_videos)
        else:
            ch_vids = []
        jobs.append((idx, total_ch, ch, ch_ev, ch_vids, cfg, cdir))

    results = {}
    if workers > 1 and total_ch > 1:
        print(f"[PARALLEL V21 CASE-BOARD RENDER] Dispatching {total_ch} chapters across {workers} CPU workers...")
        with ProcessPoolExecutor(max_workers=workers) as ex:
            futs = [ex.submit(_render_chapter_v20_job, j) for j in jobs]
            for fut in as_completed(futs):
                idx, ch_mp4, actual_d, ch_title = fut.result()
                results[idx] = (ch_mp4, actual_d, ch_title)
                print(f"  [CHAPTER DONE] {idx+1:02d}/{total_ch:02d} '{ch_title}' -> {actual_d:.1f}s")
    else:
        for j in jobs:
            idx, ch_mp4, actual_d, ch_title = _render_chapter_v20_job(j)
            results[idx] = (ch_mp4, actual_d, ch_title)
            print(f"  [CHAPTER DONE] {idx+1:02d}/{total_ch:02d} '{ch_title}' -> {actual_d:.1f}s")

    # 🔥 BUILD FULL-SCREEN NARRATED MID-ROLL 2-BOOK COMMERCIAL BREAK (inserted right at halfway mark!)
    mid_idx = max(1, total_ch // 2)
    ad_dir = os.path.join(args.work_dir, "midroll_book_ad")
    os.makedirs(ad_dir, exist_ok=True)
    is_btc = (cfg["mode"] == "behind_the_curtain")
    ad_voice_txt = (
        "Enjoying this declassified investigation? Go deeper with our official collector's books, "
        "The Declassified Vault and History Unsealed. One hundred seventy-two full-color illustrated pages "
        "covering fifty hidden operations and historical turning points. "
        "The Declassified Vault is available right now on Amazon in Full-Color Paperback and Kindle, or read free with Kindle Unlimited. Grab both books using the Amazon links in the description below. "
        "Now, back to the investigation."
    ) if is_btc else (
        "Enjoying this deep historical investigation? Own the full collector's archive with our two official illustrated books, "
        "History Unsealed and The Declassified Vault. One hundred seventy-two full-color pages packed with fifty archival stories. "
        "Available right now on Amazon in Full-Color Paperback and Kindle, or read free with Kindle Unlimited. Grab both books using the Amazon links in the description below. "
        "Now, let's return to the story."
    )
    ad_mp3 = os.path.join(ad_dir, "ad_voice.mp3")
    ad_mp4 = os.path.join(ad_dir, "midroll_2book_commercial.mp4")
    ad_vdur, _ = synthesize_voice_v15(ad_voice_txt, ad_mp3, voice=cfg["voice"], rate="+4%", pitch="-1Hz")
    try:
        ad_actual_d = render_case_board_book_ad(
            cfg["mode"], cfg["channel_name"].upper(), ad_mp3, ad_vdur, ad_mp4, ad_dir, mix_cinema_audio_v15
        )
    except Exception as _ade:
        print(f"[CASE BOARD BOOK AD WARN — legacy commercial fallback] {_ade}", flush=True)
        render_midroll_book_commercial_16x9(cfg["mode"], cfg["channel_name"].upper(), ad_mp3, ad_vdur, ad_mp4, ad_dir)
        ad_actual_d = int(round(max(8.5, ad_vdur + 1.2) * 24)) / 24.0

    # 🔥 CASE-BOARD COLD OPEN: three evidence slaps + red yarn + CASE FILE card + UNSEALED stamp.
    chapter_mp4s, chapter_lines, srt_segments = [], [], []
    cursor_t = 0.0
    co_dur = 0.0
    try:
        co_mp4, co_dur, co_txt = render_case_board_cold_open(
            dossier, doc_script, cfg, os.path.join(args.work_dir, "case_board_cold_open"),
            synthesize_voice_v15, mix_cinema_audio_v15,
        )
        chapter_mp4s.append(co_mp4)
        chapter_lines.append("00:00 The Case File Opens")
        srt_segments.append((0.0, co_dur, co_txt))
        cursor_t += co_dur
    except Exception as _coe:
        print(f"[CASE BOARD COLD-OPEN WARN — trying V30 fallback] {_coe}", flush=True)
        try:
            from v30_motion_studio import render_v30_cold_open_16x9
            co_mp4, co_dur, co_txt = render_v30_cold_open_16x9(
                dossier, doc_script, cfg, os.path.join(args.work_dir, "v30_cold_open"), synthesize_voice_v15
            )
            chapter_mp4s.append(co_mp4)
            chapter_lines.append("00:00 Declassified Preview")
            srt_segments.append((0.0, co_dur, co_txt))
            cursor_t += co_dur
        except Exception as _coe2:
            print(f"[V30 COLD-OPEN WARN — continuing without cold-open] {_coe2}", flush=True)

    # 🔥 HARD 50-MINUTE CEILING (owner policy): trim inner chapters if the film runs long.
    kept_chapters, was_capped = _apply_runtime_cap(results, total_ch, cursor_t + ad_actual_d, RUNTIME_MAX_SEC)
    mid_idx = max(1, len(kept_chapters) // 2)

    # 🔥 ASSEMBLE MASTER MP4 + EXACT CLICKABLE YOUTUBE TIMELINE CHAPTERS (00:00 FORMAT!)
    for pos, idx in enumerate(kept_chapters):
        if pos == mid_idx:
            chapter_mp4s.append(ad_mp4)
            chapter_lines.append(f"{fmt_ts(cursor_t)} Official Illustrated Collector's Books (Available Now on Amazon)")
            cursor_t += ad_actual_d
        ch_mp4, actual_d, ch_title = results[idx]
        chapter_mp4s.append(ch_mp4)
        chapter_lines.append(f"{fmt_ts(cursor_t)} {ch_title}")
        srt_segments.append((cursor_t, cursor_t + actual_d, doc_script["chapters"][idx].get("narration", ch_title)))
        cursor_t += actual_d
    if cursor_t < RUNTIME_MIN_SEC:
        print(f"[RUNTIME POLICY WARN] Final cut {fmt_ts(cursor_t)} is under the 10-min floor — dossier was unusually thin.", flush=True)
    if cursor_t > RUNTIME_MAX_SEC + 1:
        raise RuntimeError(f"[RUNTIME POLICY] Final cut {fmt_ts(cursor_t)} exceeds the 50-min hard cap; refusing upload.")
    total_ch = len(kept_chapters)

    concat_txt = os.path.join(args.work_dir, "concat.txt")
    with open(concat_txt, "w") as f:
        for p in chapter_mp4s:
            f.write(f"file '{os.path.abspath(p)}'\n")
    master_mp4 = os.path.join(args.work_dir, "v20_cinema_master_1080p.mp4")
    # Stream-copy video (fast, lossless) + re-mux ONE seamless PTS-locked AAC audio stream (ZERO cumulative sync drift!)
    subprocess.run([
        FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", concat_txt,
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-ac", "2",
        "-af", "aresample=async=1:first_pts=0,loudnorm=I=-14:TP=-1.5:LRA=11",
        "-movflags", "+faststart", master_mp4,
    ], check=True)

    # 🔥 GENERATE V21 VIRAL HIGH-CTR REAL-ARCHIVAL MINIATURE (auto-selects real archival people/photos!)
    t_left, t_right = pick_best_thumb_photos(all_imgs)
    thumb_jpg = os.path.join(args.work_dir, "v20_viral_thumb_1280x720.jpg")
    generate_v20_thumbnail(
        t_left, t_right, cfg["channel_name"],
        doc_script["thumb_white"], doc_script["thumb_red"],
        doc_script["thumb_stamp"], thumb_jpg,
        center_pill=doc_script.get("thumb_pill"),
        teaser=doc_script.get("thumb_teaser"),
    )

    try:
        from PIL import Image as _PILImg
        if os.path.exists(thumb_jpg):
            _im500 = _PILImg.open(thumb_jpg).convert("RGB")
            _im500.save(thumb_jpg, "JPEG", quality=93, optimize=True, progressive=True, dpi=(500, 500))
    except Exception:
        pass
    _raw_yt_t = doc_script["video_title"].strip()
    yt_title = (_raw_yt_t[:76].rsplit(" ", 1)[0].rstrip(":,-— ") if len(_raw_yt_t) > 76 else _raw_yt_t)
    yt_title = re.sub(r"\s+(?:that|the|a|an|of|in|to|for|with|and|or|on|at|by|from|into)$", "", yt_title, flags=re.I).rstrip(":,-— ")
    sources_txt = "\n".join(s for s in dossier.get("sources", []) if s)
    yt_desc = (
        f"{cfg['description_footer']}\n\n"
        f"---\n"
        f"{yt_title}\n\n"
        f"{dossier['summary']}\n\n"
        f"CHAPTERS:\n" + "\n".join(chapter_lines) + "\n\n"
        f"Verified Archival Sources:\n{sources_txt}\n"
        f"Map cartography © Esri World Imagery Satellite.\n\n"
        f"{cfg.get('weekly_hashtags', '#HistoryDocumentary #ColdWar #USHistory #Declassified')} #{dossier['year']}"
    )

    if not dry:
        pub_at_iso = pick_us_prime_publish_at("history_unsealed") if privacy == "public" else None
        if pub_at_iso:
            print(f"[US PRIME ROTATION] Scheduling native YouTube go-live at {pub_at_iso} (HD pre-processing ready!)", flush=True)
        vid_id = upload_video_to_youtube(master_mp4, yt_title, yt_desc, doc_script["tags"], privacy=privacy, thumbnail_path=thumb_jpg, publish_at=pub_at_iso)
        print("[FACEBOOK REELS-ONLY] Documentary cross-post is disabled by owner policy.", flush=True)
        try:
            from podcast_rss_builder import publish_doc_to_podcast_rss
            publish_doc_to_podcast_rss(master_mp4, yt_title, yt_desc, duration_sec=cursor_t, video_id=vid_id)
        except Exception as _pe:
            print(f"[PODCAST RSS] Non-fatal export warning: {_pe}", flush=True)
        try:
            from v30_apex_engine import on_longform_published
            on_longform_published(
                brand="history_unsealed", video_id=vid_id, mp4_path=master_mp4, thumb_path=thumb_jpg,
                title=yt_title, summary=dossier.get("summary", ""), total_dur_sec=cursor_t,
                timed_segments=srt_segments, privacy=privacy, upload_wave1_teaser=False, publish_at_iso=pub_at_iso,
            )
        except Exception as _v30e:
            print(f"[V30 APEX HOOK WARN] {_v30e}", flush=True)
        os.makedirs("state", exist_ok=True)
        lf_p = "state/longform_log.json"
        hist = json.load(open(lf_p)) if os.path.exists(lf_p) else []
        hist.append({
            "id": dossier["id"], "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "title": yt_title, "chapters": total_ch, "duration": fmt_ts(cursor_t), "video_id": vid_id,
        })
        json.dump(hist[-3000:], open(lf_p, "w"), indent=2)
        if used_winner_brief:
            try:
                _vb = json.load(open("state/v30_next_longform_brief.json", encoding="utf-8"))
                _vb["consumed"] = True
                _vb["consumed_utc"] = datetime.now(timezone.utc).isoformat()
                _vb["consumed_video_id"] = vid_id
                json.dump(_vb, open("state/v30_next_longform_brief.json", "w", encoding="utf-8"), indent=2, ensure_ascii=False)
            except Exception:
                pass

        send_telegram(
            f"🎬🔥 <b>{cfg['channel_name']} [V21 CASE BOARD] — 16:9 Documentary LIVE!</b>\n\n"
            f"🏆 <b>{yt_title}</b>\n"
            f"⏱️ Duration: {fmt_ts(cursor_t)} ({total_ch} YouTube Chapters + Mid-Roll 2-Book Ad + Viral Split Thumb)\n"
            f"🧵 Montage: Hamada Case Board | 10–15s semantic beats | 10–50 min policy\n"
            f"🎞️ Real Videos: {len(real_videos)} Story-Locked Clips | AI: {doc_script['provider']}\n"
            f"▶️ https://www.youtube.com/watch?v={vid_id}\n"
            f"🔒 Privacy: <code>{privacy}</code>" + (f"\n⏰ US Prime Go-Live: <code>{pub_at_iso}</code>" if pub_at_iso else "")
        )
    else:
        print(f"[V21 CASE BOARD DRY RUN OK] {master_mp4} ({fmt_ts(cursor_t)}, {total_ch} chapters) | Thumb: {thumb_jpg}")
        print("YOUTUBE CHAPTERS:\n" + "\n".join(chapter_lines))


def _empire_v30_boost() -> str:
    try:
        from empire_brain_core import get_brain_prompt_boost
        return get_brain_prompt_boost()
    except Exception:
        return ""


if __name__ == "__main__":
    main()
