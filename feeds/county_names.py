"""Multilingual county index keyed by Census FIPS. Read only the two fixed feeds.

Wikidata CC0 includes historical units, metropolitan areas and web links of
varying age. Join to the county map by code *and* name. Never request a URL
from a Wikidata record. The .gov registry is used for corroboration, not
for guessing addresses based on a county's name.
"""
from collections import defaultdict
from datetime import date
import csv
import json
import os
from pathlib import Path
import re
import unicodedata
from urllib.parse import urlsplit

from .http_client import get

ROOT = Path(__file__).resolve().parents[1]
WD = "https://query.wikidata.org/sparql"
REGISTRY = "https://raw.githubusercontent.com/cisagov/dotgov-data/main/current-full.csv"
SOURCES = ["https://www.wikidata.org/wiki/Property:P882",
           "https://www.wikidata.org/wiki/Property:P856",
           "https://get.gov/about/data/", REGISTRY,
           "https://www.nyc.gov/main/your-government", "https://www.sf.gov/"]
QUERY = """SELECT ?fips ?item ?en ?zh ?zhs ?fr ?es ?url ?ended WHERE {
 ?item wdt:P882 ?fips .
 OPTIONAL { ?item rdfs:label ?en FILTER(LANG(?en) = "en") }
 OPTIONAL { ?item rdfs:label ?zh FILTER(LANG(?zh) = "zh") }
 OPTIONAL { ?item rdfs:label ?zhs FILTER(LANG(?zhs) = "zh-hans") }
 OPTIONAL { ?item rdfs:label ?es FILTER(LANG(?es) = "es") }
 OPTIONAL { ?item rdfs:label ?fr FILTER(LANG(?fr) = "fr") }
 OPTIONAL { ?item wdt:P856 ?url }
 OPTIONAL { ?item wdt:P576 ?ended }
}"""
# Known identities for entities whose labels differ from the map (island,
# consolidated city, etc.). Do not accept a different entity for these codes.
IDENTITIES = {
    "02110":"Q29445", "06075":"Q13188841", "11001":"Q61",
    "36007":"Q47894", "53051":"Q485301", "60030":"Q1636779",
    "78010":"Q20852568", "78020":"Q28106791", "78030":"Q20851010",
}
# Editorial translations for missing labels, name changes and conflicts in
# the source. Keep the exact English name from TIGER on screen alongside them.
ZH = {
    "02063":"楚加奇人口普查区", "02066":"铜河人口普查区",
    "02105":"胡纳－安贡人口普查区", "02158":"库西尔瓦克人口普查区",
    "02198":"威尔士王子－海德人口普查区", "08063":"基特卡森县",
    "09110":"首府规划区", "09120":"大布里奇波特规划区",
    "09130":"康涅狄格河下游河谷规划区", "09140":"诺格塔克河谷规划区",
    "09150":"康涅狄格东北部规划区", "09160":"西北丘陵规划区",
    "09170":"康涅狄格中南部规划区", "09180":"康涅狄格东南部规划区",
    "09190":"康涅狄格西部规划区", "13127":"格林县（Glynn）",
    "27079":"勒苏尔县", "28057":"伊塔宛巴县", "36047":"金斯县",
    "36085":"里士满县", "37177":"蒂勒尔县", "38081":"萨金特县",
    "46102":"奥格拉拉拉科塔县", "48393":"罗伯茨县", "48457":"泰勒县（Tyler）",
    "54095":"泰勒县（Tyler）", "72049":"库莱布拉", "78010":"圣克罗伊岛",
    "78020":"圣约翰岛", "78030":"圣托马斯岛",
}
ES = {"02066":"Área censal de Copper River", "02105":"Área censal de Hoonah-Angoon",
      "02158":"Área censal de Kusilvak", "08031":"Condado de Denver",
      "60030":"Atolón Rose", "69120":"Municipio de Tinian",
      "78010":"Isla de Santa Cruz", "78020":"Isla de San Juan", "78030":"Isla de Santo Tomás"}
FR = {"02105":"Zone de recensement de Hoonah-Angoon", "02158":"Zone de recensement de Kusilvak",
      "78010":"Île Sainte-Croix", "78020":"Île Saint John", "78030":"Île Saint Thomas"}
ALIASES = {
    "06059":["橙县"], "06065":["河滨县"], "06067":["沙加缅度县"],
    "06075":["三藩市","旧金山市"], "15009":["茂宜县"], "36005":["布朗克斯区","The Bronx"],
    "36047":["布鲁克林区","Brooklyn"], "36061":["曼哈顿区","Manhattan"],
    "36081":["皇后区","皇后县"], "36085":["史泰登岛","斯塔滕岛","Staten Island"],
}
LOCAL = {
    "06075":"https://www.sf.gov/",
    "36005":"https://bronxboropres.nyc.gov/",
    "36047":"https://www.brooklynbp.nyc.gov/",
    "36061":"https://www.manhattanbp.nyc.gov/",
    "36081":"https://www.queensbp.nyc.gov/",
    "36085":"https://www.statenislandusa.com/",
}


def _key(s):
    s = re.sub(r"( city and borough| municipality| municipio| borough| city| county)$", "", s.lower())
    return re.sub("[^a-z]", "", unicodedata.normalize("NFKD", s))


