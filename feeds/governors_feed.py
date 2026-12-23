"""Daily incumbent check for the 50 states, five territories and D.C.

Use the current governors directory, never an election-results page. A new
governor must also match an active, dated NGA profile. Only reviewed identities
with translated biographies replace incumbents. Other changes are flagged.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from html import unescape
import re
import unicodedata

import requests
if __package__:
    from . import http_client
else:
    import http_client


NGA = "https://www.nga.org/governors/"
DC = "https://mayor.dc.gov/"
LABELS = dict(line.split(" ", 1) for line in """AL Alabama
AK Alaska
AZ Arizona
AR Arkansas
CA California
CO Colorado
CT Connecticut
DE Delaware
FL Florida
GA Georgia
HI Hawaii
ID Idaho
IL Illinois
IN Indiana
IA Iowa
KS Kansas
KY Kentucky
LA Louisiana
ME Maine
MD Maryland
MA Massachusetts
MI Michigan
MN Minnesota
MS Mississippi
MO Missouri
MT Montana
NE Nebraska
NV Nevada
NH New Hampshire
NJ New Jersey
NM New Mexico
NY New York
NC North Carolina
ND North Dakota
OH Ohio
OK Oklahoma
OR Oregon
PA Pennsylvania
RI Rhode Island
SC South Carolina
SD South Dakota
TN Tennessee
TX Texas
UT Utah
VT Vermont
VA Virginia
WA Washington
WV West Virginia
WI Wisconsin
WY Wyoming
AS American Samoa
GU Guam
MP Northern Mariana Islands
PR Puerto Rico
VI Virgin Islands""".splitlines())
PARTY = {"Republican": "R", "Democratic": "D", "Democrat": "D", "Independent": "I"}
MONTHS = "January February March April May June July August September October November December".split()

# The key is a complete confirmation tuple. A stale official page or a future
# namesake cannot select these translations on a name or jurisdiction alone.
VERIFIED = {
    ("AK", "Jonathan Kreiss-Tomkins", "2026-12-07", "D"): (
        "乔纳森·克赖斯-汤姆金斯",
        "2013 至 2023 年任阿拉斯加州众议员，2026 年当选州长。",
        "He served in the Alaska House from 2013 to 2023 and was elected governor in 2026.",
        "Fue miembro de la Cámara de Representantes de Alaska de 2013 a 2023 y fue elegido gobernador en 2026.",
        "Il a siégé à la Chambre des représentants de l’Alaska de 2013 à 2023 et a été élu gouverneur en 2026.",
    ),
    ("MP", "David M. Apatang", "2025-07-24", "R"): (
        "戴维·M·阿帕唐",
        "曾任北马里亚纳群岛副总督，2025 年 7 月在阿诺德·帕拉西奥斯去世后宣誓就任总督。",
        "As lieutenant governor of the Northern Mariana Islands, he was sworn in as governor after Arnold Palacios died in July 2025.",
        "Era vicegobernador de las Islas Marianas del Norte y juró el cargo de gobernador tras la muerte de Arnold Palacios en julio de 2025.",
        "Lieutenant-gouverneur des îles Mariannes du Nord, il a prêté serment comme gouverneur après le décès d’Arnold Palacios en juillet 2025.",
    ),
    ("NJ", "Mikie Sherrill", "2026-01-20", "D"): (
        "米基·谢里尔",
        "曾任美国海军直升机飞行员和联邦众议员，2025 年当选新泽西州州长。",
        "A former U.S. Navy helicopter pilot and U.S. representative, she was elected governor of New Jersey in 2025.",
        "Fue piloto de helicópteros de la Armada de EE. UU. y congresista antes de ser elegida gobernadora de Nueva Jersey en 2025.",
        "Ancienne pilote d’hélicoptère de la marine américaine et représentante au Congrès, elle a été élue gouverneure du New Jersey en 2025.",
    ),
    ("VA", "Abigail Spanberger", "2026-01-17", "D"): (
        "阿比盖尔·斯潘伯格",
        "曾任联邦众议员，2025 年当选弗吉尼亚州首位女州长。",
        "A former U.S. representative, she was elected Virginia’s first woman governor in 2025.",
        "Fue congresista y en 2025 se convirtió en la primera mujer elegida gobernadora de Virginia.",
        "Ancienne représentante au Congrès, elle est devenue en 2025 la première femme élue gouverneure de Virginie.",
    ),
}


def _read(url):
    with http_client.get(url, headers={"User-Agent": "CivicLedgerUS/1.0 (public officials directory reader)"},
                      timeout=(4, 12), stream=True) as response:
        response.raise_for_status()
        data = bytearray()
        for chunk in response.iter_content(65536):
            data.extend(chunk)
            if len(data) > 2_000_000:
                raise ValueError("页面超出预期大小")
        return data.decode("utf-8-sig")


def _text(html):
    return " ".join(unescape(re.sub(r"<[^>]*>", " ", html)).split())


def _key(name):
    # NGA uses an honorific variant in American Samoa and omits Jr. in VI.
    name = unicodedata.normalize("NFKD", name.casefold())
    key = re.sub("[^a-z]", "", name)
    return {"pulaaliinikolaopula": "pulanikolaopula", "albertbryanjr": "albertbryan"}.get(key, key)


def _directory(page):
    rows = {}
    for label, name in re.findall(
            r"""<small\s+class=["']state["'][^>]*>(.*?)</small>\s*Gov\.\s+([^<]+)</div>""",
            page, re.S | re.I):
        label, name = _text(label), _text(name)
        if label in rows:
            raise ValueError("名册中同一地区出现多次")
        rows[label] = name
    if len(rows) < 50:
        raise ValueError("未能识别全美州长名册")
    return rows


