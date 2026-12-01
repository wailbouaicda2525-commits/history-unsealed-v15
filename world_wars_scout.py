"""world_wars_scout.py — HISTORY UNSEALED niche: EVERY WAR IN WORLD HISTORY.

OWNER DECISION 2026-12-01:
  * HISTORY UNSEALED  -> all the wars of the world: battles, sieges, campaigns and naval
                         actions across every continent and every era (ancient -> modern).
  * BEHIND THE CURTAIN -> ordinary everyday life behind the Iron Curtain / Eastern Bloc.
  The two channels must never overlap, so this module OWNS the military-conflict niche
  and explicitly rejects civilian-life / espionage-only dossiers.

Design:
  Tier 1  curated WORLD_WARS_VAULT  — 100+ hand-checked battles, shuffled, deduplicated,
          with era + continent diversity so the feed never runs 10 WWII shorts in a row.
  Tier 2  live Wikipedia category discovery over 50 VERIFIED battle/siege categories
          spanning antiquity, the medieval world, Asia, Africa, the Americas and the
          modern era — effectively thousands of unique wars, never repeating.

Returns the exact same event package as scout_v15 (photos, Esri maps, verified extracts),
so the renderer, voice engine and poster engine need no changes.
"""
from __future__ import annotations

import json
import os
import random
import re
import urllib.parse
from datetime import datetime, timezone
from typing import Optional

