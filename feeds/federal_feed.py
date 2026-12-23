"""Compare White House and Supreme Court rosters with the last published profile set.

Names from nominations, Senate confirmations, and past biographies are not
evidence of incumbency. Only a matching live roster entry and a dated, reviewed
profile may replace an incumbent automatically. New names enter review.
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import date
from html import unescape
import json
from pathlib import Path
import re
from time import monotonic
from urllib.parse import urlparse

import requests
if __package__:
    from . import http_client
else:
    import http_client


WH = "https://www.whitehouse.gov/"
ADMIN = WH + "administration/"
CABINET = ADMIN + "cabinet/"
STAFF = WH + "?s=White+House+Chief+of+Staff"
COURT = "https://www.supremecourt.gov/about/biographies.aspx"
PAGES = (ADMIN, CABINET, STAFF, COURT)
TITLES = {
    "Secretary of State": "state",
    "Secretary of the Treasury": "treasury",
    "Secretary of Defense": "defense",
    "Secretary of War": "defense",  # Secondary title under EO 14347.
    "Attorney General": "justice",
    "Secretary of the Interior": "interior",
    "Secretary of Agriculture": "agriculture",
    "Secretary of Commerce": "commerce",
    "Secretary of Labor": "labor",
    "Secretary of Health and Human Services": "hhs",
    "Secretary of Housing and Urban Development": "hud",
    "Secretary of Transportation": "transport",
    "Secretary of Energy": "energy",
    "Secretary of Education": "education",
    "Secretary of Veterans Affairs": "va",
    "Secretary of Homeland Security": "dhs",
    "Administrator of the Environmental Protection Agency": "epa",
    "Director of the Office of Management and Budget": "omb",
    "Director of National Intelligence": "dni",
    "Director of the Central Intelligence Agency": "cia",
    "United States Trade Representative": "ustr",
    "Administrator of the Small Business Administration": "sba",
    "White House Chief of Staff": "cos",
}


def _get(url):
    """Bound connect, read, elapsed body time and bytes. No redirect targets."""
    with http_client.get(url, timeout=(5, 12), stream=True, allow_redirects=False,
                      headers={"User-Agent": "CivicLedgerUS/1.0 (public roster monitor)"}) as r:
        r.raise_for_status()
        if r.status_code != 200 or "html" not in r.headers.get("Content-Type", "").lower():
            raise ValueError(f"响应不是 HTML ({r.status_code})")
        data = bytearray()
        start = monotonic()
        for chunk in r.iter_content(65536):
            data.extend(chunk)
            if len(data) > 3_000_000 or monotonic() - start > 20:
                raise ValueError("响应过大或下载超时")
        return data.decode("utf-8", "replace")


def _text(markup):
    return " ".join(unescape(re.sub(r"<[^>]*>", "", markup)).split())


def _key(name):
    key = re.sub(r"[\W_]+", "", name).casefold()
    # Public White House names vs. Senate nomination names.
    return {"russvought": "russellvought", "walterclayton": "jayclayton"}.get(key, key)


def _heads(doc):
    for tag, value in re.findall(r"<(h[23])\b[^>]*>(.*?)</\1>", doc, re.I | re.S):
        yield tag.lower(), _text(value)


def _leaders(doc):
    for tag, heading in _heads(doc):
        if tag == "h2":
            for prefix, office in (("President ", "potus"), ("Vice President ", "vpotus")):
                if heading.startswith(prefix):
                    yield office, heading[len(prefix):], ADMIN


def _cabinet(doc):
    name = ""
    for tag, heading in _heads(doc):
        if tag == "h2":
            name = heading
        elif name:
            if heading in TITLES:
                yield TITLES[heading], name, CABINET
            name = ""


def _staff(doc):
    # The Chief of Staff is absent from the Cabinet directory. Limit this
    # fallback to appointment notices, never search snippets or campaign news.
    for link, heading in re.findall(r'<a\b[^>]*href="([^"]+)"[^>]*>(.*?)</a>', doc, re.I | re.S):
        address = urlparse(link)
        if (address.scheme != "https" or address.netloc != "www.whitehouse.gov"
                or not re.fullmatch(r"/releases/\d{4}/\d{2}/[\w-]+/", address.path)):
            continue
        match = re.search(r"\b(?:names|appoints)\s+(.+?)\s+as\s+(?:the\s+)?"
                          r"(?:\d+(?:st|nd|rd|th)\s+)?White House Chief of Staff$",
                          _text(heading), re.I)
        if match:
            yield "cos", match[1], link
            return


def _court(doc):
    for value in re.findall(r"<strong\b[^>]*>(.*?)</strong>", doc, re.I | re.S):
        match = re.fullmatch(r"(.+?), (Chief Justice of the United States|Associate Justice),?",
                             _text(value))
        if match and "retired" not in match[1].lower():
            office = "chiefjustice" if match[2].startswith("Chief") else "justice_sc"
            yield office, match[1], COURT


def _candidate(office, name, url):
    # The review form must not pre-fill an inferred swearing-in date.
    return {"id": "us-" + office + "-" + _key(name), "name": name, "zh": name,
            "office": office, "since": "", "party": "", "url": url, "terms": [],
            "bio": ["", "", "", ""]}


def collect(current, today):
    date.fromisoformat(today)
    roster = current["federal"]
    checked = json.loads(Path(__file__).with_name("federal_profiles.json").read_text("utf-8"))
    replacements = {(p["office"], _key(p["name"])): p for p in checked}
    updated = {p["id"]: p for p in roster}
    if not roster or len(updated) != len(roster):
        raise ValueError("联邦初始名单为空或编号重复")
    warnings, sources, review, pages = [], [], [], {}
    with ThreadPoolExecutor(max_workers=1) as pool:
        futures = {url: pool.submit(_get, url) for url in PAGES}
        for url, job in futures.items():
            try:
                pages[url] = job.result()
                sources.append(url)
            except (requests.RequestException, ValueError) as exc:
                warnings.append(f"联邦名录读取失败，保留原记录。{url} ({type(exc).__name__} {str(exc)[-120:]})")

    seen = {}
    for url, parser in ((ADMIN, _leaders), (CABINET, _cabinet), (COURT, _court)):
        for office, name, source in parser(pages.get(url, "")):
            seen.setdefault(office, []).append((name, source))
    if not seen:
        raise ValueError("白宫与最高法院均未返回可识别的在任名单")
    if "cos" not in seen:
        for office, name, source in _staff(pages.get(STAFF, "")):
            seen[office] = [(name, source)]
            sources.append(source)

    groups = {}
    for p in roster:
        groups.setdefault(p["office"], []).append(p)
    for office, before in groups.items():
        after = seen.get(office, [])
        if not after or (office != "justice_sc" and len(after) != 1):
            warnings.append(f"{office} 在任名单缺失或重复，保留原记录")
            continue
        # Match the Court by name, not position in the seniority list.
        old_names = {_key(p["name"]) for p in before}
        new_names = {_key(name) for name, _ in after}
        gone = [p for p in before if _key(p["name"]) not in new_names]
        incoming = [(name, url) for name, url in after if _key(name) not in old_names]
        if not gone and not incoming and len(before) == len(after):
            continue
        if len(gone) != 1 or len(incoming) != 1:
            warnings.append(f"{office} 名单人数或多个席位变动，需逐项核实。"
                            f" 原名单差异 {', '.join(p['name'] for p in gone)}，"
                            f" 官网新增 {', '.join(n for n, _ in incoming)}")
            continue
        old, (name, url) = gone[0], incoming[0]
        if not re.fullmatch(r"[\wÀ-ž][\wÀ-ž,. ’'–-]{1,88}", name):
            warnings.append(f"{office} 姓名格式异常，保留原记录")
            continue
        person = replacements.get((office, _key(name)))
        if (person and old["since"] < person["since"] <= today
                and (office != "cos" or url == person["url"] or url == CABINET)):
            updated[old["id"]] = person
            sources.append(person["url"])
        else:
            review.append({"oldId": old["id"], "person": person or _candidate(office, name, url),
                           "reason": f"{old['name']} → {name}。需核实任免生效日、是否代理、译名与四语履历"})
            warnings.append(f"{office} 官网出现 {name}，待复核期间保留原记录")
    return {"data": {"federal": list(updated.values())}, "asof": today,
            "sources": list(dict.fromkeys(sources)), "warnings": warnings, "review": review}
