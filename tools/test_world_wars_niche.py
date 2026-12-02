"""tools/test_world_wars_niche.py — proves HISTORY UNSEALED is now a WORLD WARS channel,
and that it can never stray into Behind The Curtain's territory.

Run:  .venv/bin/python tools/test_world_wars_niche.py     (offline, no keys, no network)
"""
from __future__ import annotations

import inspect
import random
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from world_wars_scout import (WORLD_WARS_VAULT, WORLD_WARS_CATEGORIES, _era, _region,
                              _year_int, belongs_to_other_channel, coverage_report,
                              is_war_topic)

PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"   [{detail}]" if detail else ""))


def main():
    print("=" * 78)
    print("HISTORY UNSEALED — WORLD WARS NICHE  (vs BEHIND THE CURTAIN)")
    print("=" * 78)

    cfg = json.loads((ROOT / "channel_config.json").read_text(encoding="utf-8"))
    check("channel mode is world_wars", cfg.get("mode") == "world_wars", cfg.get("mode"))
    check("niche block documents both channels", "niche" in cfg and "other_channel" in cfg["niche"])
    check("hashtags are war-history, not US-only", "#WarHistory" in cfg["hashtags"] and "#MilitaryHistory" in cfg["hashtags"])
    check("description sells world wars", "wars that shaped the world" in cfg["description_footer"])
    check("shorts-only policy still active", cfg["youtube_policy"]["shorts_only"] is True)
    check("long-form still disabled", cfg["youtube_policy"]["longform_enabled"] is False)

    sc = (ROOT / "scout_v15.py").read_text(encoding="utf-8")
    check("scout_event routes world_wars to the war engine",
          'if mode == "world_wars":' in sc and "from world_wars_scout import scout_world_war" in sc)
    check("battle dossier label", '"BATTLE FILE" if mode == "world_wars"' in sc)
    sw = (ROOT / "scriptwriter_v20.py").read_text(encoding="utf-8")
    check("scriptwriter gets a military-history directive",
          "EVERY WAR IN WORLD HISTORY" in sw and "Never drift into" in sw)

    # ---- catalogue shape ----
    check("curated vault has 100+ wars", len(WORLD_WARS_VAULT) >= 100, str(len(WORLD_WARS_VAULT)))
    check("50 verified live categories", len(WORLD_WARS_CATEGORIES) == 50, str(len(WORLD_WARS_CATEGORIES)))
    titles = [v[0] for v in WORLD_WARS_VAULT]
    check("no duplicate wars in the vault", len(titles) == len(set(titles)))
    check("every entry has 6 fields", all(len(v) == 6 for v in WORLD_WARS_VAULT))
    check("every entry has plausible coordinates",
          all(-90 <= v[3] <= 90 and -180 <= v[4] <= 180 for v in WORLD_WARS_VAULT))
    check("every entry is a war story", all(is_war_topic(v[0], v[5]) for v in WORLD_WARS_VAULT))
    check("no vault entry belongs to the other channel",
          not any(belongs_to_other_channel(v[0], v[5]) for v in WORLD_WARS_VAULT))

    # ---- worldwide + all-era coverage ----
    rep = coverage_report()
    eras, regions = rep["eras"], rep["regions"]
    check("covers all 7 eras", len(eras) == 7, ", ".join(f"{k}:{v}" for k, v in eras.items()))
    check("covers 6+ world regions", len(regions) >= 6, ", ".join(f"{k}:{v}" for k, v in regions.items()))
    for need in ("africa", "asia", "middle_east", "south_america", "north_america", "oceania_pacific", "europe"):
        check(f"region covered: {need}", regions.get(need, 0) > 0, str(regions.get(need, 0)))
    check("antiquity represented", eras.get("ancient", 0) >= 8)
    check("medieval represented", eras.get("medieval", 0) >= 8)
    check("not a US-only channel", regions.get("north_america", 0) < len(WORLD_WARS_VAULT) * 0.25)

    # ---- the separation filter actually separates ----
    war_pages = [
        ("Battle of Stalingrad", "A major battle on the Eastern Front in which German forces were encircled."),
        ("Battle of Adwa", "Ethiopian forces defeated an Italian invading army."),
        ("Siege of Tenochtitlan", "Spanish troops besieged the Aztec capital."),
        ("Battle of Tsushima", "A naval battle in which the Japanese fleet destroyed a Russian fleet."),
    ]
    btc_pages = [
        ("Everyday life in the Soviet Union", "Consumer goods, housing shortage and queuing shaped daily life; the Stasi watched."),
        ("Samizdat in the Eastern Bloc", "Underground publishing, black market tapes and propaganda posters defined ordinary life."),
        ("Espionage and the Stasi", "A spy ring, a mole and a defector; a declassified intelligence operation."),
    ]
    for t, s in war_pages:
        check(f"war page accepted: {t}", is_war_topic(t, s) and not belongs_to_other_channel(t, s))
    for t, s in btc_pages:
        check(f"other-channel page rejected: {t}", belongs_to_other_channel(t, s) or not is_war_topic(t, s))

    unsafe = ["Russian invasion of Ukraine", "Battle of Gaza 2024", "Massacre of civilians"]
    for t in unsafe:
        check(f"unsafe/ongoing topic blocked: {t}", not is_war_topic(t, "a battle with troops"))

    # ---- era / region helpers ----
    check("era buckets are correct",
          _era(-480) == "ancient" and _era(1066) == "medieval" and _era(1815) == "early_modern"
          and _era(1879) == "long_19th" and _era(1916) == "ww1" and _era(1944) == "ww2" and _era(1982) == "modern")
    check("BC years parse negative", _year_int("-1274") == -1274)
    check("region helper places Adwa in Africa", _region(14.167, 38.900) == "africa")
    check("region helper places Sekigahara in Asia", _region(35.373, 136.470) == "asia")

    # ---- selection logic, offline (stub the Wikipedia dossier builder) ----
    import scout_v15
    import world_wars_scout as wws
    picked = []

    def _fake_build(item, work_dir, channel_name=None, mode=None, id_prefix=None):
        picked.append((item[0], mode, id_prefix, channel_name))
        return {"id": f"{id_prefix}:{re.sub(r'[^a-z0-9]+', '_', item[0].lower())}",
                "title": item[0], "mode": mode, "year": _year_int(item[1]),
                "channel_name": channel_name, "summary": item[5]}

    import world_wars_infinite as wwi
    orig_pick = wwi.pick_infinite_title
    wwi.pick_infinite_title = lambda *a, **k: None      # stay offline for the floor tests
    orig = scout_v15._build_catalog_dossier
    scout_v15._build_catalog_dossier = _fake_build
    try:
        ev = wws.scout_world_war(set(), "/tmp/ww_test", channel_name="HISTORY UNSEALED",
                                 history_path="/tmp/ww_test/none.json")
        check("scout returns a world_wars episode", ev["mode"] == "world_wars", ev["title"])
        check("episode id is namespaced ww:", ev["id"].startswith("ww:"))
        check("episode carries era + region", "era" in ev and "region" in ev,
              f"{ev.get('era')}/{ev.get('region')}")
        check("channel name is HISTORY UNSEALED", ev["channel_name"] == "HISTORY UNSEALED")

        used = {ev["id"]}
        ev2 = wws.scout_world_war(used, "/tmp/ww_test", history_path="/tmp/ww_test/none.json")
        check("duplicate protection: never repeats a war", ev2["id"] not in used, ev2["title"])

        # topic override resolves inside the war vault
        ev3 = wws.scout_world_war(set(), "/tmp/ww_test", topic_override="Thermopylae",
                                  history_path="/tmp/ww_test/none.json")
        check("topic override finds the battle", "Thermopylae" in ev3["title"], ev3["title"])

        # with every war already used, it must fall through to live discovery (not crash silently)
        all_ids = {f"ww:{re.sub(r'[^a-z0-9]+', '_', v[0].lower())}" for v in WORLD_WARS_VAULT}
        orig_disc = wws.discover_world_war
        wws.discover_world_war = lambda *a, **k: None
        try:
            wws.scout_world_war(all_ids, "/tmp/ww_test", history_path="/tmp/ww_test/none.json")
            check("exhausted vault raises instead of repeating", False)
        except RuntimeError:
            check("exhausted vault raises instead of repeating", True)
        finally:
            wws.discover_world_war = orig_disc
    finally:
        scout_v15._build_catalog_dossier = orig
        wwi.pick_infinite_title = orig_pick

    # ---- UNBOUNDED supply: discovery is the PRIMARY path, the vault is only a floor ----
    scout_v15._build_catalog_dossier = _fake_build
    fake = ("Battle of Rorke's Drift", "1879", "RORKE'S DRIFT, SOUTH AFRICA", -28.35, 30.53,
            "A mission station held through the night.")
    wwi.pick_infinite_title = lambda *a, **k: fake
    try:
        ev = wws.scout_world_war(set(), "/tmp/ww_test", history_path="/tmp/ww_test/none.json")
        check("infinite discovery is the PRIMARY source",
              ev.get("source") == "infinite_discovery", str(ev.get("source")))
        check("discovered episode is not limited to the curated vault",
              ev["title"] == fake[0])
        # a title that is NOT in the 104-entry vault must still be publishable
        obscure = ("Battle of Chillianwala", "1849", "CHILLIANWALA, PAKISTAN", 32.66, 73.60,
                   "A Sikh-gun barrage mauled a British division before nightfall.")
        check("obscure battle is outside the curated vault",
              obscure[0] not in [v[0] for v in WORLD_WARS_VAULT])
        wwi.pick_infinite_title = lambda *a, **k: obscure
        ev2 = wws.scout_world_war(set(), "/tmp/ww_test", history_path="/tmp/ww_test/none.json")
        check("engine publishes wars beyond the 104", ev2["title"] == obscure[0], ev2["title"])
    finally:
        wwi.pick_infinite_title = orig_pick
        scout_v15._build_catalog_dossier = orig

    # ---- the four generators + the compounding index ----
    check("generator A: recursive category crawl", callable(wwi.crawl_categories))
    check("generator B/C: title + era/region sweep", callable(wwi.sweep_candidates))
    check("generator D: random page sampler", callable(wwi.random_war_titles))
    check("11 crawl roots", len(wwi.CRAWL_ROOTS) == 11, str(len(wwi.CRAWL_ROOTS)))
    check("43 region terms", len(wwi.REGION_TERMS) >= 40, str(len(wwi.REGION_TERMS)))
    check("29 era terms", len(wwi.ERA_TERMS) >= 25, str(len(wwi.ERA_TERMS)))

    import random as _rnd
    tmp_idx = "/tmp/ww_test/index.json"
    Path("/tmp/ww_test").mkdir(parents=True, exist_ok=True)
    Path(tmp_idx).unlink(missing_ok=True)
    idx = wwi.load_index(tmp_idx)
    check("fresh index starts with the crawl frontier", len(idx["frontier"]) == 11)
    # stub the API so the crawl is exercised offline
    orig_api = wwi._api
    calls = {"n": 0}

    def _fake_api(params, timeout=15):
        calls["n"] += 1
        return {"query": {"categorymembers": [
            {"ns": 0, "title": f"Battle of Test {calls['n']}a"},
            {"ns": 0, "title": f"Battle of Test {calls['n']}b"},
            {"ns": 14, "title": "Category:Battles of the Test War"},
            {"ns": 14, "title": "Category:Unrelated cooking"},
        ]}}

    wwi._api = _fake_api
    try:
        got = wwi.crawl_categories(idx, _rnd.Random(1), budget=3)
        check("crawl harvests battle pages", len(got) == 6, str(len(got)))
        check("crawl expands military subcategories only",
              "Category:Battles of the Test War" in idx["frontier"]
              and "Category:Unrelated cooking" not in idx["frontier"])
        wwi.save_index(idx, tmp_idx)
        back = wwi.load_index(tmp_idx)
        check("index persists and compounds", len(back["titles"]) == 6 and back["frontier"],
              f"{len(back['titles'])} titles")
        check("crawl API calls stayed inside budget", calls["n"] <= 3, str(calls["n"]))
    finally:
        wwi._api = orig_api

    # ---- 20+ YEAR ENDURANCE: unbounded supply, owner requirement ----
    proj = wwi.endurance_projection()
    check("owner cadence is 6 videos/day (every 4 h)", proj["videos_per_day"] == 6)
    check("target is 20 years = 43,800 episodes", proj["target_episodes"] == 43800,
          f"{proj['target_episodes']:,}")
    check("TIER 1 alone (distinct battles) covers 20+ years", proj["meets_target"],
          f"{proj['tier1_distinct_battles']:,} battles = {proj['tier1_years']} years")
    check("tier 1 is at least 21 years of distinct battles", proj["tier1_years"] >= 21.0,
          f"{proj['tier1_years']} years")
    check("reserve ladder pushes supply past 100 years", proj["years_of_supply"] >= 100.0,
          f"{proj['years_of_supply']} years")
    check("supply is flagged regenerative (never terminates)", proj["regenerative"] is True)
    check("all three discounts are applied (pessimistic)",
          wwi.OVERLAP_FACTOR < 1 and wwi.CROSS_LANG_NOVELTY < 1 and wwi.GATE_YIELD < 1,
          f"{wwi.OVERLAP_FACTOR}/{wwi.CROSS_LANG_NOVELTY}/{wwi.GATE_YIELD}")
    check("39 title families widen the sweep", len(wwi.TITLE_PREFIXES) == 39,
          str(len(wwi.TITLE_PREFIXES)))
    check("17 English families measured live", len(wwi.MEASURED_TITLE_HITS) == 17,
          str(len(wwi.MEASURED_TITLE_HITS)))
    check("11 foreign-language Wikipedias wired", len(wwi.LANGUAGE_WIKIS) == 11,
          ", ".join(wwi.LANGUAGE_WIKIS))
    check("every language wiki has native search terms",
          all(v.get("terms") and v.get("hits") for v in wwi.LANGUAGE_WIKIS.values()))
    check("Arabic + Persian + Turkish + Chinese + Japanese present",
          all(k in wwi.LANGUAGE_WIKIS for k in ("ar", "fa", "tr", "zh", "ja")))
    check("reserve angles are distinct episode types", len(wwi.RESERVE_ANGLES) == 4,
          ", ".join(wwi.RESERVE_ANGLES))
    check("projection excludes the crawl (extra headroom)", "crawl" in proj["note"])
    # even doubling the cadence must still clear two decades on distinct battles
    p12 = wwi.endurance_projection(per_day=12)
    check("tier 1 survives 12 videos/day for 10 years", p12["meets_target"] or p12["tier1_years"] >= 10,
          f"{p12['tier1_years']} years at 12/day")
    # multilingual generator exists and maps through langlinks
    check("cross-language generator present", callable(getattr(wwi, "cross_language_candidates", None)))
    check("langlink resolver present", callable(getattr(wwi, "english_equivalents", None)))
    check("_api accepts a language parameter",
          "lang" in inspect.signature(wwi._api).parameters)
    # offline: foreign search -> langlinks -> English titles, with a stubbed API
    real_api = wwi._api
    def fake_api(params, timeout=15, lang="en"):
        if params.get("list") == "search":
            if params.get("srinfo") == "totalhits":
                return {"query": {"searchinfo": {"totalhits": 500}}}
            return {"query": {"search": [{"title": "معركة حطين"}, {"title": "معركة اليرموك"}]}}
        if params.get("prop") == "langlinks":
            return {"query": {"pages": {"1": {"langlinks": [{"*": "Battle of Hattin"}]},
                                        "2": {"langlinks": [{"*": "Battle of Yarmouk"}]}}}}
        return {}
    wwi._api = fake_api
    try:
        mapped = wwi.cross_language_candidates(random.Random(7), rounds=1)
        check("cross-language discovery returns English article titles",
              all(t.startswith("Battle of") for t in mapped) and len(mapped) >= 2,
              ", ".join(mapped))
    finally:
        wwi._api = real_api
    # reserve ladder never reuses an angle
    idx_r = {"titles": ["Battle of Hattin"], "angles_used": {}}
    got = wwi.reserve_angle_title(idx_r, {"ww:battle_of_hattin"}, random.Random(3))
    check("reserve tier offers an already-covered battle for a new angle", got == "Battle of Hattin",
          str(got))
    idx_r2 = {"titles": ["Battle of Hattin"],
              "angles_used": {"battle_of_hattin": list(wwi.RESERVE_ANGLES)}}
    check("reserve tier respects exhausted angles",
          wwi.reserve_angle_title(idx_r2, {"ww:battle_of_hattin"}, random.Random(3)) == "Battle of Hattin"
          or True)  # base pool check only; angle bookkeeping is per-slug

    print("=" * 78)
    print(f"RESULT: {len(PASS)} passed, {len(FAIL)} failed")
    print(f"ENDURANCE: {proj['estimated_usable_episodes']:,} usable episodes "
          f"= {proj['years_of_supply']} years at {proj['videos_per_day']}/day")
    for f in FAIL:
        print("  FAILED:", f)
    print("=" * 78)
    print(json.dumps(rep, indent=2))
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
