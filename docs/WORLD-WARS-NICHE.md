# HISTORY UNSEALED = every war in world history

**Owner decision, 2026-12-01:** the two channels must be clearly different.

| Channel | Niche |
|---|---|
| **HISTORY UNSEALED** | **Every war in world history** — battles, sieges, campaigns and naval actions, from every continent and every era (antiquity → modern). |
| **BEHIND THE CURTAIN** | Ordinary everyday life across the Soviet Union and the Eastern Bloc, 1945–1991. |

`channel_config.json` → `"mode": "world_wars"`.

---

## 1. The war engine — `world_wars_scout.py`

**Tier 1 — curated vault: 104 hand-checked wars**, shuffled and deduplicated, with
era + continent rotation so the feed never runs the same war or the same region twice in a row.

| Era | Wars | | Region | Wars |
|---|---|---|---|---|
| ancient | 10 | | Europe | 47 |
| medieval | 13 | | Africa | 18 |
| early modern | 19 | | Asia | 18 |
| long 19th c. | 17 | | North America | 9 |
| WWI | 12 | | Middle East | 6 |
| WWII | 21 | | South America | 3 |
| modern | 12 | | Oceania / Pacific | 3 |

Examples across the world: Kadesh, Marathon, Cannae, Teutoburg, Yarmouk, Talas, Manzikert,
Hattin, Ain Jalut, Legnica, Grunwald, Constantinople, Ankara, Chaldiran, Panipat,
Tenochtitlan, Cajamarca, Lepanto, Sekigahara, Myeongnyang, Vienna, Plassey, Trafalgar,
Austerlitz, Waterloo, Balaklava, Gettysburg, Puebla, Tuyutí, Isandlwana, **Adwa**,
Omdurman, Khartoum, Saragarhi, Tsushima, Port Arthur, Marne, Gallipoli, Verdun, Jutland,
Somme, Brusilov, Megiddo, Midway, Stalingrad, El Alamein, Kursk, Kohima, Bagration,
Leyte Gulf, Iwo Jima, Chosin, Inchon, Dien Bien Phu, Khe Sanh, **Long Tan**, Goose Green,
Khorramshahr, 73 Easting, Mogadishu, Fallujah.

**Tier 2 — infinite live discovery: 50 Wikipedia categories**, every one verified live
against the API before being added (several obvious-looking names do not exist — e.g.
`Category:Battles of World War II` is missing; the real ones are
`Category:Battles and operations of the European theatre of World War II` and
`Category:Battles and operations of the Pacific War`). Coverage runs from the Diadochi and
the Three Kingdoms through the Imjin War, the Mahdist War, both Italo-Ethiopian wars, the
Soviet–Afghan War and the Gulf War — thousands of unique episodes, never repeating.

## 2. Hard separation from Behind The Curtain

* `is_war_topic(title, summary)` — a page must actually be about armed conflict
  (battle / siege / offensive / campaign / naval / landing / operation …).
* `belongs_to_other_channel(title, summary)` — rejects civilian-life and espionage-only
  dossiers: everyday life, consumer goods, queuing, housing, Stasi, samizdat, spy rings,
  moles, defectors, declassified files. Those stay on Behind The Curtain.
* `UNSAFE_TOPICS` — ongoing conflicts and atrocity-centred pages are never published
  (advertiser safety).
* IDs are namespaced `ww:` so the war channel's duplicate protection is independent of
  the other channel's `btc:` history.

## 3. Editorial voice

`scriptwriter_v20.py` injects a military-history directive for `world_wars`: forces and
commanders, terrain, weapons and tactics, the decisive moment, the human cost, concrete
numbers — and an explicit instruction never to drift into civilian life, espionage or
Cold War politics.

On-screen the dossier label becomes **BATTLE FILE** (instead of ARCHIVAL / CLASSIFIED FILE).

SEO: `#WarHistory #MilitaryHistory #Battles #WorldHistory`, war-history tags, and a
description that sells the world-wars niche while keeping the book links.

## 4. Unchanged

Shorts only, long-form disabled, one video every 4 hours, native 9:16 thumbnails
(1080×1920), Facebook Reels at 90 s, continuous-value posters + AI hero subject.

## 5. Verify

```bash
.venv/bin/python world_wars_scout.py            # coverage report
.venv/bin/python tools/test_world_wars_niche.py # 49 checks, offline
.venv/bin/python tools/test_shorts_only.py      # 55 checks, official measurements
```
