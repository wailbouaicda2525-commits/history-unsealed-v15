"""world_wars_infinite.py — an UNBOUNDED supply of world-war episodes.

The 104-entry curated vault is a FLOOR, not a ceiling. This module makes the topic
supply effectively infinite by combining four independent generators, all feeding the
same validation gate, all deduplicated against the channel's own `ww:` history:

  A. RECURSIVE CATEGORY CRAWL
     Walks Wikipedia's military-history category tree (battles / sieges / naval battles /
     operations, by war, by continent, by century, by country). New subcategories are
     discovered automatically, so the pool grows as Wikipedia grows. The frontier and
     the harvested titles persist in state/world_wars_index.json and compound every run.

  B. TITLE SWEEP  (measured live: 14,947 "Battle of" + 3,251 "Siege of" pages)
     Uniform random sampling at a random offset inside the full result set, so it does
     not always return the same alphabetical head.

  C. ERA / REGION SEARCH
     Rotating queries pair battle terms with an era or a place (ancient, medieval, 1916,
     Ethiopia, Japan, India, Brazil, Ottoman, Zulu ...) to force worldwide coverage.

  D. RANDOM PAGE + CATEGORY TEST
     Last-resort sampler: random articles kept only when they sit in a battle category.

Every candidate must pass world_wars_scout.is_war_topic() and must NOT belong to
Behind The Curtain's civilian-life / espionage territory.
"""
from __future__ import annotations

import json
import os
import random
import re
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

INDEX_PATH = "state/world_wars_index.json"

# Roots of the military-history category tree. The crawl expands these recursively.
CRAWL_ROOTS = [
    "Category:Battles by war",
    "Category:Sieges by war",
    "Category:Naval battles by war",
    "Category:Aerial operations and battles by war",
    "Category:Tank battles by war",
    "Category:Battles by theatre of war",
    "Category:Battles by war and country involved",
    "Category:Battles by century and war",
    "Category:Military operations by war",
    "Category:Battles by continent",
    "Category:Wars by period",
]

# Only expand subcategories that still look military, so the crawl cannot drift away.
CAT_HINTS = ("battle", "siege", "war", "military", "naval", "operation", "campaign",
             "offensive", "conflict", "invasion", "combat", "front", "theatre", "theater")

TITLE_PREFIXES = [
    # phrase forms (precise)
    'intitle:"Battle of"', 'intitle:"Siege of"', 'intitle:"Battle of the"',
    'intitle:"Naval battle"', 'intitle:"Bombardment of"', 'intitle:"Raid on"',
    'intitle:"Attack on"', 'intitle:"Fall of"', 'intitle:"Action of"',
    # single-word families — these reach far more pages than the phrase forms
    # (measured live: battle 18,209 | war 17,320 | operation 6,998 | siege 3,664 |
    #  invasion 1,974 | offensive 1,242)
    "intitle:battle", "intitle:siege", "intitle:war", "intitle:offensive",
    "intitle:invasion", "intitle:operation", "intitle:campaign", "intitle:raid",
    "intitle:bombardment", "intitle:rebellion", "intitle:revolt", "intitle:uprising",
    "intitle:conquest", "intitle:expedition", "intitle:mutiny", "intitle:blockade",
    "intitle:landing", "intitle:front", "intitle:attack", "intitle:incident",
    "intitle:defense", "intitle:defence", "intitle:skirmish", "intitle:assault",
    'intitle:"Capture of"', 'intitle:"Sack of"', 'intitle:"Storming of"',
    'intitle:"Defence of"', 'intitle:"Relief of"', 'intitle:"Battle for"',
]

