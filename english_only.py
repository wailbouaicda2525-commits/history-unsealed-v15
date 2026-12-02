"""english_only.py — the channel publishes ENGLISH content, always.

Owner rule: "محتوى بالإنجليزية هدا هو الاهم" — the content itself must be English.

Discovery may consult 11 foreign-language Wikipedias (that is only a SEARCH technique:
every hit is resolved to its English article through langlinks). Nothing non-English may
ever reach the narration, the on-screen captions, the poster copy, the title, the
description or the tags.

This module is the hard gate. It is deliberately cheap and offline so it can run inside
every publish, and inside the test suite.

    from english_only import assert_english, is_english
    assert_english(script["narration"], "narration")      # raises NonEnglishContent
"""
from __future__ import annotations

import re
import unicodedata

CONTENT_LANGUAGE = "en"
VOICE_LANGUAGE_PREFIX = "en-"

# Scripts that must never appear in published content. Latin (including accented Latin
# used by real place names: Königgrätz, Sébastopol, Łódź) is fine.
FORBIDDEN_RANGES = [
    (0x0600, 0x06FF, "Arabic"),
    (0x0750, 0x077F, "Arabic Supplement"),
    (0x08A0, 0x08FF, "Arabic Extended"),
    (0xFB50, 0xFDFF, "Arabic Presentation Forms-A"),
    (0xFE70, 0xFEFF, "Arabic Presentation Forms-B"),
    (0x0590, 0x05FF, "Hebrew"),
    (0x0400, 0x04FF, "Cyrillic"),
    (0x0500, 0x052F, "Cyrillic Supplement"),
    (0x0370, 0x03FF, "Greek"),
    (0x0900, 0x097F, "Devanagari"),
    (0x0980, 0x09FF, "Bengali"),
    (0x0E00, 0x0E7F, "Thai"),
    (0x3040, 0x30FF, "Japanese kana"),
    (0x31F0, 0x31FF, "Katakana phonetic"),
    (0x4E00, 0x9FFF, "CJK ideographs"),
    (0x3400, 0x4DBF, "CJK extension A"),
    (0xAC00, 0xD7AF, "Hangul"),
    (0x1100, 0x11FF, "Hangul Jamo"),
]

# Emoji / pictographs are also banned from narration and poster copy by the house style.
EMOJI_RANGES = [(0x1F300, 0x1FAFF, "emoji"), (0x2600, 0x27BF, "symbols")]


class NonEnglishContent(ValueError):
    """Raised when non-English text would reach a published surface."""


def foreign_scripts(text: str) -> dict:
    """Return {script_name: count} for every forbidden script found in text."""
    found: dict = {}
    for ch in str(text or ""):
        cp = ord(ch)
        for lo, hi, name in FORBIDDEN_RANGES:
            if lo <= cp <= hi:
                found[name] = found.get(name, 0) + 1
                break
    return found


def latin_ratio(text: str) -> float:
    """Share of letter characters that are Latin (accented Latin counts as Latin)."""
    letters = [c for c in str(text or "") if c.isalpha()]
    if not letters:
        return 1.0
    latin = sum(1 for c in letters if "LATIN" in unicodedata.name(c, ""))
    return latin / len(letters)


def is_english(text: str, min_latin: float = 0.97) -> bool:
    """True when the text carries no foreign script and is overwhelmingly Latin."""
    if not str(text or "").strip():
        return True                      # empty is not a language violation
    if foreign_scripts(text):
        return False
    return latin_ratio(text) >= min_latin


def has_emoji(text: str) -> bool:
    for ch in str(text or ""):
        cp = ord(ch)
        for lo, hi, _ in EMOJI_RANGES:
            if lo <= cp <= hi:
                return True
    return False


def assert_english(text: str, label: str = "text", min_latin: float = 0.97) -> str:
    """Hard gate. Raises NonEnglishContent instead of publishing foreign text."""
    s = str(text or "")
    bad = foreign_scripts(s)
    if bad:
        detail = ", ".join(f"{k}x{v}" for k, v in sorted(bad.items()))
        raise NonEnglishContent(f"{label} contains non-English script ({detail}); "
                                f"the channel publishes English only")
    r = latin_ratio(s)
    if s.strip() and r < min_latin:
        raise NonEnglishContent(f"{label} is only {r:.0%} Latin letters; English only")
    return s


def assert_english_script(script: dict) -> dict:
    """Validate every spoken / on-screen surface of a generated script."""
    for key in ("title", "narration", "hook", "thumb_white", "thumb_red", "cta",
                "caption", "eyebrow", "kicker"):
        if script.get(key):
            assert_english(script[key], f"script.{key}")
            if has_emoji(script[key]):
                raise NonEnglishContent(f"script.{key} contains emoji; house style is plain English")
    for key in ("captions", "lines", "beats", "segments"):
        val = script.get(key)
        if isinstance(val, (list, tuple)):
            for i, item in enumerate(val):
                if isinstance(item, str):
                    assert_english(item, f"script.{key}[{i}]")
                elif isinstance(item, dict):
                    for k2 in ("text", "line", "caption", "narration"):
                        if item.get(k2):
                            assert_english(item[k2], f"script.{key}[{i}].{k2}")
    return script


def assert_english_metadata(title: str, description: str, tags=None) -> None:
    """Validate the publish metadata for both platforms."""
    assert_english(title, "publish.title")
    assert_english(description, "publish.description")
    for i, t in enumerate(tags or []):
        assert_english(t, f"publish.tags[{i}]")


def voice_is_english(voice: str) -> bool:
    return str(voice or "").lower().startswith(VOICE_LANGUAGE_PREFIX)


def assert_english_voice(voice: str) -> str:
    if not voice_is_english(voice):
        raise NonEnglishContent(f"voice '{voice}' is not an English (en-*) voice")
    return voice


def report() -> dict:
    """Small self-check used by the workflow log."""
    return {
        "content_language": CONTENT_LANGUAGE,
        "english_only": True,
        "forbidden_scripts": sorted({n for _, _, n in FORBIDDEN_RANGES}),
        "accepts_accented_latin": is_english("Königgrätz and Sébastopol, Łódź 1914"),
        "rejects_arabic": not is_english("معركة حطين"),
        "rejects_cyrillic": not is_english("Бородинское сражение"),
        "rejects_cjk": not is_english("関ヶ原の戦い"),
    }


if __name__ == "__main__":
    import json
    print(json.dumps(report(), indent=2, ensure_ascii=False))
