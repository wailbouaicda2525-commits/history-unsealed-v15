"""Channel-specific policy and manifest for HISTORY UNSEALED — THE CASE BOARD (v2).

Owner-approved 2026-12-01: montage design follows Hamada SR, "Hamada's Case
(Portfolio 2025)", Behance gallery 229543797 — a detective evidence wall.
Publishing unlocked by the owner: daily long-form only, 19:00 US Eastern,
10–50 minutes adaptive, random uncovered topics, duplicate protection ON.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

from supernova_core import publishing_enabled

SYSTEM_NAME = "HISTORY UNSEALED — THE CASE BOARD"
SYSTEM_VERSION = "2.0-hamada-case-board"

DESIGN: Dict[str, Any] = {
    "content_niche_unchanged": True,
    "language": "en",
    "canvas": "16:9",
    "archive_first": True,
    "reference": "Behance 229543797 — Hamada's Case (Portfolio 2025) by Hamada SR",
    "palette": ["concrete_charcoal", "case_sheet_ivory", "pushpin_red", "kraft_brown", "memo_yellow", "edison_amber"],
    "set_dressing": ["concrete_wall", "edison_bulb", "hanging_rope", "pinned_case_sheet", "coffee_ring"],
    "evidence_presentation": "taped_polaroid_print_slap_on",
    "montage_thread": "red_yarn_pin_to_pin_every_beat",
    "entity_labels": "torn_paper_hand_marker (PERSON/PLACE/WEAPON/DOCUMENT/DATE/ORG/NUMBER)",
    "annotations": "red_marker_circles_underlines",
    "chronology_rail": "left_pinned_tabs",
    "verified_source_margin": "right_pinned_kraft_note",
    "caption_style": "typewriter_torn_strip_word_synced_red",
    "semantic_beat_seconds": {"min": 10, "target": 12, "max": 15},
    "expert_or_talking_head": False,
    "picture_in_picture": False,
    "waveform": False,
    "reconstruction_label": "DRAMATIC RECONSTRUCTION",
    "sound_policy": "narration_first_pin_paper_marker_seal_clock",
    "youtube_policy": {
        "longform_only": True,
        "daily_publish_et": "19:00",
        "runtime_minutes": {"min": 10, "max": 50},
        "random_topic_selection": True,
        "topic_duplicate_protection": True,
    },
}


def write_living_chronicle_manifest(path: str | Path, channel: str, extra: Dict[str, Any] | None = None) -> str:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    data: Dict[str, Any] = {
        "system": SYSTEM_NAME,
        "version": SYSTEM_VERSION,
        "channel": channel,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "publishing_unlocked": publishing_enabled(),
        "design": DESIGN,
    }
    if extra:
        data["build"] = extra
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return str(p)