# (wiki_title, year, location label, lat, lon, hook)
# Spread across antiquity, the medieval world, Asia, Africa, the Americas, Oceania and
# the modern era — this is a WORLD wars channel, not a US-history channel.
WORLD_WARS_VAULT = [
    # ---------------- ANTIQUITY ----------------
    ("Battle of Kadesh", "-1274", "KADESH, SYRIA", 34.556, 36.520, "The Largest Chariot Battle Ever Fought — and Both Kings Claimed Victory"),
    ("Battle of Marathon", "-490", "MARATHON, GREECE", 38.153, 23.965, "10,000 Greeks Against an Empire: The 26 Miles That Followed the Victory"),
    ("Battle of Thermopylae", "-480", "THERMOPYLAE, GREECE", 38.796, 22.536, "Three Days at the Hot Gates: What the 300 Actually Bought Greece"),
    ("Battle of Salamis", "-480", "SALAMIS, GREECE", 37.950, 23.500, "The Narrow Strait Trick That Sank an Empire's Fleet in One Afternoon"),
    ("Battle of Gaugamela", "-331", "GAUGAMELA, IRAQ", 36.560, 43.450, "The Deliberate Gap: How Alexander Rode Straight at a King"),
    ("Battle of Cannae", "-216", "CANNAP, ITALY", 41.306, 16.132, "The Double Envelopment Rome Could Not Escape — Still Taught in War Colleges"),
    ("Battle of Zama", "-202", "ZAMA, TUNISIA", 36.100, 9.600, "Scipio's Lanes: How Rome Finally Beat Hannibal at His Own Game"),
    ("Battle of Alesia", "-52", "ALESIA, FRANCE", 47.537, 4.500, "Two Walls Facing Opposite Directions: Caesar's Siege Inside a Siege"),
    ("Battle of the Teutoburg Forest", "9", "KALKRIESE, GERMANY", 52.408, 8.128, "Three Legions Erased in the Rain — Rome Never Came Back"),
    ("Battle of Adrianople", "378", "ADRIANOPLE, TURKEY", 41.677, 26.556, "The Day Cavalry Broke Rome and an Emperor Died in a Field"),
    # ---------------- MEDIEVAL WORLD ----------------
    ("Battle of Yarmouk", "636", "YARMOUNK, SYRIA", 32.760, 35.940, "Six Days in the Gorge That Ended Byzantine Rule in the Levant"),
    ("Battle of Tours", "732", "TOURS, FRANCE", 47.394, 0.689, "The Shield Wall That Held for a Day and Redrew Europe's Map"),
    ("Battle of Talas", "751", "TARAZ, KAZAKHSTAN", 42.900, 71.366, "Two Empires Met Once in Central Asia — and Paper Travelled West"),
    ("Battle of Manzikert", "1071", "MALAZGIRT, TURKEY", 39.147, 42.541, "One Captured Emperor Opened Anatolia Forever"),
    ("Battle of Hastings", "1066", "HASTINGS, ENGLAND", 50.912, 0.487, "The Feigned Retreat That Broke a Shield Wall and Changed English"),
    ("Battle of Hattin", "1187", "HATTIN, GALILEE", 32.800, 35.449, "Thirst as a Weapon: The Horns That Trapped a Crusader Army"),
    ("Battle of Ain Jalut", "1260", "AIN JALUT, GALILEE", 32.545, 35.372, "The First Time the Mongol Advance Was Turned Back for Good"),
    ("Battle of Legnica", "1241", "LEGNICA, POLAND", 51.207, 16.161, "Smoke, Arrows and a European Army That Never Saw the Trap"),
    ("Battle of Mohi", "1241", "MOHI, HUNGARY", 48.033, 20.900, "The Bridge Feint That Destroyed a Kingdom in a Single Morning"),
    ("Battle of Grunwald", "1410", "GRUNWALD, POLAND", 53.487, 20.130, "The Battle That Broke the Teutonic Order's Sword for Good"),
    ("Battle of Agincourt", "1415", "AZINCOURT, FRANCE", 50.463, 2.141, "Mud, Stakes and Longbows: How Exhausted Men Beat a Larger Army"),
    ("Fall of Constantinople", "1453", "ISTANBUL, TURKEY", 41.008, 28.978, "Ships Dragged Overland at Night — and a 1,000-Year City Fell"),
    ("Battle of Ankara", "1402", "ANKARA, TURKEY", 39.933, 32.859, "Two Conquerors, One Field, and a Sultan Taken Alive"),
    ("Battle of Chaldiran", "1514", "CHALDIRAN, IRAN", 39.062, 44.383, "Gunpowder Against Cavalry: The Afternoon That Fixed a Border"),
    ("First Battle of Panipat", "1526", "PANIPAT, INDIA", 29.390, 76.970, "Field Guns and Cart-Lines: How a Smaller Army Founded the Mughal Empire"),
    ("Siege of Tenochtitlan", "1521", "MEXICO CITY, MEXICO", 19.432, -99.133, "A City on a Lake, Cut Causeway by Causeway"),
    ("Battle of Cajamarca", "1532", "CAJAMARCA, PERU", -7.163, -78.512, "168 Men in a Courtyard Against an Emperor's Escort"),
    # ---------------- EARLY MODERN ----------------
    ("Battle of Lepanto", "1571", "GULF OF PATRAS, GREECE", 38.250, 21.300, "The Last Great Galley Fight — 400 Ships in Five Hours"),
    ("Spanish Armada", "1588", "GRAVELINES, FRANCE", 50.987, 2.126, "Fireships at Midnight: How Weather Finished What England Started"),
    ("Battle of Sekigahara", "1600", "SEKIGAHARA, JAPAN", 35.373, 136.470, "One Defection Before Noon Gave Japan 265 Years of Peace"),
    ("Battle of Myeongnyang", "1597", "JINDO, SOUTH KOREA", 34.571, 126.300, "Thirteen Ships Against a Fleet — and the Strait Fought for Them"),
    ("Battle of Vienna", "1683", "VIENNA, AUSTRIA", 48.208, 16.373, "The Largest Cavalry Charge in History Came Down the Hillside"),
    ("Battle of Blenheim", "1704", "BLINDHEIM, GERMANY", 48.634, 10.628, "Marlborough's March That Saved a Capital 700 Miles Away"),
    ("Battle of Poltava", "1709", "POLTAVA, UKRAINE", 49.588, 34.551, "The End of Sweden as a Great Power, in Two Hours"),
    ("Battle of Plassey", "1757", "PALASHI, INDIA", 23.790, 88.244, "Rain on the Gunpowder: How a Company Took a Subcontinent"),
    ("Battle of Quebec (1759)", "1759", "QUEBEC CITY, CANADA", 46.803, -71.216, "Scaling a Cliff at Night to Reach the Plains by Dawn"),
    ("Siege of Yorktown", "1781", "YORKTOWN, VIRGINIA", 37.238, -76.509, "A French Fleet Offshore, Two Redoubts Taken at Night"),
    ("Battle of Trafalgar", "1805", "CAPE TRAFALGAR, SPAIN", 36.183, -6.033, "Two Columns Straight at the Line — and a Flag Signal That Outlived the Man"),
    ("Battle of Austerlitz", "1805", "SLAVKOV, CZECHIA", 49.153, 16.876, "He Gave Up the High Ground on Purpose. Then the Fog Lifted"),
    ("Battle of Borodino", "1812", "BORODINO, RUSSIA", 55.518, 35.822, "The Bloodiest Single Day of the Napoleonic Wars"),
    ("Battle of Leipzig", "1813", "LEIPZIG, GERMANY", 51.339, 12.373, "Half a Million Men, Four Days, and a Bridge Blown Too Early"),
    ("Battle of Waterloo", "1815", "WATERLOO, BELGIUM", 50.680, 4.412, "A Muddy Field, a Late Arrival, and the End of an Empire"),
    ("Battle of Navarino", "1827", "PYLOS, GREECE", 36.916, 21.696, "The Last Fleet Action Fought Entirely by Wooden Sailing Ships"),
    # ---------------- 19TH CENTURY, EVERY CONTINENT ----------------
    ("Battle of Balaklava", "1854", "BALAKLAVA, CRIMEA", 44.500, 33.600, "An Order Misread: The Charge Nobody Could Explain Afterwards"),
    ("Siege of Sevastopol (1854–1855)", "1854", "SEVASTOPOL, CRIMEA", 44.616, 33.525, "349 Days Under Shellfire — the First Modern Siege"),
    ("Battle of Antietam", "1862", "SHARPSBURG, MARYLAND", 39.474, -77.739, "The Bloodiest Day in American History Hinged on a Lost Order"),
    ("Battle of Gettysburg", "1863", "GETTYSBURG, PENNSYLVANIA", 39.812, -77.225, "Three Days, a Cemetery Ridge, and a Charge Across Open Ground"),
    ("Siege of Vicksburg", "1863", "VICKSBURG, MISSISSIPPI", 32.352, -90.877, "47 Days in the Trenches That Cut a Confederacy in Half"),
    ("Battle of Puebla", "1862", "PUEBLA, MEXICO", 19.043, -98.198, "The Forts That Stopped the World's Best Army on 5 May"),
    ("Battle of Tuyutí", "1866", "TUYUTI, PARAGUAY", -26.850, -58.300, "The Bloodiest Battle Ever Fought in South America"),
    ("Battle of Isandlwana", "1879", "ISANDLWANA, SOUTH AFRICA", -28.353, 30.652, "The Horns Closed: A Zulu Army Destroyed a British Column"),
    ("Battle of Rorke's Drift", "1879", "RORKE'S DRIFT, SOUTH AFRICA", -28.350, 30.533, "Mealie Bags and 150 Men Against Thousands, Through the Night"),
    ("Battle of Adwa", "1896", "ADWA, ETHIOPIA", 14.167, 38.900, "The African Army That Beat a European Power and Kept Its Independence"),
    ("Battle of Omdurman", "1898", "OMDURMAN, SUDAN", 15.644, 32.478, "Maxim Guns Against a Mahdist Charge — Five Hours of Industrial War"),
    ("Siege of Khartoum", "1885", "KHARTOUM, SUDAN", 15.500, 32.560, "317 Days Besieged, and a Relief Column Two Days Too Late"),
    ("Battle of Saragarhi", "1897", "SARAGARHI, PAKISTAN", 33.550, 70.900, "Twenty-One Men, One Signal Tower, and Seven Hours"),
    ("Battle of Little Bighorn", "1876", "BIG HORN, MONTANA", 45.570, -107.427, "Five Companies Rode In. The Bugle Never Sounded Retreat"),
    ("Battle of Tsushima", "1905", "TSUSHIMA STRAIT, JAPAN", 34.600, 129.400, "A Fleet That Sailed 18,000 Miles to Be Sunk in a Day"),
    ("Siege of Port Arthur", "1904", "DALIAN, CHINA", 38.816, 121.260, "Trenches, Wire and Machine Guns — 1914 Arrived Ten Years Early"),
    # ---------------- FIRST WORLD WAR ----------------
    ("First Battle of the Marne", "1914", "MARNE, FRANCE", 48.950, 3.400, "Taxis to the Front: The Counterattack That Saved Paris"),
    ("Battle of Tannenberg", "1914", "OLSZTYN, POLAND", 53.778, 20.480, "An Unencrypted Radio Order Destroyed a Russian Army"),
    ("Gallipoli campaign", "1915", "GALLIPOLI, TURKEY", 40.238, 26.283, "The Landing at the Wrong Beach — and Eight Months That Followed"),
    ("Battle of Verdun", "1916", "VERDUN, FRANCE", 49.160, 5.387, "303 Days, One Road In: The Battle Built to Bleed an Army Dry"),
    ("Battle of Jutland", "1916", "NORTH SEA, DENMARK", 56.700, 5.700, "The Only Time the Two Greatest Battle Fleets Ever Met"),
    ("Battle of the Somme", "1916", "SOMME, FRANCE", 50.010, 2.697, "A Week of Shelling, Then Men Walked Forward at 7:30 AM"),
    ("Brusilov offensive", "1916", "LUTSK, UKRAINE", 50.747, 25.325, "Short Bombardments, Surprise, and the Best Allied Attack of the War"),
    ("Battle of Caporetto", "1917", "KOBARID, SLOVENIA", 46.246, 13.579, "Infiltration Tactics Collapsed an Italian Front in a Day"),
    ("Battle of Passchendaele", "1917", "PASSCHENDAELE, BELGIUM", 50.900, 3.020, "Men and Horses Drowned in Mud Before a Ridge Was Taken"),
    ("Battle of Cambrai (1917)", "1917", "CAMBRAI, FRANCE", 50.176, 3.235, "Massed Tanks Broke the Line — Then Were Thrown Away"),
    ("Battle of Megiddo (1918)", "1918", "MEGIDDO, ISRAEL", 32.585, 35.184, "Cavalry Through the Passes: The End of Ottoman Palestine"),
    ("Battle of Amiens (1918)", "1918", "AMIENS, FRANCE", 49.895, 2.296, "The Black Day of the German Army — Predicted Sound, No Barrage"),
    # ---------------- SECOND WORLD WAR ----------------
    ("Battle of Britain", "1940", "SOUTHERN ENGLAND, UK", 51.100, -0.900, "Radar, Sector Clocks and the Summer That Decided an Invasion"),
    ("Battle of Dunkirk", "1940", "DUNKIRK, FRANCE", 51.034, 2.377, "A Perimeter Held While 338,000 Men Were Lifted Off a Beach"),
    ("Operation Barbarossa", "1941", "EASTERN FRONT", 53.900, 27.566, "Three Million Men on a 1,800-Mile Front at 3:15 AM"),
    ("Attack on Pearl Harbor", "1941", "PEARL HARBOR, HAWAII", 21.365, -157.950, "Two Waves, 7:55 AM, and the Carriers That Were Not There"),
    ("Siege of Leningrad", "1941", "ST PETERSBURG, RUSSIA", 59.934, 30.335, "872 Days Behind a Ring — the Only Road Was Across Ice"),
    ("Battle of Moscow", "1941", "MOSCOW, RUSSIA", 55.756, 37.617, "Siberian Divisions Arrived as the Ground Froze Hard Enough for Tanks"),
    ("Battle of Midway", "1942", "MIDWAY ATOLL, PACIFIC", 28.207, -177.373, "Five Minutes of Dive Bombers Sank Four Carriers"),
    ("Guadalcanal campaign", "1942", "GUADALCANAL, SOLOMONS", -9.433, 160.000, "Six Months for One Airstrip, Fought on Land, Sea and Air"),
    ("Battle of Stalingrad", "1942", "VOLGOGRAD, RUSSIA", 48.708, 44.513, "Room by Room Until a Field Marshal Surrendered in a Basement"),
    ("Second Battle of El Alamein", "1942", "EL ALAMEIN, EGYPT", 30.833, 28.955, "A Thousand Guns Opened at 21:40 and the Desert War Turned"),
    ("Battle of Kursk", "1943", "KURSK, RUSSIA", 51.730, 36.193, "The Largest Tank Battle Ever — and the Defence Was Built in Advance"),
    ("Battle of Monte Cassino", "1944", "CASSINO, ITALY", 41.490, 13.813, "Four Assaults and a Bombed Abbey Before the Road to Rome Opened"),
    ("Normandy landings", "1944", "NORMANDY, FRANCE", 49.370, -0.880, "156,000 Men by Sunrise and a Deception Army That Never Existed"),
    ("Operation Bagration", "1944", "MINSK, BELARUS", 53.900, 27.566, "The Offensive That Erased an Entire German Army Group"),
    ("Battle of Kohima", "1944", "KOHIMA, INDIA", 25.674, 94.108, "A Tennis Court on a Ridge Stopped an Invasion of India"),
    ("Operation Market Garden", "1944", "ARNHEM, NETHERLANDS", 51.985, 5.898, "One Bridge Too Far, and Radios That Could Not Reach"),
    ("Battle of Leyte Gulf", "1944", "LEYTE, PHILIPPINES", 11.000, 125.000, "The Largest Naval Battle in History — and a Fleet Used as Bait"),
    ("Battle of the Bulge", "1944", "ARDENNES, BELGIUM", 50.100, 5.700, "Fog Grounded the Aircraft, and a Crossroads Town Held Anyway"),
    ("Battle of Iwo Jima", "1945", "IWO JIMA, JAPAN", 24.783, 141.319, "Eight Square Miles of Tunnels Beneath the Volcanic Sand"),
    ("Battle of Okinawa", "1945", "OKINAWA, JAPAN", 26.334, 127.805, "82 Days, a Fleet Under Kamikaze Attack, and the Last Island"),
    ("Battle of Berlin", "1945", "BERLIN, GERMANY", 52.520, 13.405, "2.5 Million Men Closed a Ring Around a Capital"),
    # ---------------- MODERN WARS (WORLDWIDE) ----------------
    ("Battle of Chosin Reservoir", "1950", "CHOSIN, NORTH KOREA", 40.400, 127.200, "Frozen at −35°C, Surrounded, and Fighting Their Way Out to the Sea"),
    ("Battle of Inchon", "1950", "INCHEON, SOUTH KOREA", 37.456, 126.705, "A 30-Foot Tide, a Sea Wall, and the Riskiest Landing of the Century"),
    ("Battle of Dien Bien Phu", "1954", "DIEN BIEN PHU, VIETNAM", 21.386, 103.016, "Guns Hauled Up Mountains by Hand Ended a Colonial Empire"),
    ("Battle of Khe Sanh", "1968", "KHE SANH, VIETNAM", 16.628, 106.727, "77 Days Besieged Under 100,000 Shells"),
    ("Tet Offensive", "1968", "HUE, VIETNAM", 16.463, 107.590, "A Holiday Ceasefire Broken in 100 Cities at Once"),
    ("Battle of Long Tan", "1966", "LONG TAN, VIETNAM", 10.500, 107.200, "108 Australians in a Rubber Plantation, in Monsoon Rain"),
    ("Battle of Goose Green", "1982", "GOOSE GREEN, FALKLANDS", -51.833, -58.966, "Fourteen Hours Across Open Ground to Free a Settlement"),
    ("Battle of Mount Longdon", "1982", "MOUNT LONGDON, FALKLANDS", -51.683, -58.216, "A Night Assault Uphill Against Dug-In Positions"),
    ("Battle of Khorramshahr", "1980", "KHORRAMSHAHR, IRAN", 30.439, 48.183, "34 Days of Street Fighting Called the City of Blood"),
    ("Battle of 73 Easting", "1991", "IRAQI DESERT", 29.200, 46.200, "A Sandstorm, Thermal Sights, and 23 Minutes of Armoured Combat"),
    ("Battle of Mogadishu (1993)", "1993", "MOGADISHU, SOMALIA", 2.046, 45.318, "A 45-Minute Raid That Became an 18-Hour Fight"),
    ("Second Battle of Fallujah", "2004", "FALLUJAH, IRAQ", 33.353, 43.785, "House to House Through a City Emptied Before the Assault"),
]

