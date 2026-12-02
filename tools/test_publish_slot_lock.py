"""tools/test_publish_slot_lock.py — two schedulers, ONE video per 4-hour slot.

Only scheduler: the owner's cron-job.org API cron (GH_DISPATCH_PAT). GitHub schedule removed.
Offline, no network.

Run:  .venv/bin/python tools/test_publish_slot_lock.py
"""
from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import publish_slot_lock as sl

PASS, FAIL = [], []


def check(label, cond, detail=""):
    (PASS if cond else FAIL).append(label)
    print(f"{'PASS' if cond else 'FAIL'}  {label}" + (f"   [{detail}]" if detail else ""))


def utc(h, day=1, minute=0):
    return datetime(2026, 12, day, h, minute, tzinfo=timezone.utc)


def main():
    print("=" * 78)
    print("HISTORY UNSEALED — PUBLISH SLOT LOCK (cron-job.org API only)")
    print("=" * 78)

    wf = (ROOT / ".github/workflows/daily_shorts_4x.yml").read_text(encoding="utf-8")
    rd = (ROOT / "run_daily_v20.py").read_text(encoding="utf-8")

    # ---- slot arithmetic ----
    check("4-hour slots", sl.SLOT_HOURS == 4)
    check("00:00 and 03:59 share a slot", sl.slot_key(utc(0)) == sl.slot_key(utc(3, minute=59))
          == "2026-12-01-00")
    check("04:00 starts a new slot", sl.slot_key(utc(4)) == "2026-12-01-04")
    check("6 slots per day", len({sl.slot_key(utc(h)) for h in range(24)}) == 6)
    check("slot names cover the cadence",
          sorted({sl.slot_key(utc(h)) for h in range(24)}) ==
          [f"2026-12-01-{h:02d}" for h in (0, 4, 8, 12, 16, 20)])
    check("midnight rollover is a new slot", sl.slot_key(utc(0, day=2)) == "2026-12-02-00")
    a, b = sl.slot_bounds(utc(9, minute=17))
    check("bounds are the slot window", (a.hour, b.hour) == (8, 12), f"{a:%H:%M}-{b:%H:%M}")

    # ---- the lock itself ----
    with tempfile.TemporaryDirectory() as td:
        p = str(Path(td) / "slots.json")
        check("empty ledger means free slot", sl.already_published(utc(9), path=p) is None)
        rec = sl.record_publish("VID123", "Battle of X", facebook_reel_id="FB9",
                                now=utc(9, minute=5), path=p, run_id="run-1",
                                source="github_cron")
        check("record carries the slot", rec["slot"] == "2026-12-01-08")
        check("record carries the video", rec["video_id"] == "VID123")
        check("record carries the facebook reel", rec["facebook_reel_id"] == "FB9")
        check("record carries the trigger", rec["trigger"] == "github_cron")
        check("record carries the run id", rec["run_id"] == "run-1")

        # the API cron lands 20 minutes later in the SAME slot -> must be a no-op
        dup = sl.already_published(utc(9, minute=25), path=p)
        check("second trigger in the same slot is blocked", dup is not None)
        check("blocked trigger reports the first video", dup and dup["video_id"] == "VID123")
        check("guard() returns True for the duplicate",
              sl.guard(dry_run=False, path=p, now=utc(9, minute=25)) is True)

        # the NEXT slot is free again
        check("next slot is free", sl.already_published(utc(12, minute=7), path=p) is None)
        sl.record_publish("VID456", "Battle of Y", now=utc(12, minute=9), path=p,
                          run_id="run-2", source="api_cron")
        led = sl.load_slots(p)
        check("ledger keeps both slots", len(led) == 2, str(sorted(led)))
        check("api_cron can own a slot", led["2026-12-01-12"]["trigger"] == "api_cron")
        check("no slot overwritten", led["2026-12-01-08"]["video_id"] == "VID123")

        # dry runs never consume or respect the lock
        check("dry run ignores an occupied slot",
              sl.already_published(utc(9, minute=30), path=p, dry_run=True) is None)
        check("dry run guard never blocks", sl.guard(dry_run=True, path=p, now=utc(9, minute=30)) is False)

        # force bypass, and it is recorded as forced
        os.environ["FORCE_PUBLISH"] = "1"
        try:
            check("force bypasses the lock", sl.already_published(utc(9, minute=40), path=p) is None)
            fr = sl.record_publish("VIDFORCED", "Manual one-off", now=utc(9, minute=41),
                                   path=p, source="manual_dispatch")
            check("forced publish is flagged", fr["forced"] is True)
        finally:
            os.environ.pop("FORCE_PUBLISH", None)

    # ---- trigger attribution ----
    for event, expected in [("schedule", "github_cron"), ("workflow_dispatch", "api_cron")]:
        os.environ["GITHUB_EVENT_NAME"] = event
        os.environ.pop("DISPATCH_SOURCE", None)
        check(f"{event} attributed to {expected}", sl.trigger_source() == expected)
    os.environ["GITHUB_EVENT_NAME"] = "workflow_dispatch"
    os.environ["DISPATCH_SOURCE"] = "api_cron"
    check("API cron identifies itself", sl.trigger_source() == "api_cron")
    os.environ.pop("DISPATCH_SOURCE", None)
    os.environ.pop("GITHUB_EVENT_NAME", None)

    # ---- wiring ----
    check("runner guards before rendering", "if slot_guard(dry_run=dry):" in rd)
    check("guard runs before the scout", rd.index("slot_guard(dry_run=dry)") < rd.index("ev = scout_event("))
    check("runner records the slot after publishing", "record_publish(vid, script[\"title\"]" in rd)
    check("record happens after the upload", rd.index("upload_video_to_youtube(") < rd.index("record_publish(vid"))
    check("workflow reports the lock", "python3 publish_slot_lock.py" in wf)
    check("workflow commits the slot ledger", "state/publish_slots.json" in wf)
    check("workflow passes DISPATCH_SOURCE", "DISPATCH_SOURCE:" in wf)
    check("workflow passes FORCE_PUBLISH", "FORCE_PUBLISH:" in wf)
    check("dispatch_source input exists", "dispatch_source:" in wf)
    check("force input exists", "force:" in wf)
    check("runs are serialised (no write race)",
          "cancel-in-progress: false" in wf and "concurrency:" in wf)
    check("owner is alerted on failure", "Alert owner on failure" in wf and "if: failure()" in wf)

    # ---- OWNER 2026-12-02: GitHub schedule removed, cron-job.org API only ----
    crons = re.findall(r"- cron: '([^']+)'", wf)
    check("no GitHub schedule cron left", len(crons) == 0, str(crons))
    check("no schedule trigger left", "\n  schedule:" not in wf)
    check("workflow_dispatch is the trigger", "\n  workflow_dispatch:" in wf)
    check("docs point at the API cron schedule", "35 */4 * * *" in wf)
    check("api_cron is the default source", "default: 'api_cron'" in wf)
    check("env falls back to api_cron", "github.event.inputs.dispatch_source || 'api_cron'" in wf)

    rep = sl.report()
    check("report names cron-job.org as the only scheduler",
          "cron-job.org" in rep["primary_scheduler"])
    check("report records the GitHub schedule removal",
          "GitHub schedule removed" in rep["primary_scheduler"])
    check("report offers a safe backup job", "50 */4" in rep["backup_scheduler"])
    check("report states the duplicate policy", "one video per slot" in rep["duplicate_policy"])

    # Owner's API cron: straight to publish, no jitter, no test gate in the way.
    check("API cron skips the jitter delay", "TRIGGER: ${{ github.event.inputs.dispatch_source" in wf)
    check("API cron publishes immediately", "'api_cron'" in wf and "publishing immediately" in wf)
    check("self-checks gated to dry runs", "if: github.event.inputs.dry_run == 'true'" in wf)

    print("=" * 78)
    print(f"RESULT: {len(PASS)} passed, {len(FAIL)} failed")
    for f in FAIL:
        print("  FAILED:", f)
    print("=" * 78)
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