def _profile(page, label, name):
    def field(pattern):
        match = re.search(pattern, page, re.S | re.I)
        if not match:
            raise ValueError("缺少任职资料")
        return _text(match.group(1))

    if field(r"""<h5\s+class=["']title__label["'][^>]*>(.*?)</h5>""") != label:
        raise ValueError("州名不一致")
    if _key(field(r"<h1\b[^>]*>\s*Gov\.\s+(.*?)</h1>")) != _key(name):
        raise ValueError("州长姓名与名册不一致")
    party = PARTY.get(field(r"<label\b[^>]*>\s*Party\s*</label>(.*?)</li>"))
    if not party:
        raise ValueError("党派需复核")
    terms = field(r"<label\b[^>]*>\s*Terms\s*</label>(.*?)</li>")
    active = re.search(r"(\w+) (\d{1,2}), (\d{4})\s*[-–—]\s*Current\b", terms)
    if not active:
        raise ValueError("未见明确在任标记")
    month, day, year = active.groups()
    since = date(int(year), MONTHS.index(month) + 1, int(day)).isoformat()
    return since, party, field(r"""<link\s+rel=["']canonical["']\s+href=["'](https://www\.nga\.org/governor/[a-z0-9-]+/)["']""")


def collect(current, today):
    """Check all incumbents daily. Rotate unchanged profile checks over a week."""
    day = date.fromisoformat(today)
    before = {p["state"]: p for p in current["governors"]}
    if set(before) != set(LABELS) | {"DC"} or len(current["governors"]) != 56:
        raise ValueError("州长采集需要完整的 56 个地区基线")
    updated = before.copy()
    warnings, review, sources = [], [], []
    try:
        names = _directory(_read(NGA))
        sources.append(NGA)
    except (requests.RequestException, ValueError) as exc:
        names = {}
        warnings.append(f"NGA 现任名册读取失败，保留原名单（{type(exc).__name__}）")
    try:
        page = _read(DC)
        mayors = {_text(s) for s in re.findall(
            r"""<h2\s+class=["']cat-main["'][^>]*>\s*Mayor\s+([^<]+)</h2>""", page, re.I)}
        if len(mayors) != 1:
            raise ValueError("无法确定当前市长")
        mayor = mayors.pop()
        if _key(mayor) != _key(before["DC"]["name"]):
            warnings.append(f"DC 官网市长为 {mayor}，任期与党派待核，暂保留原记录")
        sources.append(DC)
    except (requests.RequestException, ValueError) as exc:
        warnings.append(f"DC 市长官网读取失败，保留原记录（{type(exc).__name__}）")
    if not sources:
        raise RuntimeError("；".join(warnings))

    jobs = []
    for idx, (state, label) in enumerate(LABELS.items()):
        name = names.get(label)
        if not name:
            if names:
                warnings.append(f"{state} 未列入 NGA 名册，保留原记录")
            continue
        if _key(name) != _key(before[state]["name"]) or idx % 7 == day.weekday():
            url = NGA + label.lower().replace(" ", "-") + "/"
            jobs.append((state, label, name, url))

    def check(job):
        state, label, name, url = job
        try:
            return _profile(_read(url), label, name), None
        except (requests.RequestException, ValueError) as exc:
            return None, str(exc) if isinstance(exc, ValueError) else type(exc).__name__

    with ThreadPoolExecutor(max_workers=3) as pool:
        for (state, label, name, url), (result, error) in zip(jobs, pool.map(check, jobs)):
            if error:
                warnings.append(f"{state} {name} 资料未确认，保留原记录（{error}）")
                continue
            since, party, canonical = result
            sources.append(canonical)
            old = before[state]
            if since > today:
                warnings.append(f"{state} {name} 任期始于 {since}，尚未就职")
                continue
            if _key(old["name"]) == _key(name):
                if old["party"] != party:
                    review.append({"oldId": old["id"], "person": {**old, "party": party, "url": canonical},
                                   "reason": f"{state} NGA 党派记录变更，需核对归属"})
                    warnings.append(f"{state} {name} 党派变动待复核")
                continue
            if since <= old["since"]:
                warnings.append(f"{state} {name} 任期与已收录资料冲突，保留原记录")
                continue
            entry = VERIFIED.get((state, name, since, party))
            person = {
                "id": f"gov-{state.lower()}-{since.replace('-', '')}", "name": name,
                "zh": entry[0] if entry else name, "state": state, "office": "gov",
                "url": canonical, "since": since, "party": party, "terms": [],
                "bio": list(entry[1:]) if entry else ["", "", "", ""],
            }
            if entry:
                updated[state] = person
            else:
                review.append({"oldId": old["id"], "person": person,
                               "reason": f"{state} NGA 现任名单变更，请核对连续任职起点、译名和四语履历"})
                warnings.append(f"{state} {name} 待复核，暂保留原记录")
    return {"data": {"governors": list(updated.values())}, "asof": today,
            "sources": sources, "warnings": warnings, "review": review}