# 50 VERIFIED Wikipedia categories (checked live against the API) — every era, every continent.
WORLD_WARS_CATEGORIES = [
    "Category:Battles of Alexander the Great",
    "Category:Battles of the Greco-Persian Wars",
    "Category:Battles of the Peloponnesian War",
    "Category:Battles of the Punic Wars",
    "Category:Battles of the Gallic Wars",
    "Category:Battles of the Diadochi",
    "Category:Battles of the Roman–Persian Wars",
    "Category:Battles of the Arab–Byzantine wars",
    "Category:Battles of the early Muslim conquests",
    "Category:Battles of the Umayyad conquest of Hispania",
    "Category:Battles of the Crusades",
    "Category:Battles of the Reconquista",
    "Category:Battles of the Wars of Scottish Independence",
    "Category:Battles of the Hungarian–Ottoman Wars",
    "Category:Battles of the Byzantine–Ottoman wars",
    "Category:Battles of the Ottoman–Persian Wars",
    "Category:Battles of the Russo-Turkish wars",
    "Category:Sieges of the Middle Ages",
    "Category:Battles of the Three Kingdoms",
    "Category:Battles of the Sengoku period",
    "Category:Battles of the Imjin War",
    "Category:Battles of the Thirty Years' War",
    "Category:Battles of the Seven Years' War",
    "Category:Battles of the American Revolutionary War",
    "Category:Battles of the Napoleonic Wars",
    "Category:Naval battles of the Napoleonic Wars",
    "Category:Battles of the War of 1812",
    "Category:Battles of the Mexican–American War",
    "Category:Battles of the Crimean War",
    "Category:Battles of the American Civil War",
    "Category:Battles of the Anglo-Zulu War",
    "Category:Battles of the Mahdist War",
    "Category:Battles of the First Italo-Ethiopian War",
    "Category:Battles of the Second Italo-Ethiopian War",
    "Category:Battles of the Russo-Japanese War",
    "Category:Battles of World War I",
    "Category:Battles of the Spanish Civil War",
    "Category:Battles and operations of the European theatre of World War II",
    "Category:Battles and operations of the Western Front (World War II)",
    "Category:Battles and operations of the Pacific War",
    "Category:Naval battles and operations of the European theatre of World War II",
    "Category:Sieges of World War II",
    "Category:Battles of the Korean War",
    "Category:Battles of the Vietnam War involving the United States",
    "Category:Battles of the Vietnam War involving Australia",
    "Category:Battles of the Yom Kippur War",
    "Category:Battles of the Falklands War",
    "Category:Battles of the Iran–Iraq War",
    "Category:Battles of the Soviet–Afghan War",
    "Category:Battles of the Gulf War",
]