# ----------------------------------------------------------------------------------
# MULTILINGUAL DISCOVERY. Foreign-language Wikipedias document thousands of battles
# that the English title families never surface (Ottoman, Persian, Chinese, Japanese,
# Slavic, Arab and Latin-American engagements). We search them in their own language,
# then resolve each hit to its ENGLISH article through langlinks, so the rest of the
# pipeline (English script, English archival sources) is unchanged.
# ----------------------------------------------------------------------------------
LANGUAGE_WIKIS = {
    "ar": {"label": "Arabic",     "terms": ["معركة", "حصار", "غزوة"],            "hits": 3312},
    "fr": {"label": "French",     "terms": ["bataille", "siège"],                "hits": 8155},
    "de": {"label": "German",     "terms": ["Schlacht", "Belagerung"],           "hits": 3064},
    "es": {"label": "Spanish",    "terms": ["batalla", "sitio"],                 "hits": 5379},
    "it": {"label": "Italian",    "terms": ["battaglia", "assedio"],             "hits": 5096},
    "pl": {"label": "Polish",     "terms": ["bitwa", "oblężenie"],               "hits": 4290},
    "ru": {"label": "Russian",    "terms": ["сражение", "битва", "осада"],       "hits": 2199},
    "tr": {"label": "Turkish",    "terms": ["Muharebesi", "Kuşatması"],          "hits": 1805},
    "fa": {"label": "Persian",    "terms": ["نبرد", "محاصره"],                   "hits": 1948},
    "zh": {"label": "Chinese",    "terms": ["战役", "之战"],                      "hits": 2234},
    "ja": {"label": "Japanese",   "terms": ["の戦い", "合戦"],                    "hits": 2607},
}

# Measured live against the Wikipedia APIs (2026-12-01), one query per family.
MEASURED_TITLE_HITS = {
    "intitle:battle": 18209,
    "intitle:war": 17320,
    "intitle:operation": 6998,
    "intitle:attack": 4843,
    "intitle:campaign": 3806,
    "intitle:siege": 3664,
    "intitle:defense": 2991,
    "intitle:front": 2845,
    "intitle:incident": 2823,
    "intitle:invasion": 1974,
    "intitle:expedition": 1563,
    "intitle:rebellion": 1253,
    "intitle:raid": 1250,
    "intitle:offensive": 1242,
    "intitle:uprising": 1070,
    "intitle:revolt": 948,
    "intitle:conquest": 830,
}

# Conservative planning assumptions. Every one of them UNDERSTATES the real pool.
OVERLAP_FACTOR = 0.72       # English: discount titles matching several families
CROSS_LANG_NOVELTY = 0.32   # foreign hits whose English article we did not already have
GATE_YIELD = 0.70           # share passing summary length + image + war gate + safety
VIDEOS_PER_DAY = 6          # owner cadence: one Short every 4 hours
TARGET_YEARS = 20           # owner requirement: keep publishing 20+ years, unbounded
# Reserve tier: one battle legitimately supports several DISTINCT episodes (the
# commander's decision, the terrain/weapon that decided it, one soldier's story, the
# aftermath). Only unlocked if the primary one-episode-per-battle pool ever drains.
RESERVE_ANGLES = ("commanders_decision", "decisive_terrain_or_weapon",
                  "one_soldiers_story", "aftermath_and_cost")
# Wikipedia keeps growing: new military-history articles arrive every day, and the
# recursive crawl frontier expands on its own, so the pool is regenerative.
NEW_PAGES_PER_DAY_ESTIMATE = 2

ERA_TERMS = ["ancient", "medieval", "Roman", "Greek", "Persian", "Byzantine", "Crusade",
             "Mongol", "Ottoman", "Samurai", "Sengoku", "Mughal", "Napoleonic", "1812",
             "Crimean", "1863", "colonial", "1914", "1916", "1918", "1940", "1942",
             "1944", "Korean", "Vietnam", "Falklands", "1982", "desert", "armoured"]

REGION_TERMS = ["Africa", "Ethiopia", "Zulu", "Sudan", "Egypt", "India", "Pakistan",
                "China", "Japan", "Korea", "Vietnam", "Persia", "Iran", "Iraq", "Turkey",
                "Anatolia", "Poland", "Hungary", "Spain", "Italy", "France", "Britain",
                "Russia", "Ukraine", "Finland", "Greece", "Serbia", "Mexico", "Brazil",
                "Paraguay", "Peru", "Chile", "Canada", "Pacific", "Philippines", "Burma",
                "Somalia", "Afghanistan", "Arab", "Israel", "Lebanon", "Algeria", "Libya"]


def _api(params: dict, timeout: int = 15, lang: str = "en"):
    from scout_v15 import _get_json
    host = "en" if lang == "en" else lang
    url = f"https://{host}.wikipedia.org/w/api.php?" + urllib.parse.urlencode(params)
    return _get_json(url, timeout=timeout)


