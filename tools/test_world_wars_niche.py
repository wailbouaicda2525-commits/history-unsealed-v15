"""tools/test_world_wars_niche.py — proves HISTORY UNSEALED is now a WORLD WARS channel,
and that it can never stray into Behind The Curtain's territory.

Run:  .venv/bin/python tools/test_world_wars_niche.py     (offline, no keys, no network)
"""
from __future__ import annotations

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

    print("=" * 78)
    print(f"RESULT: {len(PASS)} passed, {len(FAIL)} failed")
    for f in FAIL:
        print("  FAILED:", f)
    print("=" * 78)
    print(json.dumps(rep, indent=2))
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