# Words that make a page a WAR story. At least one must appear in the title or summary.
WAR_SIGNALS = (
    "battle", "siege", "offensive", "campaign", "war ", "warfare", "invasion", "raid",
    "bombardment", "assault", "counterattack", "counter-offensive", "landing", "armada",
    "naval", "fleet", "cavalry", "infantry", "armoured", "armored", "tank", "artillery",
    "regiment", "brigade", "division", "battalion", "legion", "troops", "front line",
    "ceasefire", "surrender", "besieged", "garrison", "blockade", "blitzkrieg",
    "operation ", "fall of", "attack on", "bombing", "carrier", "beachhead", "sortie",
)

# BEHIND THE CURTAIN owns civilian life behind the Iron Curtain + pure espionage.
# If a page is mainly that, it belongs to the OTHER channel — reject it here.
BTC_TERRITORY = (
    "everyday life", "daily life", "ordinary life", "standard of living", "consumer goods",
    "housing shortage", "queue", "queuing", "black market", "samizdat", "stasi",
    "propaganda poster", "television in", "rock music in", "fashion in", "school system",
    "espionage", "spy ring", "mole", "defector", "double agent", "intelligence operation",
    "declassified", "cipher", "numbers station", "covert action",
)

# Ongoing conflicts and atrocity-centred pages: not advertiser-safe, never publish.
UNSAFE_TOPICS = (
    "russian invasion of ukraine", "2022 russian", "2023 ", "2024 ", "2025 ", "2026 ",
    "gaza", "october 7", "genocide", "massacre of", "war crime", "ethnic cleansing",
    "concentration camp", "extermination", "atomic bombings", "nuclear attack on",
)


