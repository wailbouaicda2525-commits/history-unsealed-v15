"""poster_ai.py — AI subject art for the continuous-value poster engine.

The owner's spec ends with "+ ai": the hero of every poster is AI-generated for the
episode, on a flat studio backdrop so `thumbnail_procedural._auto_cutout` can lift it
cleanly onto the design.

Tiers (first one that answers wins):
  1. Google Gemini image endpoint (GEMINI_API_KEY)
  2. The repo's existing multi-tier key-art engine (FLUX / SD / Imagen / AI Horde)
  3. The episode's own archival photograph (always available, never blocks a publish)

Nothing here is required for a render: `subject_path()` always returns a usable file
or None, and the poster engine draws a type-only design when there is no subject.
"""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Optional

BACKDROP = (
    "isolated on a completely flat plain light gray seamless studio backdrop (#C8CDD2), "
    "no background objects, no props behind the subject, no text, no logos, no watermark, "
    "no border, clean separation between subject and background, subject fully inside frame"
)


def build_subject_prompt(title: str, era: str = "", location: str = "") -> str:
    """Turn an episode into a portrait prompt that keys cleanly."""
    t = re.sub(r"[^A-Za-z0-9 '\-]", " ", str(title)).strip()
    when = f" in {era}" if era else ""
    where = f", {location}" if location else ""
    return (
        f"Photorealistic cinematic studio portrait of the central historical figure of the story "
        f"'{t}'{when}{where}. Period-accurate uniform or clothing, head shoulders and upper chest, "
        f"three-quarter view, serious documentary expression, dramatic soft key light from the upper "
        f"left, 85mm lens, shallow depth of field, museum-grade historical accuracy. {BACKDROP}."
    )


def _gemini_image(prompt: str, out_path: Path) -> Optional[Path]:
    key = (os.environ.get("GEMINI_API_KEY") or "").strip()
    if not key:
        return None
    try:
        import base64
        import requests
        for model, payload in [
            ("gemini-2.5-flash-image",
             {"contents": [{"parts": [{"text": prompt}]}],
              "generationConfig": {"responseModalities": ["IMAGE"]}}),
        ]:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
            r = requests.post(url, json=payload, timeout=60)
            if r.status_code != 200:
                continue
            for part in r.json().get("candidates", [{}])[0].get("content", {}).get("parts", []):
                data = part.get("inlineData", {}).get("data")
                if data:
                    out_path.write_bytes(base64.b64decode(data))
                    return out_path
    except Exception as e:
        print(f"[POSTER AI] Gemini tier skipped: {e}", flush=True)
    return None


def _repo_keyart(prompt: str, out_path: Path) -> Optional[Path]:
    try:
        from thumbnail_v40_idea1 import generate_idea1_keyart_gemini
        got = generate_idea1_keyart_gemini(prompt, "history_unsealed", out_path,
                                           aspect="1:1", allow_stock_fallback=False)
        return Path(got) if got else None
    except Exception as e:
        print(f"[POSTER AI] key-art tier skipped: {e}", flush=True)
    return None


def generate_subject(title: str, out_path: str | Path, era: str = "", location: str = "",
                     allow_repo_tier: bool = True) -> Optional[Path]:
    """AI hero portrait for one episode. Returns None when every AI tier is offline."""
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    prompt = build_subject_prompt(title, era, location)
    got = _gemini_image(prompt, out)
    if got:
        print(f"[POSTER AI] Gemini subject -> {out.name}", flush=True)
        return got
    if allow_repo_tier:
        got = _repo_keyart(prompt, out)
        if got:
            print(f"[POSTER AI] key-art subject -> {out.name}", flush=True)
            return got
    return None


def subject_path(title: str, work_dir: str | Path, era: str = "", location: str = "",
                 archival_photo: Optional[str] = None, use_ai: bool = True) -> Optional[str]:
    """Resolve the poster hero: AI first, the episode's archival photo as the floor."""
    wd = Path(work_dir)
    wd.mkdir(parents=True, exist_ok=True)
    if use_ai:
        ai = generate_subject(title, wd / "poster_ai_subject.png", era=era, location=location)
        if ai and ai.exists():
            return str(ai)
    if archival_photo and os.path.exists(archival_photo):
        print("[POSTER AI] using archival photograph as poster subject", flush=True)
        return archival_photo
    return None


if __name__ == "__main__":
    print(build_subject_prompt("They Expected Gangsters", "1945", "Roetgen, Germany"))
