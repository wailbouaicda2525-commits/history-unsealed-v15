"""
segment_director_v21.py — SEMANTIC VISUAL DIRECTOR (owner rule: every 10–15 seconds!)

The renderer must never show random footage. For EVERY 10–15 second narration beat this
director:
  1. Cuts the ms-aligned narration words into 10–15s beats (sentence-snapped).
  2. Understands WHAT the beat is talking about — PERSON / PLACE / WEAPON / DOCUMENT /
     DATE / ORGANIZATION / NUMBER (deterministic gazetteer + capitalization heuristics).
  3. Scores every available asset (archival photos + verified moving clips + satellite
     maps) against the beat's entities and picks the best semantic match.
  4. FETCHES a missing visual on demand (Wikipedia page image / Commons search for the
     exact person, document, weapon or place being narrated) with a strict per-chapter
     budget and on-disk cache.
  5. Falls back to an honest typed EVIDENCE CARD (typewriter index card / document page /
     satellite map with a red marker circle) so every beat still shows its idea.

Output: a beat plan consumed by case_board_renderer.py + a beat-locked SFX plan
(pin click, paper rip, marker highlight) + a persisted JSON audit per chapter.
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

UA = "HistoryUnsealedCaseBoard/2.0 (semantic-visual-director; documentary-engine)"

BEAT_MIN, BEAT_TARGET, BEAT_MAX = 10.0, 12.0, 15.0
FETCH_BUDGET_PER_CHAPTER = 8

# ---------------------------------------------------------------- gazetteers
MONTHS = (
    "January", "February", "March", "April", "May", "June", "July",
    "August", "September", "October", "November", "December",
)
TITLES = (
    "President", "General", "Captain", "Dr", "Doctor", "King", "Queen", "Senator",
    "Admiral", "Colonel", "Agent", "Director", "Professor", "Commander", "Lieutenant",
    "Sergeant", "Chairman", "Premier", "Chancellor", "Pope", "Tsar", "Emperor",
    "Secretary", "Governor", "Mayor", "Ambassador", "Marshal", "Major", "Pilot",
    "Engineer", "Detective", "Sheriff", "Chief", "Officer", "Nurse", "Sister",
)
WEAPONS = {
    "rifle", "pistol", "revolver", "musket", "bayonet", "carcano", "mannlicher",
    "kalashnikov", "colt", "luger", "grenade", "mortar", "howitzer", "cannon",
    "artillery", "machine gun", "flamethrower", "tank", "panzer", "sherman",
    "t-34", "tiger", "submarine", "u-boat", "torpedo", "depth charge", "missile",
    "icbm", "warhead", "nuclear bomb", "atomic bomb", "hydrogen bomb", "bomb",
    "bomber", "b-29", "b-17", "b-52", "lancaster", "stuka", "spitfire", "mustang",
    "zero", "fighter", "helicopter", "huey", "battleship", "destroyer",
    "aircraft carrier", "carrier", "warship", "dreadnought", "cruiser", "frigate",
    "zeppelin", "airship", "hindenburg", "radar", "sonar", "enigma", "v-2",
    "v2 rocket", "minuteman", "polaris", "silo", "gatling", "howitzer", "mine",
    "naval mine", "torpedo boat", "gunboat", "armored car", "halftrack",
}
DOCUMENTS = {
    "telegram", "cable", "letter", "memo", "memorandum", "report", "treaty",
    "constitution", "declaration", "diary", "journal", "transcript", "tape",
    "recording", "dossier", "file", "warrant", "affidavit", "testimony", "order",
    "directive", "resolution", "act", "bill", "charter", "pact", "agreement",
    "logbook", "log", "manifest", "passport", "visa", "blueprint", "patent",
    "photograph", "photo", "newspaper", "headline", "dispatch", "notebook",
    "ledger", "census", "ballot", "map", "chart", "certificate", "contract",
    "speech", "address", "broadcast", "interview", "confession", "autopsy",
    "inquest", "verdict", "indictment", "subpoena", "deposition", "wiretap",
}
ORGS = {
    "cia", "fbi", "nsa", "kgb", "nasa", "nato", "un", "unesco", "pentagon",
    "white house", "kremlin", "congress", "senate", "parliament", "wehrmacht",
    "luftwaffe", "raf", "us navy", "navy", "army", "marines", "air force",
    "coast guard", "secret service", "mi5", "mi6", "stasi", "gestapo", "ss",
    "red army", "continental army", "union army", "confederate army", "noaa",
    "faa", "ntsb", "fema", "cdc", "who", "imf", "world bank", "supreme court",
    "justice department", "state department", "war department", "treasury",
    "boeing", "lockheed", "grumman", "northrop", "spacex", "bell labs", "ibm",
    "rand corporation", "brookings", "smithsonian", "national archives",
    "library of congress", "british museum", "royal navy", "royal air force",
}
PLACE_SUFFIXES = {
    "city", "island", "bay", "harbor", "harbour", "river", "mountain", "mount",
    "street", "avenue", "plaza", "square", "base", "station", "airport",
    "canal", "dam", "bridge", "desert", "forest", "county", "coast", "gulf",
    "sea", "ocean", "lake", "fort", "camp", "valley", "cape", "peninsula",
    "strait", "reef", "atoll", "plateau", "canyon", "falls", "park", "yard",
    "depot", "arsenal", "shipyard", "observatory", "laboratory", "university",
    "hospital", "prison", "palace", "castle", "cathedral", "church", "tower",
}
PLACES_GAZ = {
    "dallas", "houston", "washington", "new york", "boston", "chicago",
    "san francisco", "los angeles", "pearl harbor", "hawaii", "normandy",
    "berlin", "moscow", "london", "paris", "tokyo", "hiroshima", "nagasaki",
    "vietnam", "korea", "cuba", "havana", "iran", "tehran", "egypt", "cairo",
    "rome", "pompeii", "vesuvius", "sicily", "atlantic", "pacific", "siberia",
    "ural", "alaska", "oklahoma", "texas", "utah", "nevada", "florida",
    "california", "virginia", "pentagon", "kremlin", "gettyburg", "gettysburg",
    "roanoke", "kitty hawk", "lakehurst", "promontory", "coloma", "howland",
    "pasadena", "cape canaveral", "canaveral", "superior", "erie", "bering",
    "midway", "guadalcanal", "iwo jima", "okinawa", "stalingrad", "kursk",
    "verdun", "somme", "ypres", "waterloo", "lexington", "concord", "yorktown",
    "appomattox", "antietam", "bull run", "shiloh", "vicksburg", "atlanta",
    "selma", "montgomery", "memphis", "detroit", "pittsburgh", "cleveland",
    "seattle", "portland", "denver", "phoenix", "miami", "new orleans",
    "philadelphia", "baltimore", "richmond", "charleston", "savannah",
    "amsterdam", "brussels", "vienna", "prague", "warsaw", "kyiv", "kiev",
    "st. petersburg", "leningrad", "volgograd", "murmansk", "sevastopol",
}
STOP_CAPS = {
    "The", "A", "An", "In", "On", "At", "By", "To", "Of", "And", "But", "Or",
    "When", "After", "Before", "During", "While", "As", "It", "Its", "This",
    "That", "These", "Those", "He", "She", "They", "We", "You", "His", "Her",
    "Their", "Our", "My", "I", "If", "Then", "So", "Yet", "For", "Nor", "Not",
    "No", "Yes", "What", "Why", "How", "Who", "Where", "Which", "There",
    "Here", "Now", "Today", "Tonight", "Yesterday", "Tomorrow", "One", "Two",
    "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "First",
    "Second", "Third", "Last", "Next", "Every", "Each", "All", "Some", "Many",
    "Most", "More", "Less", "Both", "Few", "Several", "World", "War", "Wars",
    "United", "States", "American", "America", "British", "Britain", "English",
    "German", "Germany", "French", "France", "Soviet", "Russian", "Russia",
    "Japanese", "Japan", "Chinese", "China", "Italian", "Italy", "European",
    "Europe", "Asian", "Asia", "African", "Africa", "North", "South", "East",
    "West", "New", "Old", "Great", "Little", "Big", "Long", "Short", "High",
    "Low", "Black", "White", "Red", "Blue", "Green", "Golden", "Silver",
    "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday",
    "Sunday", "Act", "Operation", "Project", "Program", "Mission", "Force",
    "Company", "Corps", "Group", "Team", "Unit", "Division", "Battalion",
    "Regiment", "Brigade", "Fleet", "Squadron", "Chapter", "Part", "Phase",
} | set(MONTHS)
WORD_STOP = {
    "the", "a", "an", "of", "in", "on", "at", "to", "for", "and", "or", "but",
    "was", "were", "is", "are", "be", "been", "with", "by", "from", "as",
    "that", "this", "it", "its", "his", "her", "their", "they", "he", "she",
    "we", "you", "i", "not", "no", "had", "has", "have", "would", "could",
    "should", "will", "shall", "may", "might", "must", "can", "do", "did",
    "does", "than", "then", "when", "while", "after", "before", "into",
    "over", "under", "about", "against", "between", "through", "during",
}

TYPE_PRIORITY = ["PERSON", "DOCUMENT", "WEAPON", "PLACE", "ORGANIZATION", "DATE", "NUMBER"]


# ---------------------------------------------------------------- text tools
def _words_text(words: Sequence[Dict[str, Any]]) -> str:
    return " ".join(str(w.get("w", w.get("word", ""))).strip() for w in words).strip()


def _toks(text: str) -> List[str]:
    return [t for t in re.findall(r"[a-z0-9][a-z0-9'\-]+", str(text).lower()) if t not in WORD_STOP and len(t) >= 3]


def _label_clean(text: str, max_c: int = 40) -> str:
    s = re.sub(r"\s+", " ", str(text)).strip(" ,.;:-–—\"'")
    return s[:max_c].rstrip(" ,.;:-–—")


def extract_entities(text: str, ev: Dict[str, Any]) -> List[Dict[str, str]]:
    """Deterministic entity extraction: PERSON / PLACE / WEAPON / DOCUMENT / DATE / ORG / NUMBER."""
    out: List[Dict[str, str]] = []
    seen = set()

    def add(typ: str, label: str):
        label = _label_clean(label)
        key = (typ, label.lower())
        if label and key not in seen and len(label) >= 2:
            seen.add(key)
            out.append({"type": typ, "label": label})

    raw = str(text)
    low = raw.lower()

    # DATE — years, month+day, clock times, decades.
    for m in re.finditer(r"\b(" + "|".join(MONTHS) + r")\s+(\d{1,2})(?:st|nd|rd|th)?(?:,\s*(\d{4}))?", raw):
        add("DATE", f"{m.group(1)[:3].upper()} {m.group(2)}" + (f" {m.group(3)}" if m.group(3) else ""))
    for m in re.finditer(r"\b(\d{1,2}):(\d{2})\s*(a\.m\.|p\.m\.|am|pm)?", raw, re.I):
        add("DATE", _label_clean(m.group(0)).upper())
    for m in re.finditer(r"\b(1[0-9]{3}|20[0-9]{2})s?\b", raw):
        add("DATE", m.group(0))
    # NUMBER — money, percentages, big counts, distances, casualties.
    for m in re.finditer(r"\$[\d,]+(?:\.\d+)?(?:\s*(?:million|billion|thousand))?", raw, re.I):
        add("NUMBER", _label_clean(m.group(0)).upper())
    for m in re.finditer(r"\b\d+(?:,\d{3})+(?:\s*(?:men|women|people|soldiers|sailors|troops|dead|killed|tons|miles|feet|yards|acres|dollars))?\b", raw):
        add("NUMBER", _label_clean(m.group(0)).upper())
    for m in re.finditer(r"\b\d+(?:\.\d+)?\s*(?:percent|%|million|billion|degrees|knots|mph|kilometers|miles|feet|tons|megatons|kilotons)\b", raw, re.I):
        add("NUMBER", _label_clean(m.group(0)).upper())

    # ORGANIZATION — gazetteer (word-boundary, multi-word first).
    for org in sorted(ORGS, key=len, reverse=True):
        if re.search(r"\b" + re.escape(org) + r"\b", low):
            add("ORGANIZATION", org.upper())

    # WEAPON — gazetteer.
    for wp in sorted(WEAPONS, key=len, reverse=True):
        if re.search(r"\b" + re.escape(wp) + r"\b", low):
            add("WEAPON", wp.upper())

    # DOCUMENT — named documents first ("Warren Report", "the Long Telegram"), then bare nouns.
    for m in re.finditer(r"\b([A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+){0,3})\s+(" + "|".join(sorted(DOCUMENTS, key=len, reverse=True)) + r")\b", raw):
        if m.group(1) not in STOP_CAPS or m.group(1) in {"Long", "Zimmermann", "Warren", "Atlantic", "Marshall"}:
            add("DOCUMENT", f"{m.group(1)} {m.group(2)}")
    for m in re.finditer(r"\b(?:Executive\s+Order|Order|Directive|Resolution|Act|Treaty|Pact)\s+(?:No\.?\s*)?(\d{1,5})\b", raw):
        add("DOCUMENT", _label_clean(m.group(0)))
    for doc in sorted(DOCUMENTS, key=len, reverse=True):
        if re.search(r"\b" + re.escape(doc) + r"\b", low):
            add("DOCUMENT", doc.upper())
            break  # one generic document noun is enough per beat

    # PLACE — dossier location, gazetteer, suffix patterns, preposition + capitalized token.
    loc = str(ev.get("location", "")).strip()
    if loc:
        loc_toks = set(_toks(loc))
        if loc_toks and loc_toks & set(_toks(raw)):
            add("PLACE", loc.upper())
    for pl in sorted(PLACES_GAZ, key=len, reverse=True):
        if re.search(r"\b" + re.escape(pl) + r"\b", low):
            add("PLACE", pl.upper())
    for m in re.finditer(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\s+(" + "|".join(sorted(PLACE_SUFFIXES, key=len, reverse=True)) + r")\b", raw):
        add("PLACE", f"{m.group(1)} {m.group(2)}".upper())
    for m in re.finditer(r"\b(?:in|at|from|near|across|over|inside|aboard|off)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\b", raw):
        cand = m.group(1)
        if cand.split()[0] not in STOP_CAPS and cand.lower() not in DOCUMENTS and cand.lower() not in WEAPONS:
            add("PLACE", cand.upper())

    # PERSON — titled names, then capitalized name runs (not sentence-start stopwords).
    for m in re.finditer(r"\b(" + "|".join(TITLES) + r")\.?\s+([A-Z][A-Za-z'\-]+(?:\s+[A-Z][A-Za-z'\-]+){0,2})", raw):
        add("PERSON", f"{m.group(1)} {m.group(2)}")
    tokens = raw.split()
    i = 0
    while i < len(tokens):
        tk = tokens[i].strip(".,;:!?\"'()")
        if re.match(r"^[A-Z][a-z'\-]+$", tk) and tk not in STOP_CAPS:
            run = [tk]
            j = i + 1
            while j < len(tokens):
                nx = tokens[j].strip(".,;:!?\"'()")
                if re.match(r"^[A-Z][a-z'\-]+$", nx) and (nx not in STOP_CAPS or len(run) >= 1 and nx in {"Jr", "Sr", "II", "III"}):
                    run.append(nx)
                    j += 1
                elif re.match(r"^[A-Z]\.$", nx):  # middle initial
                    run.append(nx)
                    j += 1
                else:
                    break
            if len(run) >= 2:
                name = " ".join(run)
                nl = name.lower()
                if not any(nl in g or g in nl for g in ORGS) and not any(g in nl for g in PLACES_GAZ):
                    add("PERSON", name)
            i = j
        else:
            i += 1

    # Stable priority ordering; EVENT fallback handled by caller.
    out.sort(key=lambda e: TYPE_PRIORITY.index(e["type"]) if e["type"] in TYPE_PRIORITY else 99)
    return out[:8]


# ---------------------------------------------------------------- beat cutting
def cut_beats(words: Sequence[Dict[str, Any]], speech_off: float, voice_dur: float,
              total_dur: float) -> List[Dict[str, Any]]:
    """Sentence-snapped 10–15s beats over the ms-aligned narration."""
    timed = []
    for w in words or []:
        t = str(w.get("w", w.get("word", ""))).strip()
        if not t:
            continue
        s = float(w.get("s", w.get("start", 0.0))) + speech_off
        e = float(w.get("e", w.get("end", s + 0.24))) + speech_off
        timed.append({"w": t, "s": s, "e": max(s + 0.05, e)})
    if not timed:
        return [{"start": speech_off, "end": max(speech_off + BEAT_TARGET, total_dur), "text": "", "words": []}]

    beats: List[Dict[str, Any]] = []
    cur: List[Dict[str, Any]] = []
    start = timed[0]["s"]
    for wd in timed:
        cur.append(wd)
        span = wd["e"] - start
        sentence_end = bool(re.search(r"[.!?][\"')\]]?$", wd["w"]))
        if (span >= BEAT_MIN and sentence_end) or span >= BEAT_MAX:
            beats.append({"start": start, "end": wd["e"], "words": cur})
            cur = []
            start = wd["e"]
    if cur:
        end = cur[-1]["e"]
        if beats and (end - cur[0]["s"]) < BEAT_MIN and (end - beats[-1]["start"]) <= BEAT_MAX + 2.5:
            beats[-1]["words"].extend(cur)
            beats[-1]["end"] = end
        else:
            beats.append({"start": start, "end": end, "words": cur})
    # Cover the chapter tail (outro breath) with the final beat.
    beats[0]["start"] = min(beats[0]["start"], speech_off)
    beats[-1]["end"] = max(beats[-1]["end"], total_dur)
    for b in beats:
        b["text"] = _words_text(b["words"])
    return beats


# ---------------------------------------------------------------- asset pool
def _asset_tokens(meta: str) -> set:
    meta = urllib.parse.unquote(str(meta))
    meta = re.sub(r"https?://", " ", meta)
    parts = re.split(r"[/\\_\-%.\s]+", meta.lower())
    out = set()
    for p in parts:
        p = p.strip("'\"()")
        if len(p) >= 3 and not p.isdigit() and p not in WORD_STOP and p not in {
            "jpg", "jpeg", "png", "webp", "svg", "gif", "mp4", "webm", "ogv",
            "thumb", "wikipedia", "commons", "wikimedia", "upload", "static",
            "images", "image", "files", "file", "www", "org", "com", "net",
            "https", "http", "html", "php", "index", "special", "filepath",
            "px", "src", "img", "photo", "photos", "pic", "pics", "the",
        }:
            out.add(p)
    return out


def build_asset_pool(ev: Dict[str, Any], photo_paths: Sequence[str],
                     clips: Sequence[Dict[str, Any]], extra_dirs: Sequence[str] = ()) -> List[Dict[str, Any]]:
    pool: List[Dict[str, Any]] = []
    manifest: Dict[str, str] = {}
    dirs = []
    for p in photo_paths:
        d = os.path.dirname(os.path.abspath(p))
        if d not in dirs:
            dirs.append(d)
    for d in list(dirs) + [str(x) for x in extra_dirs]:
        mp = os.path.join(d, "images_manifest.json")
        if os.path.exists(mp):
            try:
                manifest.update(json.load(open(mp, encoding="utf-8")))
            except Exception:
                pass
    for p in photo_paths:
        url = manifest.get(os.path.abspath(p)) or manifest.get(os.path.basename(p)) or ""
        pool.append({
            "kind": "photo", "path": str(p), "source_url": url,
            "tokens": _asset_tokens(os.path.basename(p) + " " + url),
            "info": {"source": "wikimedia_archival_photograph", "source_url": url,
                     "is_archival": True, "exact_story": True, "tag": os.path.basename(p)},
        })
    for c in clips or []:
        if not c.get("path"):
            continue
        meta = f"{c.get('tag', '')} {c.get('source_url', '')} {c.get('source', '')}"
        pool.append({
            "kind": "video", "path": str(c["path"]), "source_url": c.get("source_url", ""),
            "tokens": _asset_tokens(meta),
            "info": {"source": c.get("source", "archive"), "source_url": c.get("source_url", ""),
                     "is_archival": bool(c.get("is_archival")), "exact_story": bool(c.get("exact_story")),
                     "tag": c.get("tag", ""), "source_start_sec": c.get("source_start_sec"),
                     "reconstruction": bool(c.get("reconstruction", False))},
        })
    for mk in ("map_local", "map_macro"):
        m = ev.get(mk) or {}
        if m.get("path") and os.path.exists(str(m["path"])):
            pool.append({
                "kind": "map", "path": str(m["path"]), "source_url": "Esri World Imagery",
                "tokens": _asset_tokens(str(ev.get("location", ""))) | {"map", "satellite", "aerial", mk},
                "marker": {"px": m.get("px"), "py": m.get("py")},
                "info": {"source": "esri_world_imagery_satellite", "source_url": "https://www.esri.com/",
                         "is_archival": False, "exact_story": True, "tag": f"SATELLITE • {ev.get('location', '')}"},
            })
    return pool


AFFINITY = {
    "PERSON": {"portrait", "headshot", "president", "general", "officer", "crew", "staff", "admiral", "captain", "senator", "king", "queen", "premier", "chairman"},
    "DOCUMENT": DOCUMENTS,
    "WEAPON": {w.replace(" ", "") for w in WEAPONS} | {t for w in WEAPONS for t in w.split()},
    "PLACE": PLACE_SUFFIXES | {"map", "satellite", "aerial", "city", "skyline", "view", "panorama"},
    "ORGANIZATION": {"building", "headquarters", "hq", "agency", "bureau", "department", "capitol", "office"},
    "DATE": DOCUMENTS | {"newspaper", "headline", "press", "calendar", "clock"},
    "NUMBER": {"chart", "graph", "table", "statistics", "census", "data", "production", "factory", "plant"},
}


def score_asset(asset: Dict[str, Any], beat_text: str, entities: List[Dict[str, str]],
                ev: Dict[str, Any], used: Dict[str, int]) -> float:
    toks = asset["tokens"]
    if not toks:
        return 0.0
    score = 0.0
    bt = set(_toks(beat_text))
    for ei, ent in enumerate(entities):
        et = set(_toks(ent["label"]))
        hit = et & toks
        if hit:
            # The PRIMARY idea of the beat drives the visual; secondary ideas support it.
            score += (4.2 if ei == 0 else 2.4) * len(hit)
        aff = AFFINITY.get(ent["type"], set())
        if toks & aff:
            score += 0.9 if ei == 0 else 0.45
    score += 0.55 * len(bt & toks)
    yr = str(ev.get("year", ""))
    if yr and yr in asset.get("source_url", "") + asset.get("path", ""):
        score += 0.4
    if asset["kind"] == "map":
        if entities and entities[0]["type"] == "PLACE":
            score += 2.6
        elif any(e["type"] == "PLACE" for e in entities):
            score += 0.8
        else:
            score -= 1.2
    if asset["kind"] == "video":
        score += 0.35  # gentle motion preference when semantically equal
    if asset["info"].get("reconstruction"):
        score -= 2.0  # last resort only
    score -= 1.6 * used.get(asset["path"], 0)
    return score


def _realign_label(asset: Dict[str, Any], entities: List[Dict[str, str]],
                   fallback: Dict[str, str]) -> Dict[str, str]:
    """The torn-paper label must name EXACTLY what is pinned on the board."""
    if not entities:
        return fallback
    toks = asset.get("tokens", set())
    best, best_s = entities[0], -1.0
    for ei, ent in enumerate(entities):
        et = set(_toks(ent["label"]))
        s = 3.0 * len(et & toks) + (1.0 if toks & AFFINITY.get(ent["type"], set()) else 0.0)
        s += 0.6 if ei == 0 else 0.0
        if asset.get("kind") == "map" and ent["type"] == "PLACE":
            s += 2.0
        if s > best_s:
            best, best_s = ent, s
    return best


# ---------------------------------------------------------------- episode no-repeat registry
# Owner rule: LOTS of different photos, the SAME image must NEVER repeat across the whole
# film — even when the narration stays on one subject. A cross-chapter, cross-process
# registry (flock-guarded) claims every photo/clip/fetched-URL exactly once per episode.
try:
    import fcntl  # Linux (GitHub Actions + sandbox)
    _HAS_FLOCK = True
except Exception:  # pragma: no cover - non-POSIX fallback
    _HAS_FLOCK = False


def _registry_path(ev: Dict[str, Any], work_dir: str) -> str:
    ep = re.sub(r"[^a-z0-9]+", "_", str(ev.get("id") or ev.get("wiki_title") or "episode").lower()).strip("_")
    base = os.path.dirname(os.path.abspath(work_dir))  # episode dir = parent of ch_XX
    return os.path.join(base, f"director_used_{ep}.json")


def _reg_load(path: str):
    try:
        d = json.load(open(path, encoding="utf-8"))
        return set(d.get("paths", [])), set(d.get("urls", [])), int(d.get("map_uses", 0))
    except Exception:
        return set(), set(), 0


def _reg_claim(path: str, new_paths, new_urls, map_uses_add: int = 0):
    """Atomically merge claims; return (path_conflicts, url_conflicts) vs prior state."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    new_paths = [p for p in new_paths if p]
    new_urls = [u for u in new_urls if u]
    with open(path, "a+", encoding="utf-8") as f:
        if _HAS_FLOCK:
            fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        try:
            d = json.load(f)
        except Exception:
            d = {}
        paths = set(d.get("paths", []))
        urls = set(d.get("urls", []))
        mu = int(d.get("map_uses", 0))
        cp = [p for p in new_paths if p in paths]
        cu = [u for u in new_urls if u in urls]
        paths |= set(new_paths)
        urls |= set(new_urls)
        mu += map_uses_add
        f.seek(0)
        f.truncate()
        json.dump({"paths": sorted(paths), "urls": sorted(urls), "map_uses": mu}, f)
        f.flush()
        if _HAS_FLOCK:
            fcntl.flock(f, fcntl.LOCK_UN)
    return cp, cu


