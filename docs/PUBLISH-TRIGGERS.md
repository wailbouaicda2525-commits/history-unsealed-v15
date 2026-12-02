# Publishing triggers — primary cron + your API cron (`GH_DISPATCH_PAT`)

You now have **two** schedulers pointing at the same workflow. This page is the wiring,
the duplicate protection, and the fix for the cron that had silently stopped firing.

---

## 1. What was actually broken

The GitHub cron `0 */4 * * *` **had not fired once since 2026-11-27**, even though the
workflow was `active` and the schedule was on `main`.

Evidence: the repo's other scheduled workflows kept running (V30 watchdog at `06:50`,
Facebook warm-up at `09:36`, `04:16` …) — all at **odd minutes**. Only the top-of-hour
cron was missing.

Cause: GitHub documents that `schedule` events are delayed **and dropped** at the start of
every hour when Actions load is high. `:00` is the worst possible minute.

**Fix applied:** the cron is now `7 */4 * * *`.

| | UTC | Algeria (UTC+1) |
|---|---|---|
| Slot 1 | 00:07 | 01:07 |
| Slot 2 | 04:07 | 05:07 |
| Slot 3 | 08:07 | 09:07 |
| Slot 4 | 12:07 | 13:07 |
| Slot 5 | 16:07 | 17:07 |
| Slot 6 | 20:07 | 21:07 |

Still 6 Shorts a day, still every 4 hours — just off the congested minute.

---

## 2. Your external API cron (backup)

Use these exact settings in cron-job.org (or any HTTP cron service):

**URL**
```
https://api.github.com/repos/wailbouaicda2525-commits/history-unsealed-v15/actions/workflows/daily_shorts_4x.yml/dispatches
```

**Method:** `POST`

**Headers**
```
Authorization: Bearer <GH_DISPATCH_PAT>
Accept: application/vnd.github+json
X-GitHub-Api-Version: 2022-11-28
Content-Type: application/json
User-Agent: history-unsealed-cron
```

**Body**
```json
{
  "ref": "main",
  "inputs": {
    "dry_run": "false",
    "privacy": "public",
    "dispatch_source": "api_cron"
  }
}
```

`dispatch_source: "api_cron"` is what labels the run in the slot ledger and the audit, so
you can always see which scheduler published a given video.

**Schedule:** every 4 hours at **:25** — `25 */4 * * *`
(00:25, 04:25, 08:25, 12:25, 16:25, 20:25 UTC). That is ~18 minutes after the primary, so
it only does real work when GitHub dropped or delayed its own cron.

**Expected response:** `204 No Content`. A `404` means the token cannot see the workflow;
`401/403` means the token is wrong or lacks permission.

### What `GH_DISPATCH_PAT` needs

* **Fine-grained PAT** → Repository access: this repo; Permissions: **Actions → Read and write**
  (Contents: Read is enough).
* **Classic PAT** → scope **`workflow`** (plus `repo` if the repo is private).

The token only needs to *dispatch*. It does not need admin, and it is never used inside the
workflow itself — the runner keeps using its own `GITHUB_TOKEN` for commits.

---

## 3. Duplicate protection — one video per slot

Two schedulers must never produce two videos in the same 4-hour window.

`publish_slot_lock.py` makes the **slot** the unit of work:

```
slot = YYYY-MM-DD-HH   with HH in {00, 04, 08, 12, 16, 20} UTC
```

* Before scouting or rendering, the runner calls `guard()`. If `state/publish_slots.json`
  already has this slot, it prints a no-op line and exits **0** — no render, no upload,
  no duplicate. Cost: a couple of seconds.
* After a successful publish, `record_publish()` writes the slot with the video id,
  Facebook reel id, run id, trigger and timestamp. The workflow commits that ledger.
* The workflow's `concurrency` group (`cancel-in-progress: false`) serialises runs, so two
  triggers can never write the ledger at the same moment.
* **Dry runs never consume a slot.**
* `force: "true"` (or `FORCE_PUBLISH=1`) bypasses the lock for a deliberate one-off, and the
  ledger records `forced: true`.

Example log when your API cron arrives after GitHub already published:

```
[SLOT LOCK] slot 2026-12-02-08 already published by github_cron (run 4678…, video 6q2p…)
            at 2026-12-02T08:09:12Z — this api_cron trigger is a no-op. No duplicate video.
```

If a run **fails**, the slot is never recorded, so the next trigger retries it — and you get
a Telegram alert (`Alert owner on failure`).

---

## 4. Which one is "primary"?

Both are equal citizens; the lock decides, not the order in the YAML.

* GitHub cron at `:07` is normally first → it publishes.
* Your API cron at `:25` then finds the slot taken → clean no-op.
* If GitHub drops its cron (as it did for five days), your API cron at `:25` finds the slot
  free → **it publishes**, and the video still lands in the correct slot.

That is the whole point: the cadence survives either scheduler failing.

---

## 5. Verify

```bash
.venv/bin/python publish_slot_lock.py            # current slot, window, trigger, ledger size
.venv/bin/python tools/test_publish_slot_lock.py # 46 offline checks
```

Manual dispatch from the CLI, labelled as the API cron:

```bash
gh workflow run daily_shorts_4x.yml \
  -f dry_run=false -f privacy=public -f dispatch_source=api_cron
```

Force a second video inside a slot (only when you really want it):

```bash
gh workflow run daily_shorts_4x.yml -f force=true -f dispatch_source=manual_dispatch
```