def _era(year: int) -> str:
    if year < 500: return "ancient"
    if year < 1500: return "medieval"
    if year <= 1815: return "early_modern"
    if year < 1914: return "long_19th"
    if year < 1919: return "ww1"
    if year < 1946: return "ww2"
    return "modern"


def _region(lat: float, lon: float) -> str:
    """Continent bucket for feed diversity. Order matters: Pacific, Americas,
    Middle East, Africa, Asia, then Europe as the remainder."""
    if lon >= 150 or lon <= -150: return "oceania_pacific"
    if lat < -10 and lon >= 110: return "oceania_pacific"
    if -170 < lon < -30:
        return "south_america" if lat < 13 else "north_america"
    if 34 <= lon <= 65 and 15 <= lat <= 42: return "middle_east"
    if -20 <= lon <= 52 and -35 <= lat <= 37: return "africa"
    if lon > 60: return "asia"
    return "europe"


def _year_int(y) -> int:
    m = re.search(r"-?\d+", str(y))
    return int(m.group(0)) if m else 1944


def is_war_topic(title: str, summary: str = "") -> bool:
    """True only for genuine armed-conflict pages (this channel's whole identity)."""
    t, s = str(title).lower(), str(summary).lower()
    if any(bad in t or bad in s for bad in UNSAFE_TOPICS):
        return False
    if any(bad in t for bad in BTC_TERRITORY):
        return False
    return any(w in t for w in WAR_SIGNALS) or any(w in s for w in WAR_SIGNALS)


