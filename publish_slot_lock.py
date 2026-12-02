"""publish_slot_lock.py — one Short per 4-hour slot, no matter how many triggers fire.

OWNER 2026-12-02: "supprimer github schedule — on utilise que cron jobs api".
The GitHub Actions schedule was REMOVED from daily_shorts_4x.yml (it had delivered
zero events since 2026-11-27). The ONLY scheduler is now the owner's external cron
(cron-job.org) calling workflow_dispatch with GH_DISPATCH_PAT, recommended
`35 */4 * * *` = 6 Shorts/day, one every 4 hours.

The lock is still what makes the cadence safe: a retry, a second backup cron job, or a
manual run can land in a window that already has a video. This module makes the slot
itself the unit of work:

    slot = YYYY-MM-DD-HH  where HH is the UTC slot start (00, 04, 08, 12, 16, 20)

* `already_published()` is checked BEFORE any rendering, so a duplicate trigger costs
  seconds, not a full render + upload.
* `record_publish()` is written after a successful publish and committed by the workflow,
  so the next trigger — cron, backup job or manual — sees it.
* The workflow's `concurrency` group serialises runs, which removes the write race.

Dry runs never consume a slot. `--force` / FORCE_PUBLISH=1 bypasses the lock for a manual
one-off, and is recorded as such.

Offline check:  .venv/bin/python publish_slot_lock.py
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

SLOT_HOURS = 4
SLOTS_PATH = "state/publish_slots.json"
MAX_SLOTS_KEPT = 2000


def slot_key(now: datetime | None = None) -> str:
    """The 4-hour bucket a moment belongs to, e.g. '2026-12-01-20'."""
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    start = (now.hour // SLOT_HOURS) * SLOT_HOURS
    return f"{now.year:04d}-{now.month:02d}-{now.day:02d}-{start:02d}"


def slot_bounds(now: datetime | None = None) -> tuple[datetime, datetime]:
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    start = now.replace(hour=(now.hour // SLOT_HOURS) * SLOT_HOURS,
                        minute=0, second=0, microsecond=0)
    return start, start + timedelta(hours=SLOT_HOURS)


def load_slots(path: str = SLOTS_PATH) -> dict:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_slots(slots: dict, path: str = SLOTS_PATH) -> None:
    try:
        keys = sorted(slots)[-MAX_SLOTS_KEPT:]
        trimmed = {k: slots[k] for k in keys}
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(json.dumps(trimmed, indent=2, ensure_ascii=False) + "\n",
                              encoding="utf-8")
    except Exception as e:
        print(f"[SLOT LOCK] save warn: {e}", flush=True)


def trigger_source() -> str:
    """Which trigger started this run (API cron, manual dispatch, or legacy schedule)."""
    event = os.environ.get("GITHUB_EVENT_NAME", "").strip()
    if event == "schedule":          # legacy: the GitHub schedule is removed
        return "github_cron"
    if event == "workflow_dispatch":
        # the external API cron identifies itself with DISPATCH_SOURCE=api_cron
        return os.environ.get("DISPATCH_SOURCE", "api_cron").strip() or "api_cron"
    return event or "local"


def force_requested() -> bool:
    return os.environ.get("FORCE_PUBLISH", "").strip().lower() in ("1", "true", "yes")


def already_published(now: datetime | None = None, path: str = SLOTS_PATH,
                      dry_run: bool = False) -> dict | None:
    """Return the existing slot record when this slot is already done, else None."""
    if dry_run or force_requested():
        return None
    return load_slots(path).get(slot_key(now))


def record_publish(video_id: str, title: str, facebook_reel_id: str | None = None,
                   now: datetime | None = None, path: str = SLOTS_PATH,
                   run_id: str = "", source: str = "") -> dict:
    slots = load_slots(path)
    key = slot_key(now)
    start, end = slot_bounds(now)
    slots[key] = {
        "slot": key,
        "published_utc": (now or datetime.now(timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "slot_start_utc": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "slot_end_utc": end.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "video_id": video_id,
        "facebook_reel_id": facebook_reel_id,
        "title": title,
        "run_id": run_id or os.environ.get("GITHUB_RUN_ID", ""),
        "trigger": source or trigger_source(),
        "forced": force_requested(),
    }
    save_slots(slots, path)
    return slots[key]


def guard(dry_run: bool = False, path: str = SLOTS_PATH,
          now: datetime | None = None) -> bool:
    """True when the caller must STOP because this slot already published."""
    prev = already_published(now=now, path=path, dry_run=dry_run)
    key = slot_key(now)
    src = trigger_source()
    if prev:
        print(f"[SLOT LOCK] slot {key} already published by {prev.get('trigger')} "
              f"(run {prev.get('run_id')}, video {prev.get('video_id')}) at "
              f"{prev.get('published_utc')} — this {src} trigger is a no-op. "
              f"No duplicate video.", flush=True)
        return True
    start, end = slot_bounds(now)
    print(f"[SLOT LOCK] slot {key} is free ({start:%H:%M}–{end:%H:%M} UTC) | "
          f"trigger={src} | proceeding", flush=True)
    return False


def report() -> dict:
    slots = load_slots()
    key = slot_key()
    start, end = slot_bounds()
    return {
        "slot_hours": SLOT_HOURS,
        "current_slot": key,
        "slot_window_utc": [start.strftime("%H:%M"), end.strftime("%H:%M")],
        "slots_recorded": len(slots),
        "current_slot_done": key in slots,
        "trigger_source": trigger_source(),
        "force": force_requested(),
        "primary_scheduler": "cron-job.org API cron 35 */4 * * * -> workflow_dispatch "
                             "(GH_DISPATCH_PAT); GitHub schedule removed 2026-12-02",
        "backup_scheduler": "optional second cron-job.org job 50 */4 * * * — the slot lock "
                            "makes it a clean no-op when the window is already done",
        "duplicate_policy": "one video per slot; the second trigger is a clean no-op",
    }


if __name__ == "__main__":
    print(json.dumps(report(), indent=2, ensure_ascii=False))