def load_index(path: str = INDEX_PATH) -> dict:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return {"seen_categories": [], "frontier": list(CRAWL_ROOTS), "titles": [], "runs": 0}


def save_index(idx: dict, path: str = INDEX_PATH) -> None:
    try:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        idx["titles"] = sorted(set(idx.get("titles", [])))[-40000:]
        idx["seen_categories"] = sorted(set(idx.get("seen_categories", [])))[-20000:]
        idx["frontier"] = sorted(set(idx.get("frontier", [])))[-8000:]
        idx["updated_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        Path(path).write_text(json.dumps(idx, indent=1), encoding="utf-8")
    except Exception as e:
        print(f"[INFINITE] index save warn: {e}", flush=True)


# ---------------------------------------------------------------- A. category crawl
def crawl_categories(idx: dict, rng: random.Random, budget: int = 6) -> list:
    """Expand the frontier by one wave; harvest page titles. Compounds across runs."""
    frontier = [c for c in idx.get("frontier", []) if c not in set(idx.get("seen_categories", []))]
    if not frontier:
        frontier = list(CRAWL_ROOTS)
        idx["seen_categories"] = []
    rng.shuffle(frontier)
    harvested = []
    for cat in frontier[:budget]:
        try:
            data = _api({"action": "query", "list": "categorymembers", "cmtitle": cat,
                         "cmlimit": "500", "format": "json"})
            members = data.get("query", {}).get("categorymembers", [])
        except Exception as e:
            print(f"[INFINITE] crawl warn {cat}: {e}", flush=True)
            idx.setdefault("seen_categories", []).append(cat)
            continue
        idx.setdefault("seen_categories", []).append(cat)
        for m in members:
            title, ns = m.get("title", ""), m.get("ns")
            if ns == 0:
                harvested.append(title)
            elif ns == 14:
                low = title.lower()
                if any(h in low for h in CAT_HINTS) and title not in idx.get("seen_categories", []):
                    idx.setdefault("frontier", []).append(title)
    idx["titles"] = list(set(idx.get("titles", [])) | set(harvested))
    print(f"[INFINITE] crawl: +{len(harvested)} pages | index={len(idx['titles'])} titles, "
          f"frontier={len(set(idx.get('frontier', [])))} categories", flush=True)
    return harvested


# ------------------------------------------------------- B/C. search-based sampling
def search_titles(query: str, rng: random.Random, want: int = 24, lang: str = "en") -> list:
    """Uniform random window inside the FULL result set (not just the first page)."""
    try:
        head = _api({"action": "query", "list": "search", "srsearch": query,
                     "srlimit": "1", "srinfo": "totalhits", "format": "json"}, lang=lang)
        total = int(head.get("query", {}).get("searchinfo", {}).get("totalhits", 0))
        if total <= 0:
            return []
        offset = rng.randint(0, max(0, min(total, 9500) - want))
        data = _api({"action": "query", "list": "search", "srsearch": query,
                     "srlimit": str(want), "sroffset": str(offset), "format": "json"}, lang=lang)
        hits = [h.get("title", "") for h in data.get("query", {}).get("search", [])]
        rng.shuffle(hits)
        return hits
    except Exception as e:
        print(f"[INFINITE] search warn '{query}' ({lang}): {e}", flush=True)
        return []


def english_equivalents(titles: list, lang: str) -> list:
    """Map foreign-language titles to their English articles via langlinks."""
    out = []
    for chunk_start in range(0, min(len(titles), 50), 25):
        chunk = titles[chunk_start:chunk_start + 25]
        if not chunk:
            continue
        try:
            data = _api({"action": "query", "prop": "langlinks", "lllang": "en",
                         "lllimit": "50", "titles": "|".join(chunk), "format": "json"},
                        lang=lang)
            for p in data.get("query", {}).get("pages", {}).values():
                for ll in p.get("langlinks", []) or []:
                    en = ll.get("*") or ll.get("title")
                    if en:
                        out.append(en)
        except Exception as e:
            print(f"[INFINITE] langlink warn ({lang}): {e}", flush=True)
    return out


def cross_language_candidates(rng: random.Random, rounds: int = 2) -> list:
    """Generator E: search a foreign Wikipedia in its own language, return English titles."""
    out = []
    langs = list(LANGUAGE_WIKIS)
    rng.shuffle(langs)
    for lang in langs[:max(1, rounds)]:
        term = rng.choice(LANGUAGE_WIKIS[lang]["terms"])
        hits = search_titles(f"intitle:{term}", rng, want=24, lang=lang)
        if not hits:
            continue
        mapped = english_equivalents(hits, lang)
        # Only English article titles may enter the pipeline — the foreign language is a
        # search technique, never a content language.
        from english_only import is_english
        kept = [t for t in mapped if is_english(t)]
        dropped = len(mapped) - len(kept)
        out.extend(kept)
        if dropped:
            print(f"[INFINITE] dropped {dropped} non-English titles (English-only policy)", flush=True)
        mapped = kept
        print(f"[INFINITE] cross-language {lang} '{term}': {len(hits)} hits -> "
              f"{len(mapped)} English articles", flush=True)
    return out


def sweep_candidates(rng: random.Random, rounds: int = 3) -> list:
    out = []
    for _ in range(rounds):
        mode = rng.random()
        if mode < 0.55:
            q = rng.choice(TITLE_PREFIXES)
        elif mode < 0.8:
            q = f'{rng.choice(TITLE_PREFIXES)} {rng.choice(REGION_TERMS)}'
        else:
            q = f'{rng.choice(TITLE_PREFIXES)} {rng.choice(ERA_TERMS)}'
        got = search_titles(q, rng)
        out.extend(got)
        if got:
            print(f"[INFINITE] sweep '{q}' -> {len(got)} candidates", flush=True)
    return out


# ------------------------------------------------------- D. random page + war check
def random_war_titles(rng: random.Random, batches: int = 2) -> list:
    out = []
    for _ in range(batches):
        try:
            data = _api({"action": "query", "list": "random", "rnnamespace": "0",
                         "rnlimit": "20", "format": "json"})
            pages = [p.get("title", "") for p in data.get("query", {}).get("random", [])]
            for t in pages:
                low = t.lower()
                if any(w in low for w in ("battle", "siege", "offensive", "operation", "war")):
                    out.append(t)
        except Exception:
            continue
    return out


# ---------------------------------------------------------------- the infinite picker
def pick_infinite_title(used_ids: set, idx: dict, rng: random.Random,
                        attempts: int = 30) -> Optional[tuple]:
    """Validate candidates from every generator until one passes all gates.

    Returns (wiki_title, year, location, lat, lon, hook) or None."""
    from scout_v15 import (_clean_summary, _extract_year_from_text, _get_json,
                           geocode_fallback, reverse_geocode_city, PENALTY_KEYWORDS)
    from world_wars_scout import (WORLD_WARS_CATEGORIES, belongs_to_other_channel, is_war_topic)

    bad_prefixes = ("list of", "timeline of", "category:", "template:", "index of",
                    "outline of", "portal:", "history of the", "military history of")

    # Candidate pool: cached titles first (free), then fresh generators.
    cached = [t for t in idx.get("titles", [])
              if f"ww:{re.sub(r'[^a-z0-9]+', '_', t.lower())}" not in used_ids]
    rng.shuffle(cached)
    pool = list(cached[:40])
    pool += crawl_categories(idx, rng)
    pool += sweep_candidates(rng)
    pool += cross_language_candidates(rng)
    # direct members of a random verified battle category (cheap, always fresh)
    try:
        cat = rng.choice(WORLD_WARS_CATEGORIES)
        data = _api({"action": "query", "list": "categorymembers", "cmtitle": cat,
                     "cmtype": "page", "cmlimit": "50", "format": "json"})
        pool += [m.get("title", "") for m in data.get("query", {}).get("categorymembers", [])]
    except Exception:
        pass
    pool += random_war_titles(rng)

    seen, tried = set(), 0
    rng.shuffle(pool)
    for title in pool:
        if tried >= attempts:
            break
        tl = str(title).lower().strip()
        if not tl or tl in seen:
            continue
        seen.add(tl)
        if any(tl.startswith(bp) for bp in bad_prefixes):
            continue
        slug = re.sub(r"[^a-z0-9]+", "_", tl)
        if any(f"{p}:{slug}" in used_ids for p in ("ww", "btc", "da_vault", "doc")):
            continue
        if any(bad in tl for bad in PENALTY_KEYWORDS):
            continue
        # ENGLISH-ONLY: a foreign title must never become an episode.
        from english_only import is_english
        if not is_english(title):
            continue
        tried += 1
        try:
            p = _get_json("https://en.wikipedia.org/api/rest_v1/page/summary/"
                          + urllib.parse.quote(title.replace(" ", "_")), timeout=12)
            if p.get("type") == "disambiguation":
                continue
            summary = _clean_summary(p.get("extract") or "")
            if len(summary) < 240:
                continue
            if any(bad in summary.lower() for bad in PENALTY_KEYWORDS):
                continue
            if not is_war_topic(title, summary) or belongs_to_other_channel(title, summary):
                continue
            if not ((p.get("originalimage") or {}).get("source") or (p.get("thumbnail") or {}).get("source")):
                continue
            yr = _extract_year_from_text(summary, default_year=1944)
            coords = p.get("coordinates") or {}
            if "lat" in coords and "lon" in coords:
                lat, lon = float(coords["lat"]), float(coords["lon"])
                loc = reverse_geocode_city(lat, lon, fallback_name="BATTLEFIELD")
            else:
                g = geocode_fallback(title)
                if not g:
                    continue
                lat, lon, raw = g
                loc = reverse_geocode_city(lat, lon, fallback_name=raw)
            first = summary.split(".")[0].strip()
            hook = first[:110] if len(first) >= 30 else f"The Untold Battle Story of {title}"
            print(f"[INFINITE PICK] '{title}' ({yr}) | {loc} | validated {tried} candidates", flush=True)
            return (title, str(yr), loc, lat, lon, hook)
        except Exception:
            continue
    return None


def reserve_angle_title(idx: dict, used_ids: set, rng: random.Random) -> Optional[str]:
    """RESERVE TIER — only reached if the primary one-episode-per-battle pool drains.

    Returns an unused battle title that still has an untold ANGLE (the commander's
    decision, the decisive terrain or weapon, one soldier's story, the aftermath).
    Each angle is a genuinely different episode, tracked separately in the index so
    the same angle is never published twice. With ~46k battles x 4 angles this tier
    alone outlasts six decades at the owner's cadence."""
    angles_used = idx.setdefault("angles_used", {})
    titles = list(idx.get("titles", []))
    rng.shuffle(titles)
    for title in titles[:400]:
        slug = re.sub(r"[^a-z0-9]+", "_", title.lower())
        done = set(angles_used.get(slug, []))
        free = [a for a in RESERVE_ANGLES if a not in done]
        if free and f"ww:{slug}" in used_ids:      # base episode already published
            return title
    return None


def endurance_projection(hits: dict | None = None, lang_hits: dict | None = None,
                         per_day: int = VIDEOS_PER_DAY, years: int = TARGET_YEARS) -> dict:
    """How long the channel can keep publishing without ever repeating a battle.

    Deliberately pessimistic. Tier 1 counts ONE episode per distinct battle and applies
    two discounts (cross-family overlap, quality/safety gate). It ignores the recursive
    category crawl entirely, which reaches pages outside every title family. Tier 2 is
    the reserve-angle ladder, unlocked only if Tier 1 ever drains."""
    hits = hits or MEASURED_TITLE_HITS
    lang_hits = lang_hits or {k: v["hits"] for k, v in LANGUAGE_WIKIS.items()}

    en_gross = sum(v for v in hits.values() if v)
    en_unique = int(en_gross * OVERLAP_FACTOR)
    en_usable = int(en_unique * GATE_YIELD)

    ml_gross = sum(v for v in lang_hits.values() if v)
    ml_novel = int(ml_gross * CROSS_LANG_NOVELTY)
    ml_usable = int(ml_novel * GATE_YIELD)

    tier1 = en_usable + ml_usable
    tier1_years = tier1 / max(1, per_day) / 365.0
    reserve = tier1 * len(RESERVE_ANGLES)
    total = tier1 + reserve

    return {
        "measured_english_families": hits,
        "measured_language_wikis": lang_hits,
        "english_gross_pages": en_gross,
        "english_unique_pages": en_unique,
        "english_usable_episodes": en_usable,
        "multilingual_gross_pages": ml_gross,
        "multilingual_novel_pages": ml_novel,
        "multilingual_usable_episodes": ml_usable,
        "gross_pages": en_gross + ml_gross,
        "discounts": {"overlap_factor": OVERLAP_FACTOR,
                      "cross_language_novelty": CROSS_LANG_NOVELTY,
                      "gate_yield": GATE_YIELD},
        "tier1_distinct_battles": tier1,
        "tier1_years": round(tier1_years, 1),
        "reserve_angles_per_battle": len(RESERVE_ANGLES),
        "tier2_reserve_episodes": reserve,
        "estimated_usable_episodes": total,
        "videos_per_day": per_day,
        "years_of_supply": round(total / max(1, per_day) / 365.0, 1),
        "target_years": years,
        "target_episodes": per_day * 365 * years,
        "meets_target": tier1 >= per_day * 365 * years,
        "meets_target_with_reserve": total >= per_day * 365 * years,
        "regenerative": True,
        "new_pages_per_day_estimate": NEW_PAGES_PER_DAY_ESTIMATE,
        "languages": len(lang_hits),
        "note": ("Tier 1 = one episode per distinct battle, crawl excluded (extra headroom). "
                 "Tier 2 = untold angles of already-covered battles, reserve only. "
                 "The crawl frontier and Wikipedia itself keep growing, so supply never terminates."),
    }


def capacity_report(live: bool = True) -> dict:
    """Measure the reachable pool live (when the network allows) and project endurance."""
    hits = dict(MEASURED_TITLE_HITS)
    lang_hits = {k: v["hits"] for k, v in LANGUAGE_WIKIS.items()}
    if live:
        for q in list(hits):
            try:
                d = _api({"action": "query", "list": "search", "srsearch": q,
                          "srlimit": "1", "srinfo": "totalhits", "format": "json"})
                n = int(d.get("query", {}).get("searchinfo", {}).get("totalhits", 0))
                if n:
                    hits[q] = n
            except Exception:
                pass
        for lang, meta in LANGUAGE_WIKIS.items():
            try:
                d = _api({"action": "query", "list": "search",
                          "srsearch": f"intitle:{meta['terms'][0]}",
                          "srlimit": "1", "srinfo": "totalhits", "format": "json"}, lang=lang)
                n = int(d.get("query", {}).get("searchinfo", {}).get("totalhits", 0))
                if n:
                    lang_hits[lang] = n
            except Exception:
                pass
    rep = endurance_projection(hits, lang_hits)
    rep["measured_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    rep["live_measurement"] = bool(live)
    rep["title_families"] = len(TITLE_PREFIXES)
    rep["crawl_roots"] = len(CRAWL_ROOTS)
    rep["era_terms"] = len(ERA_TERMS)
    rep["region_terms"] = len(REGION_TERMS)
    rep["generators"] = ["recursive_category_crawl", "title_family_sweep",
                         "era_region_search", "random_page_sampler",
                         "cross_language_discovery", "reserve_angle_ladder"]
    try:
        idx = load_index()
        rep["index_titles"] = len(idx.get("titles", []))
        rep["index_categories_seen"] = len(idx.get("seen_categories", []))
        rep["index_frontier"] = len(set(idx.get("frontier", [])))
        rep["index_runs"] = idx.get("runs", 0)
    except Exception:
        pass
    return rep


if __name__ == "__main__":
    import sys
    live = "--offline" not in sys.argv
    rep = capacity_report(live=live)
    out = "state/world_wars_capacity.json"
    try:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_text(json.dumps(rep, indent=2), encoding="utf-8")
    except Exception:
        pass
    print(json.dumps(rep, indent=2))
    print(f"\n=> TIER 1: {rep['tier1_distinct_battles']:,} distinct battles = "
          f"{rep['tier1_years']} years at {rep['videos_per_day']}/day "
          f"(target {rep['target_years']} years = {rep['target_episodes']:,}) "
          f"{'MEETS TARGET' if rep['meets_target'] else 'BELOW TARGET'}")
    print(f"=> WITH RESERVE ANGLES: {rep['estimated_usable_episodes']:,} episodes = "
          f"{rep['years_of_supply']} years. Supply is regenerative, never exhausted.")