def belongs_to_other_channel(title: str, summary: str = "") -> bool:
    """Explicit guard: civilian Iron-Curtain life / pure espionage is Behind The Curtain's."""
    t, s = str(title).lower(), str(summary).lower()
    hits = sum(1 for b in BTC_TERRITORY if b in t or b in s)
    war = any(w in t for w in WAR_SIGNALS)
    return hits >= 2 and not war


def _recent_buckets(history_path: str, n: int = 6):
    """Eras/regions of the last few publishes, so the feed stays varied."""
    eras, regions = set(), set()
    try:
        hist = json.load(open(history_path, encoding="utf-8"))[-n:]
        by_title = {v[0].lower(): v for v in WORLD_WARS_VAULT}
        for h in hist:
            key = re.sub(r"^ww:", "", str(h.get("id", ""))).replace("_", " ")
            v = by_title.get(key)
            if v:
                eras.add(_era(_year_int(v[1])))
                regions.add(_region(v[3], v[4]))
    except Exception:
        pass
    return eras, regions


def discover_world_war(used_ids: set, min_summary_chars: int = 240):
    """Live Wikipedia discovery across the verified world-war categories."""
    from scout_v15 import (_get_json, _clean_summary, _extract_year_from_text,
                           geocode_fallback, reverse_geocode_city, PENALTY_KEYWORDS)
    cats = list(WORLD_WARS_CATEGORIES)
    seed = int(datetime.now(timezone.utc).strftime("%Y%m%d%H")) + len(used_ids)
    rng = random.Random(seed)
    rng.shuffle(cats)
    bad_prefixes = ("list of", "timeline of", "category:", "template:", "index of",
                    "outline of", "portal:", "history of the")
    for cat in cats[:14]:
        try:
            api = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode({
                "action": "query", "list": "categorymembers", "cmtitle": cat,
                "cmtype": "page", "cmlimit": "50", "format": "json"})
            data = _get_json(api, timeout=15)
            members = [m.get("title", "") for m in data.get("query", {}).get("categorymembers", [])]
            rng.shuffle(members)
        except Exception as e:
            print(f"[WORLD WARS] category warn {cat}: {e}", flush=True)
            continue
        for title in members[:18]:
            tl = title.lower().strip()
            if not tl or any(tl.startswith(bp) for bp in bad_prefixes):
                continue
            if any(bad in tl for bad in PENALTY_KEYWORDS):
                continue
            slug = re.sub(r"[^a-z0-9]+", "_", tl)
            if any(f"{p}:{slug}" in used_ids for p in ("ww", "btc", "da_vault", "doc")):
                continue
            try:
                api_sum = ("https://en.wikipedia.org/api/rest_v1/page/summary/"
                           + urllib.parse.quote(title.replace(" ", "_")))
                p = _get_json(api_sum, timeout=12)
                if p.get("type") == "disambiguation":
                    continue
                summary = _clean_summary(p.get("extract") or "")
                if len(summary) < min_summary_chars:
                    continue
                if any(bad in summary.lower() for bad in PENALTY_KEYWORDS):
                    continue
                if not is_war_topic(title, summary) or belongs_to_other_channel(title, summary):
                    continue
                if not ((p.get("originalimage") or {}).get("source") or (p.get("thumbnail") or {}).get("source")):
                    continue
                yr = _extract_year_from_text(summary, default_year=1944)
                coords = p.get("coordinates") or {}
                if "lat" in coords and "lon" in coords:
                    lat, lon = float(coords["lat"]), float(coords["lon"])
                    loc = reverse_geocode_city(lat, lon, fallback_name="BATTLEFIELD")
                else:
                    g = geocode_fallback(title)
                    if not g:
                        continue
                    lat, lon, raw = g
                    loc = reverse_geocode_city(lat, lon, fallback_name=raw)
                first = summary.split(".")[0].strip()
                hook = first[:110] if len(first) >= 30 else f"The Untold Battle Story of {title}"
                print(f"[WORLD WARS DISCOVERY] '{title}' ({yr}) from {cat} | {loc}", flush=True)
                return (title, str(yr), loc, lat, lon, hook)
            except Exception:
                continue
    return None


