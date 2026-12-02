# مشغّل النشر الوحيد — cron-job.org API (`GH_DISPATCH_PAT`)

**قرار المالك 2026-12-02:** «supprimer github schedule — on utilise que cron jobs api».
جدولة GitHub **تحيّدت كامل** من `daily_shorts_4x.yml`.الباقي الوحيد هو الكرون الخارجي تاعك.

---

## 1. علاش تحيّدت جدولة GitHub (بالدليل)

| الدليل | النتيجة |
|---|---|
| تشغيلات `schedule` تاع `daily_shorts_4x` | آخر واحد **2026-11-27T08:50Z** — من بعد **صفر** |
| نقل الكرون لـ `7 */4 * * *` (خارج الدقيقة المزدحمة) | ما نفعش — 12:07 و 16:07 ما جاو حتى هوما |
| workflow آخر في نفس الريبو، الكرون تاعو `45 13 * * *` (مرة/نهار) | التشغيلات خرجت في **02:12 · 04:16 · 07:56 · 09:36 · 12:00 · 14:39** |

الاستنتاج: جدولة GitHub في هذا الريبو **تتأخّر ساعات وتتّخطى** — ما يتّعتمدش عليها.
الكرون الخارجي يطلق في الثانية المضبوطة (بصمتو: الدقيقة `35`، الثانية `25–29`).

**واش تحيّد من الملف:** بلوك `on: schedule:` كامل.بقى `workflow_dispatch` برك.

---

## 2. الإعداد المضبوط في cron-job.org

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
{"ref":"main","inputs":{"dry_run":"false","privacy":"public","dispatch_source":"api_cron"}}
```

**الجدول (المهم):**
```
35 */4 * * *
```

| # | UTC | الجزائر (UTC+1) |
|---|---|---|
| 1 | 00:35 | 01:35 |
| 2 | 04:35 | 05:35 |
| 3 | 08:35 | 09:35 |
| 4 | 12:35 | 13:35 |
| 5 | 16:35 | 17:35 |
| 6 | 20:35 | 21:35 |

= **6 فيديوهات في النهار، كل 4 سوايع**. الفيديو يبان بعد ~15–25 دقيقة (رندر + دبلجة + رفع).

**الرد المتوقع:** `204 No Content` = ناجح.

> ⚠️ الجدول القديم كان يطلق **00:35 و 12:35** برك (04:35 و 08:35 عمرو ما جاو) — لهذا كانت
> الفجوات 12 ساعة، ومرة **53 ساعة** بلا فيديو (29 نوفمبر 12:35 → 1 ديسمبر 17:40).

---

## 3. جوب احتياطي (اختياري، مستحسن)

زيد جوب ثاني بنفس الإعدادات وجدول:
```
50 */4 * * *
```
إذا الأول فشل (نت، انقطاع cron-job.org)، الثاني يعوّضو بعد 15 دقيقة.
**قفل النافذة** يضمن بلي ما يخرجوش زوج فيديوهات في نفس الـ4 سوايع.

---

## 4. قفل النافذة (الحماية من التكرار)

- النافذة = `YYYY-MM-DD-HH` بـ HH ∈ {00, 04, 08, 12, 16, 20} UTC.
- `publish_slot_lock.guard()` يتفحّص **قبل** الرندر → إذا النافذة معمّرة، الرن يطبع
  `[SLOT LOCK] slot … already published … no-op. No duplicate video.` ويخرج بنجاح.
- بعد النشر يتسجّل في `state/publish_slots.json` (الفيديو، الريل، الرن، المُشغّل، الوقت).
- `dry_run=true` ما يستهلكش نافذة. `force=true` يتجاوز القفل ويتسجّل كـ forced.
- الرن الفاشل يخلّي النافذة فارغة → الإطلاق الجاي يعاود المحاولة.

---

## 5. صلاحيات الـ PAT

- **Fine-grained:** Repository = `history-unsealed-v15`، Permissions → **Actions: Read and write** (+ Contents: Read).
- ولا **Classic:** scope `workflow`.

---

## 6. التحقق

```bash
python3 publish_slot_lock.py                    # تقرير JSON: المشغّل، النافذة الحالية
python3 tools/test_publish_slot_lock.py         # 52 اختبار
python3 tools/test_shorts_only.py               # 56 اختبار
gh run list --workflow daily_shorts_4x.yml --limit 6
git show origin/main:state/publish_slots.json
```

كل التشغيلات لازم تكون `workflow_dispatch` — **ما بقاش `schedule`**.

---

## 7. ملاحظة

workflows أخرى في الريبو ما زالت عندها جدولة خاصة بها (فيسبوك warm-up `45 13 * * *`،
V30 watchdog `15 9,21 * * *`). هذي مسارات منفصلة — القرار تاع المالك كان على
`daily_shorts_4x.yml` (ناشر Shorts).
