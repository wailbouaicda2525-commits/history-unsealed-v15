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
    'intitle:"Battle of"', 'intitle:"Siege of"', 'intitle:"Battle of the"',
    'intitle:"Naval battle"', 'intitle:"Bombardment of"', 'intitle:"Raid on"',
    'intitle:"Attack on"', 'intitle:"Fall of"', 'intitle:"Operation"',
    'intitle:"Campaign"', 'intitle:"Offensive"', 'intitle:"Landing"',
]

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


def _api(params: dict, timeout: int = 15):
    from scout_v15 import _get_json
    url = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(params)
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
def search_titles(query: str, rng: random.Random, want: int = 24) -> list:
    """Uniform random window inside the FULL result set (not just the first page)."""
    try:
        head = _api({"action": "query", "list": "search", "srsearch": query,
                     "srlimit": "1", "srinfo": "totalhits", "format": "json"})
        total = int(head.get("query", {}).get("searchinfo", {}).get("totalhits", 0))
        if total <= 0:
            return []
        offset = rng.randint(0, max(0, min(total, 9500) - want))
        data = _api({"action": "query", "list": "search", "srsearch": query,
                     "srlimit": str(want), "sroffset": str(offset), "format": "json"})
        hits = [h.get("title", "") for h in data.get("query", {}).get("search", [])]
        rng.shuffle(hits)
        return hits
    except Exception as e:
        print(f"[INFINITE] search warn '{query}': {e}", flush=True)
        return []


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


def supply_report() -> dict:
    """Live size of the reachable pool (title sweeps only — the crawl adds more)."""
    out = {}
    for q in ('intitle:"Battle of"', 'intitle:"Siege of"', 'intitle:"Operation"'):
        try:
            d = _api({"action": "query", "list": "search", "srsearch": q,
                      "srlimit": "1", "srinfo": "totalhits", "format": "json"})
            out[q] = int(d.get("query", {}).get("searchinfo", {}).get("totalhits", 0))
        except Exception:
            out[q] = None
    return out


if __name__ == "__main__":
    print(json.dumps(supply_report(), indent=2))