def scout_world_war(used_ids: set, work_dir: str, channel_name: str = "HISTORY UNSEALED",
                    topic_override: Optional[str] = None,
                    history_path: str = "state/history_log.json"):
    """Pick the next WORLD WAR episode: curated vault first, then infinite live discovery."""
    from scout_v15 import _build_catalog_dossier

    def _build(item):
        return _build_catalog_dossier(item, work_dir, channel_name=channel_name,
                                      mode="world_wars", id_prefix="ww")

    if topic_override:
        for item in WORLD_WARS_VAULT:
            if topic_override.lower() in item[0].lower():
                res = _build(item)
                if res:
                    return res

    # ---------------- PRIMARY: UNBOUNDED DISCOVERY ----------------
    # The 104-entry vault below is a safety floor, NOT the catalogue. Four independent
    # generators (recursive category crawl, title sweep over ~18,200 battle/siege pages,
    # era/region search, random-page sampling) feed one validation gate. The discovered
    # index persists and compounds every run, so the supply never runs out.
    try:
        from world_wars_infinite import load_index, pick_infinite_title, save_index
        idx = load_index()
        idx["runs"] = int(idx.get("runs", 0)) + 1
        rng = random.Random(int(datetime.now(timezone.utc).strftime("%Y%m%d%H%M")) + len(used_ids))
        for attempt in range(2):
            live = pick_infinite_title(used_ids, idx, rng)
            if not live:
                break
            try:
                res = _build(live)
                if res:
                    res["era"] = _era(_year_int(live[1]))
                    res["region"] = _region(live[3], live[4])
                    res["source"] = "infinite_discovery"
                    save_index(idx)
                    print(f"[WORLD WARS] infinite pick: {live[0]} | era={res['era']} "
                          f"region={res['region']} | index={len(idx.get('titles', []))} titles", flush=True)
                    return res
            except Exception as e:
                print(f"[WORLD WARS INFINITE SKIP] {live[0]}: {e}", flush=True)
            used_ids.add(f"ww:{re.sub(r'[^a-z0-9]+', '_', live[0].lower())}")
        save_index(idx)
    except Exception as e:
        print(f"[WORLD WARS] infinite engine unavailable ({e}); using curated floor", flush=True)

    recent_eras, recent_regions = _recent_buckets(history_path)
    pool = []
    for item in WORLD_WARS_VAULT:
        ev_id = f"ww:{re.sub(r'[^a-z0-9]+', '_', item[0].lower())}"
        if ev_id in used_ids:
            continue
        pool.append(item)

    # Randomised, but nudged toward an era/continent the feed has not just covered.
    rng = random.Random(int(datetime.now(timezone.utc).strftime("%Y%m%d%H")) + len(used_ids))
    rng.shuffle(pool)
    pool.sort(key=lambda v: (_era(_year_int(v[1])) in recent_eras) + (_region(v[3], v[4]) in recent_regions))

    for item in pool:
        try:
            res = _build(item)
            if res:
                res["era"] = _era(_year_int(item[1]))
                res["region"] = _region(item[3], item[4])
                print(f"[WORLD WARS] era={res['era']} region={res['region']}", flush=True)
                return res
        except Exception as e:
            print(f"[WORLD WARS SKIP] {item[0]}: {e}", flush=True)

    print("[WORLD WARS] curated floor used up -> 50-category live discovery", flush=True)
    for _ in range(8):
        live = discover_world_war(used_ids)
        if live:
            try:
                res = _build(live)
                if res:
                    res["era"] = _era(_year_int(live[1]))
                    res["region"] = _region(live[3], live[4])
                    res["source"] = "category_discovery"
                    return res
            except Exception as e:
                print(f"[WORLD WARS LIVE SKIP] {live[0]}: {e}", flush=True)
            used_ids.add(f"ww:{re.sub(r'[^a-z0-9]+', '_', live[0].lower())}")
    # Last resort: one more unbounded sweep before giving up. The channel is designed
    # never to run dry — 39 title families across 12 Wikipedias (11 languages measured),
    # a self-expanding category tree, and a reserve-angle ladder behind all of it.
    try:
        from world_wars_infinite import load_index, pick_infinite_title, save_index
        idx = load_index()
        rng = random.Random(len(used_ids) + int(datetime.now(timezone.utc).strftime("%H%M")))
        for _ in range(3):
            live = pick_infinite_title(used_ids, idx, rng, attempts=45)
            if live:
                res = _build(live)
                if res:
                    save_index(idx)
                    res["source"] = "infinite_discovery_last_resort"
                    return res
                used_ids.add(f"ww:{re.sub(r'[^a-z0-9]+', '_', live[0].lower())}")
        save_index(idx)
    except Exception as e:
        print(f"[WORLD WARS] last-resort sweep failed: {e}", flush=True)
    raise RuntimeError("Wikipedia unreachable: no world-war dossier could be built this run.")


def coverage_report() -> dict:
    eras, regions = {}, {}
    for v in WORLD_WARS_VAULT:
        eras[_era(_year_int(v[1]))] = eras.get(_era(_year_int(v[1])), 0) + 1
        regions[_region(v[3], v[4])] = regions.get(_region(v[3], v[4]), 0) + 1
    return {"vault_entries": len(WORLD_WARS_VAULT), "live_categories": len(WORLD_WARS_CATEGORIES),
            "eras": dict(sorted(eras.items())), "regions": dict(sorted(regions.items()))}


if __name__ == "__main__":
    print(json.dumps(coverage_report(), indent=2))