# ---------------------------------------------------------------- on-demand fetch
def _get_json(url: str, timeout: int = 12):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", errors="ignore"))


def fetch_entity_visual(entity: Dict[str, str], ev: Dict[str, Any], cache_dir: str,
                        manifest: Dict[str, str], exclude_urls=None) -> Optional[Dict[str, Any]]:
    """Fetch a fresh authentic visual for the narrated entity (Wikipedia → Commons).

    `exclude_urls` skips every image already used in this episode, so repeated fetches
    for the SAME person/document return DIFFERENT photos — variety even on one subject.
    """
    from PIL import Image
    from io import BytesIO

    exclude_urls = set(exclude_urls or [])
    os.makedirs(cache_dir, exist_ok=True)
    label = entity["label"]
    topic = str(ev.get("wiki_title", ""))
    urls: List[str] = []
    try:
        api = "https://en.wikipedia.org/api/rest_v1/page/summary/" + urllib.parse.quote(label.replace(" ", "_"))
        p = _get_json(api)
        if p.get("type") not in ("disambiguation",):
            u = (p.get("originalimage") or {}).get("source") or (p.get("thumbnail") or {}).get("source")
            if u and u not in exclude_urls:
                urls.append(u)
    except Exception:
        pass
    # Always also pull Commons candidates so a second/third fetch of the same entity
    # gets a different angle/detail rather than the same lead image.
    try:
        q = f"{label} {topic}".strip()
        api = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode({
            "action": "query", "generator": "search", "gsrsearch": f"filetype:bitmap {q}",
            "gsrnamespace": "6", "gsrlimit": "12", "prop": "imageinfo",
            "iiprop": "url|size|mime", "iiurlwidth": "1600", "format": "json",
        })
        data = _get_json(api)
        pages = sorted((data.get("query", {}).get("pages", {}) or {}).values(), key=lambda x: x.get("index", 99))
        for pg in pages:
            title = str(pg.get("title", "")).lower()
            if any(b in title for b in ("icon", "logo", "flag", "symbol", "map", "locator", "diagram", "signature", "seal", "coat")):
                continue
            for ii in pg.get("imageinfo", []):
                if ii.get("width", 0) >= 550 and ii.get("height", 0) >= 380:
                    u = ii.get("thumburl") or ii.get("url")
                    if u and u not in exclude_urls and u not in urls:
                        urls.append(u)
                        break
            if len(urls) >= 6:
                break
    except Exception:
        pass
    for u in urls[:5]:
        if u in exclude_urls:
            continue
        try:
            req = urllib.request.Request(u, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=15) as r:
                raw = r.read()
            im = Image.open(BytesIO(raw)).convert("RGB")
            w, h = im.size
            if w < 480 or h < 340 or max(w / h, h / w) > 2.6:
                continue
            fn = f"director_{re.sub(r'[^a-z0-9]+', '_', label.lower())[:40]}_{len(manifest)}.jpg"
            out_p = os.path.join(cache_dir, fn)
            im.save(out_p, "JPEG", quality=92)
            manifest[os.path.abspath(out_p)] = u
            mp = os.path.join(cache_dir, "images_manifest.json")
            json.dump(manifest, open(mp, "w", encoding="utf-8"), indent=1)
            time.sleep(0.3)
            return {
                "kind": "photo", "path": out_p, "source_url": u,
                "tokens": _asset_tokens(label + " " + u),
                "info": {"source": "director_fetched_archival_photograph", "source_url": u,
                         "is_archival": True, "exact_story": True, "tag": label},
                "fetched": True,
            }
        except Exception:
            continue
    return None


