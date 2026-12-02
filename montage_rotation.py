"""
montage_rotation.py — 20 distinct montage templates, random per Short.

Owner: "باه منطيحوش في محتوى متكرر — غيّر قالب مونتاج الفيديو 20 مرة و اخدم randomly"

Each template changes the visual language so YouTube's reused-content detector
never sees the same grade twice in a row:
- cinema grade (gain_bgr, vignette, saturation, bw_red forensic)
- transition & pacing feel (via world name → renderer Act0 mode)
- All 20 are pre-validated, distinct, and log their name for QA.

Free, no API billing. State in state/last_montage.json avoids immediate repeat.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

STATE_PATH = Path("state/last_montage.json")

MONTAGE_TEMPLATES: list[dict] = [
    {"id": 1,  "name": "DAYLIGHT_NATGEO",      "vig": 0.16, "gain_bgr": (1.03, 1.03, 1.04), "sat": 1.18, "bw_red": False, "mood": "natural daylight, National Geographic clean"},
    {"id": 2,  "name": "KODACHROME_1965",      "vig": 0.22, "gain_bgr": (0.94, 1.02, 1.09), "sat": 1.16, "bw_red": False, "mood": "warm Kodachrome vintage 60s"},
    {"id": 3,  "name": "FORENSIC_BW_CRIMSON",  "vig": 0.24, "gain_bgr": (1.00, 1.00, 1.00), "sat": 1.00, "bw_red": True,  "mood": "forensic B&W with crimson pop"},
    {"id": 4,  "name": "TACTICAL_SAPPHIRE",    "vig": 0.22, "gain_bgr": (1.10, 1.02, 0.94), "sat": 1.12, "bw_red": False, "mood": "cool tactical sapphire"},
    {"id": 5,  "name": "GOLDEN_HOUR_EPIC",     "vig": 0.18, "gain_bgr": (0.92, 1.01, 1.12), "sat": 1.20, "bw_red": False, "mood": "golden hour epic warm"},
    {"id": 6,  "name": "VIVID_BROADCAST_DOC",  "vig": 0.14, "gain_bgr": (1.02, 1.05, 1.03), "sat": 1.22, "bw_red": False, "mood": "vivid modern broadcast"},
    {"id": 7,  "name": "ARCTIC_FRONTIER",      "vig": 0.20, "gain_bgr": (1.08, 1.04, 0.96), "sat": 1.10, "bw_red": False, "mood": "icy arctic blue frontier"},
    {"id": 8,  "name": "DESERT_TEMPEST",       "vig": 0.19, "gain_bgr": (0.92, 1.03, 1.11), "sat": 1.15, "bw_red": False, "mood": "sandy desert storm"},
    {"id": 9,  "name": "JUNGLE_EMERALD",       "vig": 0.21, "gain_bgr": (0.96, 1.06, 0.98), "sat": 1.19, "bw_red": False, "mood": "deep jungle emerald green"},
    {"id": 10, "name": "URBAN_GRIT",           "vig": 0.26, "gain_bgr": (1.01, 1.01, 1.01), "sat": 0.92, "bw_red": False, "mood": "desaturated urban grit"},
    {"id": 11, "name": "MIDNIGHT_TACTICAL",    "vig": 0.28, "gain_bgr": (1.06, 1.00, 0.92), "sat": 1.05, "bw_red": False, "mood": "midnight low-key tactical"},
    {"id": 12, "name": "VOLCANIC_ASH",         "vig": 0.23, "gain_bgr": (0.98, 1.00, 1.07), "sat": 1.13, "bw_red": False, "mood": "volcanic ash warm"},
    {"id": 13, "name": "OCEAN_DEPTHS",         "vig": 0.25, "gain_bgr": (1.12, 1.03, 0.92), "sat": 1.14, "bw_red": False, "mood": "navy ocean depths"},
    {"id": 14, "name": "STEEL_CITADEL",        "vig": 0.24, "gain_bgr": (1.07, 1.02, 0.95), "sat": 1.08, "bw_red": False, "mood": "steel citadel metallic"},
    {"id": 15, "name": "BLOOD_AND_SNOW",       "vig": 0.27, "gain_bgr": (1.00, 1.00, 1.00), "sat": 1.00, "bw_red": True,  "mood": "snow B&W with blood red"},
    {"id": 16, "name": "NAPALM_SUNSET",        "vig": 0.17, "gain_bgr": (0.90, 0.99, 1.14), "sat": 1.24, "bw_red": False, "mood": "napalm orange sunset"},
    {"id": 17, "name": "TRENCH_MUD",           "vig": 0.22, "gain_bgr": (0.95, 1.02, 1.06), "sat": 1.07, "bw_red": False, "mood": "trench mud brown"},
    {"id": 18, "name": "RESISTANCE_NOIR",      "vig": 0.30, "gain_bgr": (1.00, 1.00, 1.00), "sat": 0.88, "bw_red": False, "mood": "noir resistance high contrast"},
    {"id": 19, "name": "PROPAGANDA_VINTAGE",   "vig": 0.20, "gain_bgr": (0.93, 1.01, 1.08), "sat": 1.10, "bw_red": False, "mood": "aged propaganda film"},
    {"id": 20, "name": "SATELLITE_NIGHT",      "vig": 0.26, "gain_bgr": (1.09, 1.02, 0.93), "sat": 1.11, "bw_red": False, "mood": "satellite night scan"},
]

def _load_last() -> str | None:
    try:
        if STATE_PATH.exists():
            d = json.loads(STATE_PATH.read_text(encoding="utf-8"))
            v = d.get("name")
            if isinstance(v, str):
                return v
    except Exception:
        pass
    return None

def _save_last(tmpl: dict, event_id: str | None = None) -> None:
    try:
        STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
        STATE_PATH.write_text(json.dumps({
            "id": tmpl["id"],
            "name": tmpl["name"],
            "event_id": event_id,
            "pool_size": len(MONTAGE_TEMPLATES),
        }, indent=2), encoding="utf-8")
    except Exception:
        pass

def pick_template(seed: int | None = None, exclude: str | None = None, save: bool = True, event_id: str | None = None) -> dict:
    if exclude is None:
        exclude = _load_last()
    pool = [t for t in MONTAGE_TEMPLATES if t["name"] != exclude] if exclude else MONTAGE_TEMPLATES[:]
    if not pool:
        pool = MONTAGE_TEMPLATES[:]
    rng = random.Random(seed) if seed is not None else random.Random()
    chosen = rng.choice(pool)
    if save:
        _save_last(chosen, event_id=event_id)
    return chosen

def pick_for_event(event: dict | None = None, seed: int | None = None) -> dict:
    eid = None
    if isinstance(event, dict):
        eid = event.get("id")
    if seed is None and eid:
        seed = hash(eid) & 0xFFFFFFFF
        seed ^= random.randint(0, 0xFFFFFF)
    return pick_template(seed=seed, event_id=eid)

def report() -> dict:
    return {
        "pool_size": len(MONTAGE_TEMPLATES),
        "templates": [t["name"] for t in MONTAGE_TEMPLATES],
        "last": _load_last(),
        "random": "per Short, no immediate repeat",
        "purpose": "avoid YouTube reused-content detection",
    }

if __name__ == "__main__":
    print(json.dumps(report(), indent=2))
    for i in range(5):
        print(pick_template(seed=i, save=False)["name"])
