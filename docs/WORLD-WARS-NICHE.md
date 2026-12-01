# HISTORY UNSEALED = every war in world history

**Owner decision, 2026-12-01:** the two channels must be clearly different.

| Channel | Niche |
|---|---|
| **HISTORY UNSEALED** | **Every war in world history** — battles, sieges, campaigns and naval actions, from every continent and every era (antiquity → modern). |
| **BEHIND THE CURTAIN** | Ordinary everyday life across the Soviet Union and the Eastern Bloc, 1945–1991. |

`channel_config.json` → `"mode": "world_wars"`.

---

## 1. The supply is UNBOUNDED — `world_wars_infinite.py`

The channel is **not** limited to a fixed list. Four independent generators feed one
validation gate, and the discovered index **compounds every run**:

| Generator | How it stays infinite |
|---|---|
| **A. Recursive category crawl** | 11 roots (battles / sieges / naval / aerial / tank battles, by war, continent, century, country). Subcategories are discovered automatically, so the pool grows as Wikipedia grows. Frontier + harvested titles persist in `state/world_wars_index.json`. |
| **B. Title sweep** | **Measured live: 14,947 "Battle of" + 3,251 "Siege of" pages.** Samples a *uniform random offset* inside the full result set, not the alphabetical head. 12 title prefixes. |
| **C. Era / region search** | 29 era terms × 43 region terms paired with battle words — forces worldwide coverage instead of drifting to the same famous battles. |
| **D. Random page sampler** | Random articles kept only when they are battle pages. Last-resort entropy. |

**Order of operation:** infinite discovery is the **PRIMARY** path. The 104 curated wars
are only a **safety floor** for when Wikipedia is unreachable — they are not the catalogue.
If both the floor and the 50 verified categories are exhausted, the engine runs another
unbounded sweep before it will ever give up.

### The curated floor (104 wars) — a fallback, not a limit

Shuffled and deduplicated, with era + continent rotation so the feed never runs the same
war or the same region twice in a row.

| Era | Wars | | Region | Wars |
|---|---|---|---|---|
| ancient | 10 | | Europe | 50 |
| medieval | 13 | | Asia | 18 |
| early modern | 19 | | Middle East | 11 |
| long 19th c. | 17 | | Africa | 10 |
| WWI | 12 | | North America | 8 |
| WWII | 21 | | South America | 4 |
| modern | 12 | | Oceania / Pacific | 3 |

Examples across the world: Kadesh, Marathon, Cannae, Teutoburg, Yarmouk, Talas, Manzikert,
Hattin, Ain Jalut, Legnica, Grunwald, Constantinople, Ankara, Chaldiran, Panipat,
Tenochtitlan, Cajamarca, Lepanto, Sekigahara, Myeongnyang, Vienna, Plassey, Trafalgar,
Austerlitz, Waterloo, Balaklava, Gettysburg, Puebla, Tuyutí, Isandlwana, **Adwa**,
Omdurman, Khartoum, Saragarhi, Tsushima, Port Arthur, Marne, Gallipoli, Verdun, Jutland,
Somme, Brusilov, Megiddo, Midway, Stalingrad, El Alamein, Kursk, Kohima, Bagration,
Leyte Gulf, Iwo Jima, Chosin, Inchon, Dien Bien Phu, Khe Sanh, **Long Tan**, Goose Green,
Khorramshahr, 73 Easting, Mogadishu, Fallujah.

**Plus 50 hand-verified Wikipedia categories**, every one checked live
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
.venv/bin/python tools/test_world_wars_niche.py # 65 checks, offline
.venv/bin/python world_wars_infinite.py       # live reachable-pool counts
.venv/bin/python tools/test_shorts_only.py      # 55 checks, official measurements
```

## Unbounded supply — the 20+ year guarantee

Owner requirement: **keep publishing forever, well past 20 years.** Six videos a day
(`0 */4 * * *`) means 2,190 episodes a year, 43,800 for twenty years.

Measured live against the Wikipedia APIs on 2026-12-01:

| Source | Measured pages |
|---|---|
| 17 English title families (battle, war, operation, attack, campaign, siege, defense, front, incident, invasion, expedition, rebellion, raid, offensive, uprising, revolt, conquest) | **73,629** |
| 11 foreign-language Wikipedias (ar, fr, de, es, it, pl, ru, tr, fa, zh, ja) | **40,089** |
| **Gross** | **113,718** |

Pessimistic planning discounts (every one understates the pool):

* cross-family overlap `0.72` — a page matching several families counts once
* cross-language novelty `0.32` — only foreign hits whose English article we did not already have
* quality/safety gate `0.7` — summary length, image present, war gate, Behind-The-Curtain separation

| Tier | Episodes | Years at 6/day |
|---|---|---|
| **Tier 1 — one episode per distinct battle** | **46,087** | **21.0** |
| Tier 2 — reserve angles (4 per battle, unlocked only if Tier 1 drains) | 184,348 | — |
| **Total** | **230,435** | **105.2** |

Tier 1 alone clears the twenty-year requirement **without ever repeating a battle**, and it
does not count the recursive category crawl at all.

### Why it can never terminate

1. The category frontier expands by itself (11 roots → 199 queued after a few runs, growing every run).
2. Wikipedia adds new military-history articles continuously (~2/day estimated).
3. Cross-language discovery reaches battles the English title families never surface; hits are mapped to their English articles through `langlinks`, so the script/visual pipeline is unchanged.
4. The reserve-angle ladder (commanders_decision, decisive_terrain_or_weapon, one_soldiers_story, aftermath_and_cost) turns every covered battle into further *distinct* episodes, tracked per angle so nothing repeats.
5. `state/world_wars_index.json` compounds every run and is committed, so the used-topic memory survives forever.

### Six generators

| # | Generator | Never runs dry because |
|---|---|---|
| A | Recursive category crawl | discovers its own subcategories |
| B | Title-family sweep (39 families) | uniform random offset inside the full result set |
| C | Era × region search (29 × 43) | forces worldwide coverage |
| D | Random page sampler | keeps only battle-category pages |
| E | Cross-language discovery (11 languages) | new language = new pool |
| F | Reserve-angle ladder | untold angles of covered battles |

Verify:

```bash
.venv/bin/python world_wars_infinite.py            # live measurement + projection
.venv/bin/python world_wars_infinite.py --offline  # measured constants, no network
.venv/bin/python tools/test_world_wars_niche.py    # 85 offline checks
.venv/bin/python tools/make_system_diagram.py      # Arabic system infographic
```

The workflow prints `[ENDURANCE]` every run and commits `state/world_wars_capacity.json`.