# ---------------------------------------------------------------- main planner
def _shares_idea(a: Dict[str, Any], b: Dict[str, Any], ent: Dict[str, str]) -> bool:
    et = set(_toks(ent.get("label", "")))
    return bool((a["tokens"] & et) or (b["tokens"] & et) or (a["tokens"] & b["tokens"]))


def plan_chapter_beats(words: Sequence[Dict[str, Any]], speech_off: float, voice_dur: float,
                       total_dur: float, ev: Dict[str, Any], photo_paths: Sequence[str],
                       clips: Sequence[Dict[str, Any]], work_dir: str, chapter_idx: int,
                       allow_fetch: bool = True, seed: int = 0) -> Tuple[List[Dict[str, Any]], List[Tuple]]:
    os.makedirs(work_dir, exist_ok=True)
    rng = np.random.default_rng(seed + chapter_idx * 101)
    beats = cut_beats(words, speech_off, voice_dur, total_dur)
    pool = build_asset_pool(ev, photo_paths, clips)
    cache_dir = os.path.join(work_dir, "director_cache")
    manifest: Dict[str, str] = {}
    mp = os.path.join(cache_dir, "images_manifest.json")
    if os.path.exists(mp):
        try:
            manifest.update(json.load(open(mp, encoding="utf-8")))
        except Exception:
            pass
    fetch_budget = FETCH_BUDGET_PER_CHAPTER if (allow_fetch and os.environ.get("DIRECTOR_FETCH", "1") != "0") else 0
    topic = str(ev.get("wiki_title", "THE RECORD"))
    sfx: List[Tuple] = []

    # Episode-wide no-repeat snapshot (other parallel chapters may add more; resolved at claim).
    reg_path = _registry_path(ev, work_dir)
    g_paths, g_urls, g_map = _reg_load(reg_path)
    used_paths: set = set()      # claimed within THIS chapter
    used_urls: set = set()
    local_map_uses = 0
    maps = [a for a in pool if a["kind"] == "map"]

    def fresh_candidates():
        return [a for a in pool if a["kind"] != "map" and a["path"] not in used_paths and a["path"] not in g_paths]

    def pick_fresh(ents, text, min_score, exclude_extra=None):
        ex = used_paths | g_paths | set(exclude_extra or [])
        cands = [a for a in pool if a["kind"] != "map" and a["path"] not in ex]
        if not cands:
            return None, -99.0
        ranked = sorted(cands, key=lambda a: score_asset(a, text, ents, ev, {}), reverse=True)
        top = ranked[0]
        s = score_asset(top, text, ents, ev, {})
        return (top, s) if s >= min_score else (None, s)

    def make_card(label_ent, b):
        keyphrase = " ".join(b["text"].split()[:11]).rstrip(".,;:")
        return {
            "kind": "card", "path": None, "card": {
                "card_type": label_ent["type"], "headline": label_ent["label"].upper(),
                "lines": [keyphrase, f"{topic} • {ev.get('year', '')}".strip(" •")],
            },
            "info": {"source": "typed_evidence_card", "is_archival": False, "exact_story": True,
                     "tag": f"{label_ent['type']} • {label_ent['label']}"},
            "marker": None,
        }

    for bi, b in enumerate(beats):
        ents = extract_entities(b["text"], ev)
        label_ent = ents[0] if ents else {"type": "EVENT", "label": _label_clean(topic, 38)}
        span = float(b["end"]) - float(b["start"])
        best, best_score = pick_fresh(ents, b["text"], 2.0)
        fetched = False
        if best is None and fetch_budget > 0 and ents:
            got = fetch_entity_visual(label_ent, ev, cache_dir, manifest, exclude_urls=g_urls | used_urls)
            fetch_budget -= 1
            if got:
                pool.append(got)
                s = score_asset(got, b["text"], ents, ev, {})
                if s >= 2.0:
                    best, best_score, fetched = got, s, True
        shot2 = None
        if best is not None:
            kind, path, info = best["kind"], best["path"], dict(best["info"])
            marker = best.get("marker")
            used_paths.add(path)
            if best.get("source_url"):
                used_urls.add(best["source_url"])
            card = None
            label_ent = _realign_label(best, ents, label_ent)
            # MID-BEAT SECOND SHOT: same idea, a DIFFERENT fresh photo — the owner wants the
            # picture to change even while the narration stays on one subject. Threshold 10.5s
            # so nearly every 10–15s beat swaps at its midpoint (a new picture every ~5–7s).
            if span >= 10.5:
                remaining = len(beats) - bi
                supply = [a for a in fresh_candidates() if a["path"] != path]
                if len(supply) > remaining:
                    second = sorted(
                        [a for a in supply if _shares_idea(a, best, label_ent)],
                        key=lambda a: score_asset(a, b["text"], ents, ev, {}), reverse=True)
                    if second:
                        s2 = score_asset(second[0], b["text"], ents, ev, {})
                        if s2 >= 1.5:
                            sa = second[0]
                            used_paths.add(sa["path"])
                            if sa.get("source_url"):
                                used_urls.add(sa["source_url"])
                            shot2 = {"kind": sa["kind"], "path": sa["path"], "info": dict(sa["info"]),
                                     "marker": sa.get("marker"), "entity": _realign_label(sa, ents, label_ent)}
        else:
            # PLACE beats may use a satellite map (reusable, but a different zoom/crop each time).
            if maps and ents and ents[0]["type"] == "PLACE":
                ma = maps[(g_map + local_map_uses) % len(maps)]
                local_map_uses += 1
                kind, path, info = "map", ma["path"], dict(ma["info"])
                marker = ma.get("marker")
                card = None
                b["map_variant"] = g_map + local_map_uses
                label_ent = _realign_label(ma, ents, label_ent)
            else:
                cd = make_card(label_ent, b)
                kind, path, info, marker, card = cd["kind"], cd["path"], cd["info"], cd["marker"], cd["card"]
        b.update({
            "kind": kind, "path": path, "info": info, "entity": label_ent,
            "entities": ents, "card": card, "marker": marker, "shot2": shot2,
            "score": round(best_score, 2), "fetched": fetched,
            "rot": float(rng.uniform(-1.5, 1.5)),
            "tape": int(rng.integers(0, 3)),
            "pin": {"x": 520 + (bi % 7) * 138 + int(rng.integers(-14, 14)),
                    "y": 208 + (bi % 2) * 16 + int(rng.integers(-5, 5))},
        })
        b.pop("words", None)
        t0 = float(b["start"])
        sfx.append((max(0.0, t0 - 0.04), "pin", 0.50, 0.30 + 0.4 * (bi % 2)))
        sfx.append((max(0.0, t0 - 0.10), "paper_rip", 0.11, 0.5))
        sfx.append((t0 + 0.42, "highlight", 0.085, 0.5))
        if shot2 is not None:
            mid = (float(b["start"]) + float(b["end"])) / 2.0
            sfx.append((mid - 0.05, "paper_rip", 0.10, 0.5))
            sfx.append((mid, "shutter", 0.14, 0.5))
        if bi == 0:
            sfx.append((t0 + 0.18, "stamp", 0.13, 0.55))

    # ---- Claim episode-wide; resolve any race with another parallel chapter ----
    claim_paths, claim_urls = [], []
    for b in beats:
        if b.get("path") and b["kind"] != "map":
            claim_paths.append(b["path"])
            if b["info"].get("source_url"):
                claim_urls.append(b["info"]["source_url"])
        s2 = b.get("shot2")
        if s2 and s2.get("path"):
            claim_paths.append(s2["path"])
            if s2["info"].get("source_url"):
                claim_urls.append(s2["info"]["source_url"])
    cp, cu = _reg_claim(reg_path, claim_paths, claim_urls, local_map_uses)
    if cp or cu:
        g_paths2, g_urls2, _ = _reg_load(reg_path)
        mine = {b["path"] for b in beats if b.get("path")} | {b["shot2"]["path"] for b in beats if b.get("shot2")}
        for b in beats:
            conflicted = (b.get("path") in cp) or (b["info"].get("source_url") in cu)
            if conflicted and b["kind"] != "map":
                alt, s = pick_fresh(b["entities"], b["text"], 2.0, exclude_extra=mine)
                if alt is not None and alt["path"] not in g_paths2:
                    b["kind"], b["path"], b["info"] = alt["kind"], alt["path"], dict(alt["info"])
                    b["marker"] = alt.get("marker")
                    b["entity"] = _realign_label(alt, b["entities"], b["entity"])
                    mine.add(alt["path"])
                    _reg_claim(reg_path, [alt["path"]], [alt["info"].get("source_url")], 0)
                else:
                    cd = make_card(b["entity"], b)
                    b["kind"], b["path"], b["info"], b["marker"], b["card"] = cd["kind"], cd["path"], cd["info"], cd["marker"], cd["card"]
            s2 = b.get("shot2")
            if s2 and (s2["path"] in cp or s2["info"].get("source_url") in cu):
                b["shot2"] = None  # drop the second shot rather than repeat an image

    audit = {
        "chapter": chapter_idx + 1, "beat_count": len(beats),
        "cadence_sec": [round(float(b["end"]) - float(b["start"]), 2) for b in beats],
        "entity_types": {}, "second_shots": sum(1 for b in beats if b.get("shot2")),
        "distinct_visuals": len({b["path"] for b in beats if b.get("path")} |
                                {b["shot2"]["path"] for b in beats if b.get("shot2")}),
        "beats": [{k: b.get(k) for k in ("start", "end", "text", "kind", "path", "entity", "entities", "score", "fetched", "info", "shot2")} for b in beats],
    }
    for b in beats:
        t = b["entity"]["type"]
        audit["entity_types"][t] = audit["entity_types"].get(t, 0) + 1
    try:
        json.dump(audit, open(os.path.join(work_dir, f"beat_plan_ch{chapter_idx + 1:02d}.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    except Exception:
        pass
    print(f"[DIRECTOR V21] ch{chapter_idx + 1:02d}: {len(beats)} beats | {audit['distinct_visuals']} distinct visuals | "
          f"{audit['second_shots']} mid-beat swaps | types={audit['entity_types']} | fetched={sum(1 for b in beats if b['fetched'])}", flush=True)
    return beats, sfx
