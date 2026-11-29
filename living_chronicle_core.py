"""Channel-specific policy and manifest for HISTORY UNSEALED — LIVING CHRONICLE."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

from supernova_core import publishing_enabled

SYSTEM_NAME = "HISTORY UNSEALED — LIVING CHRONICLE"
SYSTEM_VERSION = "1.0-build"

DESIGN: Dict[str, Any] = {
    "content_niche_unchanged": True,
    "language": "en",
    "canvas": "16:9",
    "archive_first": True,
    "palette": ["ink_black", "parchment_ivory", "oxidized_crimson", "muted_teal", "archival_gray"],
    "central_evidence_window": True,
    "chronology_rail": "left",
    "verified_source_margin": "right",
    "caption_style": "english_serif_below_evidence",
    "expert_or_talking_head": False,
    "picture_in_picture": False,
    "waveform": False,
    "reconstruction_label": "DRAMATIC RECONSTRUCTION",
    "sound_policy": "narration_first_paper_camera_seal_clock",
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
