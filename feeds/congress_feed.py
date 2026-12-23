"""Collect one verified US Congress snapshot. All writes are opt-in via the CLI.

The repository supplies term histories, Senate committee rosters and titles.
Both chambers' official XML directories must independently agree on members,
parties and seats. Use the Clerk's House assignments over the repo when they
differ. Dates on XML files and Git commits are publication metadata only.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time, timedelta, timezone
import json
from pathlib import Path
import re
from xml.etree import ElementTree

import requests
if __package__:
    from . import http_client
else:
    import http_client
import yaml


ROOT = Path(__file__).resolve().parents[1]
HOUSE = "https://clerk.house.gov/xml/lists/MemberData.xml"
SENATE = "https://www.senate.gov/general/contact_information/senators_cfm.xml"
REPO = "unitedstates/congress-legislators"
API = f"https://api.github.com/repos/{REPO}/commits"
FILES = ("legislators", "committee-membership", "committees")
NONVOTING = {"AS", "DC", "GU", "MP", "PR", "VI"}
PARTIES = {"Republican": "R", "Democrat": "D", "Independent": "I"}
FIELDS = "id name zh office state party district since url seatClass".split()
CO_RESIGNATION = "https://www.cpr.org/2026/12/21/lauren-boebert-resigns-congress/"
EXTRA = {
    "W000831": "詹姆斯·沃金肖", "G000606": "阿德利塔·格里哈尔瓦",
    "V000139": "马特·范埃普斯", "M001245": "克里斯蒂安·梅内菲",
    "F000485": "克莱·富勒", "M001246": "阿纳莉莉娅·梅希亚",
    "G000607": "詹姆斯·加拉格尔", "G000608": "达琳·格雷厄姆",
    "B001328": "小埃弗顿·布莱尔", "W000832": "艾莎·瓦哈卜",
    "T000493": "马克·特德福德", "B000944": "谢罗德·布朗",
}
LABELS = {"HSQJ": "众院调查2021年1月6日事件遗留问题特别小组委员会"}


def _download(url):
    with http_client.get(url, timeout=(6, 22), stream=True, allow_redirects=False) as res:
        res.raise_for_status()
        if res.status_code != 200:
            raise ValueError(f"Unexpected HTTP {res.status_code}: {url}")
        body = bytearray()
        for chunk in res.iter_content(65536):
            body.extend(chunk)
            if len(body) > 6_000_000:
                raise ValueError(f"Source size limit exceeded: {url}")
        return bytes(body)


def _xml(raw, tag):
    if b"<!DOCTYPE" in raw or b"<!ENTITY" in raw:
        raise ValueError("Unexpected external XML declaration")
    tree = ElementTree.fromstring(raw)
    if tree.tag != tag:
        raise ValueError(f"Expected {tag} XML")
    return tree


def _official(house, senate):
    """Maps Bioguide IDs to (office, state, district, Senate class, party)."""
    people, house_seats = {}, set()
    assignments = defaultdict(dict)
    for row in house.findall("members/member"):
        seat = row.findtext("statedistrict")
        if not re.fullmatch(r"[A-Z]{2}\d{2}", seat):
            raise ValueError(f"Unexpected seat {seat}")
        house_seats.add(seat)
        state = "AS" if seat[:2] == "AQ" else seat[:2]
        info = row.find("member-info")
        ident = info.findtext("bioguideID")
        if not ident:
            if info.findtext("official-name") or info.findtext("party"):
                raise ValueError(f"Bioguide ID missing for {seat}")
            continue
        if ident in people:
            raise ValueError(f"Duplicate House member {ident}")
        office = "delegate" if state in NONVOTING else "rep"
        people[ident] = (office, state, int(seat[2:]), 0, info.findtext("party"))
        for com in row.findall("committee-assignments/committee"):
            if com.get("comcode"):
                assignments[com.get("comcode")[:2]][ident] = com.get("leadership", "")
    if len(house_seats) != 441 or len(people) < 410:
        raise ValueError("Incomplete House roster")
    classes = {"Class I": 1, "Class II": 2, "Class III": 3}
    for row in senate.findall("member"):
        ident = row.findtext("bioguide_id")
        if not ident or ident in people:
            raise ValueError(f"Missing or duplicate Senate ID {ident}")
        people[ident] = ("sen", row.findtext("state"), 0, classes[row.findtext("class")],
                         row.findtext("party"))
    if not 95 <= len(senate.findall("member")) <= 100:
        raise ValueError("Incomplete Senate roster")
    return people, assignments


def _term(t):
    state = t["state"]
    office = "delegate" if state in NONVOTING else t["type"]
    out = dict(office=office, state=state, district=t.get("district", 0),
               party=PARTIES[t["party"]], start=t["start"], end=t["end"])
    if t.get("party_affiliations"):
        out["affiliations"] = [dict(party=PARTIES[a["party"]], start=a["start"], end=a["end"])
                               for a in t["party_affiliations"]]
    return out


def _roster(raw, current, today, official, warnings, sources):
    translations = {}
    for key in ("previous", "congress"):
        translations.update({p["id"]: p["zh"] for p in current.get(key, [])
                             if p.get("zh") and p["zh"] != p["name"]})
    translations.update(EXTRA)
    people, seats, untranslated = {}, set(), []
    for person in raw:
        ident = person["id"]["bioguide"]
        if not re.fullmatch(r"[A-Z]\d{6}", ident) or ident in people:
            raise ValueError(f"Invalid Bioguide ID {ident}")
        history = [t for t in person["terms"] if t["start"] <= today]
        if not history or history[-1]["end"] <= today:
            continue
        terms = [_term(t) for t in history]
        # The Clerk records Hern leaving OK-01 on Nov 27, before taking his
        # Senate seat on Nov 30. The project source originally merged the dates.
        for t in terms:
            if ident == "H001082" and t["office"] == "rep" and t["end"] == "2026-11-30":
                t["end"] = "2026-11-27"
                sources.append("https://clerk.house.gov/Members/ViewVacancies")
        last = terms[-1]
        seat = (last["office"], last["state"], last["district"], history[-1].get("class", 0))
        if seat in seats:
            raise ValueError(f"Duplicate seat {seat}")
        seats.add(seat)
        if official.get(ident) != (*seat, last["party"]):
            raise ValueError(f"国会名册、席位或党籍来源不一致，需复核 {ident} {seat}")
        name = person["name"]["official_full"]
        if ident not in translations:
            untranslated.append(f"{ident} {name}")
        people[ident] = dict(id=ident, name=name, zh=translations.get(ident, name), office=seat[0],
                             state=seat[1], district=seat[2], seatClass=seat[3], party=last["party"],
                             birth=person.get("bio", {}).get("birthday", ""), since=last["start"],
                             url=f"https://bioguide.congress.gov/search/bio/{ident}", terms=terms)
    missing = official.keys() - people.keys()
    # A documented, seat-specific correction while the Dec 3 Clerk XML still
    # contains Boebert. Never suppress another member's discrepancy.
    if ("2026-12-21" <= today < "2027-01-03" and "B000825" in missing
            and official["B000825"] == ("rep", "CO", 4, 0, "R")):
        missing.remove("B000825")
        sources.append(CO_RESIGNATION)
        # Reviewed CO-04 vacancy. Preserve the public citation in sources.
        # Other discrepancies still fail the feed below.
    if missing:
        raise ValueError(f"官方名录中尚未核对的现任成员 {sorted(missing)}")
    if untranslated:
        warnings.append("以下成员暂用英文名，待补中文译名：" + "、".join(untranslated))
    return people


def _committees(catalog, members, house_assignments, people, previous, warnings):
    data, pending, unknown = {}, set(), []
    for committee in catalog:
        key = committee["thomas_id"]
        if not re.fullmatch(r"[A-Z]{4}", key) or key in data:
            raise ValueError(f"Invalid committee key {key}")
        name = committee["name"]
        label = LABELS.get(key) or previous.get(key, {}).get("zh")
        if not label or label == name:
            unknown.append(key)
        roles = {}
        for m in members.get(key, []):
            ident = m.get("bioguide")
            if ident not in people:
                pending.add(ident or m.get("name", key))
                continue
            senate = people[ident]["office"] == "sen"
            if committee["type"] != "joint" and senate != (committee["type"] == "senate"):
                continue
            roles[ident] = m.get("title", "")
        # Use official House seats, retaining minority titles omitted in XML.
        code = committee.get("house_committee_id")
        if code and code in house_assignments:
            actual = house_assignments[code]
            roles = {k: v for k, v in roles.items() if k in actual or people[k]["office"] == "sen"}
            for ident, title in actual.items():
                if ident in people:
                    roles[ident] = title or roles.get(ident, "")
        if not roles:
            continue
        url = committee.get("url") or (f"https://clerk.house.gov/Committees/{code}00" if code else "")
        if url and not re.fullmatch(r"https?://[A-Za-z0-9.-]+\.gov(?:/[^\s\"<>]*)?", url):
            raise ValueError(f"Invalid committee URL {key}")
        data[key] = dict(zh=label or name, name=name, members=roles, url=url)
    if len(data) < 40 or sum(len(c["members"]) for c in data.values()) < 1000:
        raise ValueError("委员会分派数据不完整，保留上次结果")
    if pending:
        warnings.append("委员会名单存在非现任或无编号成员，已排除：" + "、".join(sorted(pending)))
    if unknown:
        warnings.append("委员会中文名待补：" + "、".join(unknown))
    return data


def _assemble(current, today, inputs, sources):
    warnings = []
    house = _xml(inputs["house"], "MemberData")
    senate = _xml(inputs["senate"], "contact_information")
    term = int(house.findtext("title-info/congress-num"))
    year = date.fromisoformat(today).year
    expected = ((year - (today[5:] < "01-03")) - 1789) // 2 + 1
    if term != expected:
        raise ValueError(f"众院名册为第 {term} 届，尚不适用于 {today}")
    official, assignments = _official(house, senate)
    raw, memberships, catalog = [yaml.load(inputs[k], Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))
                                 for k in FILES]
    people = _roster(raw, current, today, official, warnings, sources)
    committees = _committees(catalog, memberships, assignments, people, current["committees"], warnings)
    # The bundled baseline is the 119th. On the first valid new Congress, keep
    # the last observed roster for comparisons. Never slide it on ordinary days.
    prior = current.get("term")
    if prior is None:
        start = max(p["since"] for p in current["congress"] if p["office"] == "rep")
        prior = (int(start[:4]) - (start[5:] < "01-03") - 1789) // 2 + 1
    prior = int(prior)
    if term not in (prior, prior + 1):
        raise ValueError(f"国会届次不连续 {prior} → {term}")
    if term == 119 and current["committees"].keys() - committees.keys():
        raise ValueError("第119届委员会出现缺失，请核实后更新")
    roster = sorted(people.values(), key=lambda r: (r["state"], r["office"] != "sen",
                                                    r["district"], r["id"]))
    data = {"congress": roster, "committees": committees}
    if term != prior:
        data["previous"] = [{k: p[k] for k in FIELDS} for p in current["congress"]]
    return dict(data=data, term=term, asof=today, sources=sources, warnings=warnings)


def _eastern_end(day):
    """US Eastern at the end of the day, including Windows without tzdata."""
    try:
        from zoneinfo import ZoneInfo
        eastern = ZoneInfo("America/New_York")
    except (ImportError, KeyError):
        # Since 2007: second Sunday of March through first Sunday of November.
        def sunday(month, first_day):
            start = date(day.year, month, first_day)
            return start + timedelta(days=6 - start.weekday())
        dst = sunday(3, 8) <= day < sunday(11, 1)
        eastern = timezone(timedelta(hours=-4 if dst else -5))
    return datetime.combine(day, time.max, eastern).astimezone(timezone.utc)


def collect(current, today):
    """Return validated data or raise before any change is published."""
    day = date.fromisoformat(today)
    now = datetime.now(timezone.utc)
    if not _eastern_end(day - timedelta(days=1)) < now <= _eastern_end(day):
        raise ValueError("国会实时名录仅支持美国东部当天采集")
    cutoff = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    url = f"{API}?until={cutoff}&per_page=1"
    with ThreadPoolExecutor(max_workers=5) as pool:
        jobs = {k: pool.submit(_download, u) for k, u in [("house", HOUSE), ("senate", SENATE)]}
        revision = json.loads(_download(url))[0]["sha"]
        if not re.fullmatch("[a-f0-9]{40}", revision):
            raise ValueError("Missing GitHub revision")
        raw = {k: f"https://raw.githubusercontent.com/{REPO}/{revision}/{k}-current.yaml" for k in FILES}
        jobs.update({k: pool.submit(_download, u) for k, u in raw.items()})
        inputs = {k: job.result() for k, job in jobs.items()}
    return _assemble(current, today, inputs, [HOUSE, SENATE, *raw.values()])