def _simplify(s):
    """Use the Windows language tables available on this installation."""
    if os.name == "nt" and s:
        import ctypes
        buf = ctypes.create_unicode_buffer(len(s) * 2 + 2)
        if ctypes.windll.kernel32.LCMapStringW(0x804, 0x02000000, s, -1, buf, len(buf)):
            s = buf.value
    return re.split(r"[（(]", s)[0].strip().replace("郡", "县").replace("縣", "县")


def _link(url, state, domains):
    """Accept ordinary public website addresses, avoiding weak redirects and tourism links."""
    if not url or len(url) > 360 or re.search(r'[\s\\<>"\x00-\x1f]', url):
        return None
    try:
        u = urlsplit(url)
        host = u.hostname or ""
        if u.scheme not in ("http", "https") or u.port or u.username or u.password:
            return None
    except ValueError:
        return None
    if not re.fullmatch(r"[a-z0-9.-]+\.(gov|org|us|net|com|pr)", host) or ".." in host:
        return None
    if re.search(r"tourism|visit|chamber(?!s)|histor(ic)?natchitoches|tourgreenup|kyhometown|gobierno\.pr|mocounties|^espanol\.", host):
        return None
    if host.endswith(".gov"):
        # A historical .gov claim may now belong to a different government.
        org = domains.get(".".join(host.split(".")[-2:]))
        if not org or org["State"] != state:
            return None
        return (3, url, "registry")
    # Retain government .us namespaces and HTTPS links from the official
    # website property. Skip historic plaintext commercial domains.
    if host.endswith("." + state.lower() + ".us"):
        return (2, url, "wikidata")
    if u.scheme == "https":
        return (1, url, "wikidata")
    return None


def build(geo, records, registry, day, previous=None):
    domains = {r["Domain name"].lower(): r for r in registry if r.get("Domain name")}
    if len(domains) < 9000:
        raise ValueError("Truncated .gov registry")
    grouped = defaultdict(list)
    for r in records:
        code = r["fips"]
        qid = r["item"].rsplit("/", 1)[-1]
        if code not in geo or not re.fullmatch(r"Q\d+", qid):
            continue
        if code in IDENTITIES:
            if qid != IDENTITIES[code]:
                continue
        elif r.get("ended") or _key(r.get("en", "")) != _key(geo[code]["name"]):
            continue
        grouped[code].append((qid, r))
    rows = {}
    old = (previous or {}).get("rows", {})
    for code, area in sorted(geo.items()):
        pairs = grouped.get(code, [])
        if len({q for q, rec in pairs}) != 1:
            continue
        qid, item = pairs[0]
        zh = ZH.get(code) or _simplify(item.get("zhs") or item.get("zh", ""))
        # A non-Windows host can reuse the previous simplified label if needed.
        if os.name != "nt" and code not in ZH and old.get(code, {}).get("qid") == qid:
            zh = old[code]["zh"]
        if not zh or len(zh) > 55:
            continue
        base = re.sub(r" (Municipio|city|City and Borough)$", "", area["name"])
        row = dict(qid=qid, zh=zh, es=ES.get(code) or item.get("es") or base,
                   fr=FR.get(code) or item.get("fr") or base)
        if code in ZH:
            row["translated"] = True
        if code in ALIASES:
            row["aliases"] = ALIASES[code]
        candidates = [_link(r.get("url"), area["state"], domains) for _, r in pairs]
        candidates = [l for l in candidates if l]
        if code in LOCAL:
            row.update(url=LOCAL[code], urlSource="local")
        elif candidates:
            _, url, src = max(candidates, key=lambda c: (c[0], c[1].startswith("https:"), c[1]))
            row.update(url=url, urlSource=src)
        rows[code] = row
    # Update atomically. A partial WDQS result must never erase an entire
    # language or replace a complete local index with a damaged snapshot.
    if set(rows) != set(geo):
        missing = sorted(set(geo) - set(rows))
        raise ValueError(f"County label mismatch: {len(missing)} records, e.g. {missing[:6]}")
    if sum("url" in r for r in rows.values()) < 1250:
        raise ValueError("Too few county website records")
    return {"rows": rows, "checked": day, "sources": SOURCES}


def refresh(previous, day):
    """Called by the daily collector. Slow-changing names are checked every 28 days."""
    geo = json.loads((ROOT / "data" / "county_geo.json").read_text("utf8"))["rows"]
    if previous and previous.get("checked") and set(previous.get("rows", {})) == set(geo):
        age = (date.fromisoformat(day) - date.fromisoformat(previous["checked"])).days
        if 0 <= age < 28:
            return previous
    # The caller retains the last package if any source fails or validation raises.
    res = get(WD, params={"query": QUERY, "format": "json"},
              headers={"User-Agent":"CivicLedgerUS/1.0 (county directory)"}, timeout=(10, 78))
    res.raise_for_status()
    raw = [{k: v["value"] for k, v in o.items()} for o in res.json()["results"]["bindings"]]
    res = get(REGISTRY, timeout=(8, 25))
    res.raise_for_status()
    return build(geo, raw, csv.DictReader(res.content.decode("utf-8-sig").splitlines()), day, previous)
