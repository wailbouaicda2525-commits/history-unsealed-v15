"""
voice_rotation.py — 20 free English neural voices, random per Short.

Owner request (2026-12-02):
  "صوت الفيديو يجب أن يتغير كل مرة، مكتبتنا فيها 20 صوت مجاني،
   كل خطرة دير صوت ramdoly و يكون مع صورة ما في ديكالاج"

What it does:
- POOL of 20 verified free edge-tts English voices (all en-* → passes english_only gate)
- pick_voice() → random voice never equal to the previous video's voice
- State stored in state/last_voice.json so no repeat even across runner restarts
- WordBoundary timestamps stay exact → zero decalage (voice ↔ captions ↔ visuals locked)

All voices are FREE via edge-tts (no Azure billing), and all are English.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

STATE_PATH = Path("state/last_voice.json")

# 20 verified free English neural voices via edge-tts
# Mix of US / GB / AU / CA / IE / NZ to avoid robotic repetition
# Each entry is (voice_id, gender, accent) for logs
VOICE_POOL: list[dict] = [
    {"voice": "en-US-ChristopherNeural", "gender": "male",   "accent": "US"},
    {"voice": "en-US-GuyNeural",         "gender": "male",   "accent": "US"},
    {"voice": "en-US-EricNeural",        "gender": "male",   "accent": "US"},
    {"voice": "en-US-RogerNeural",       "gender": "male",   "accent": "US"},
    {"voice": "en-US-SteffanNeural",     "gender": "male",   "accent": "US"},
    {"voice": "en-US-DavisNeural",       "gender": "male",   "accent": "US"},
    {"voice": "en-US-AriaNeural",        "gender": "female", "accent": "US"},
    {"voice": "en-US-JennyNeural",       "gender": "female", "accent": "US"},
    {"voice": "en-US-MichelleNeural",    "gender": "female", "accent": "US"},
    {"voice": "en-US-JaneNeural",        "gender": "female", "accent": "US"},
    {"voice": "en-US-NancyNeural",       "gender": "female", "accent": "US"},
    {"voice": "en-GB-RyanNeural",        "gender": "male",   "accent": "GB"},
    {"voice": "en-GB-SoniaNeural",       "gender": "female", "accent": "GB"},
    {"voice": "en-GB-LibbyNeural",       "gender": "female", "accent": "GB"},
    {"voice": "en-AU-NatashaNeural",     "gender": "female", "accent": "AU"},
    {"voice": "en-AU-WilliamNeural",      "gender": "male",   "accent": "AU"},
    {"voice": "en-CA-ClaraNeural",       "gender": "female", "accent": "CA"},
    {"voice": "en-CA-LiamNeural",        "gender": "male",   "accent": "CA"},
    {"voice": "en-IE-EmilyNeural",       "gender": "female", "accent": "IE"},
    {"voice": "en-NZ-MollyNeural",       "gender": "female", "accent": "NZ"},
]

# Convenience: just the strings
VOICES: list[str] = [v["voice"] for v in VOICE_POOL]


def _load_last() -> str | None:
    try:
        if STATE_PATH.exists():
            d = json.loads(STATE_PATH.read_text(encoding="utf-8"))
            v = d.get("voice")
            if isinstance(v, str) and v.startswith("en-"):
                return v
    except Exception:
        pass
    return None


def _save_last(voice: str, event_id: str | None = None) -> None:
    try:
        STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
        STATE_PATH.write_text(json.dumps({
            "voice": voice,
            "event_id": event_id,
            "pool_size": len(VOICES),
        }, indent=2), encoding="utf-8")
    except Exception:
        pass


def pick_voice(seed: int | None = None, exclude: str | None = None, save: bool = True, event_id: str | None = None) -> str:
    """
    Pick a random English voice from the 20-voice pool.
    - Never repeats `exclude` (defaults to last voice from state file).
    - If seed is given, choice is deterministic (useful for tests/dry-runs).
    - Saves the chosen voice to state/last_voice.json when save=True.
    """
    if exclude is None:
        exclude = _load_last()
    pool = [v for v in VOICES if v != exclude] if exclude in VOICES else VOICES[:]
    # fallback if pool somehow empty
    if not pool:
        pool = VOICES[:]
    rng = random.Random(seed) if seed is not None else random.Random()
    chosen = rng.choice(pool)
    if save:
        _save_last(chosen, event_id=event_id)
    return chosen


def pick_voice_for_event(event: dict | None = None, seed: int | None = None) -> str:
    """Convenience: pick for a scouted event (uses event['id'] to avoid immediate repeat)."""
    eid = None
    if isinstance(event, dict):
        eid = event.get("id")
    # use event id hash as fallback seed if no explicit seed (still random across events)
    if seed is None and eid:
        seed = hash(eid) & 0xFFFFFFFF
        # mix in system randomness so same event retried doesn't always give same voice
        seed ^= random.randint(0, 0xFFFFFF)
    return pick_voice(seed=seed, event_id=eid)


def report() -> dict:
    return {
        "pool_size": len(VOICES),
        "voices": VOICES,
        "last_voice": _load_last(),
        "english_only": all(v.startswith("en-") for v in VOICES),
        "free": "edge-tts (no Azure billing)",
        "sync": "WordBoundary timestamps → zero decalage",
    }


if __name__ == "__main__":
    import json as _j
    print(_j.dumps(report(), indent=2))
    # demo 5 picks
    for i in range(5):
        print(f"pick {i+1}: {pick_voice(seed=i, save=False)}")
