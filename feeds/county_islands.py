"""Audited territorial government rosters. A changed entry requires review.

Dates are directory snapshots, not start dates or proof of continuing service.
Election results, water-island administrators and village officers do not map
one-to-one to the seven census units covered here.
"""
from datetime import date
from hashlib import sha256
from html import unescape
import re

from .http_client import get

MP = "https://opd.gov.mp/directory.html"
VI = "https://www.vi.gov/wp-content/uploads/2026/10/LIVE-GVI-Directory-10.2.26.pdf"
VI_DIGEST = "e2138b9e6a527247c62bc0e8bef548e4de881874c2e3955ad8cf11afb5123855"
VI_DATE = "2026-10-02"
MAYORS = {
    "69085": ("Valentino Taisacan", "Mayor of the Northern Islands"),
    "69100": ("Aubrey M. Hocog", "Mayor of Rota"),
    "69110": ("Ramon B. Camacho", "Mayor of Saipan"),
    "69120": ("Edwin P. Aldan", "Mayor of Tinian and Aguiguan"),
}
ADMINISTRATORS = {
    "78010": ("Sammuel Sanes", "Island Administrator, St. Croix"),
    "78020": ("Shikima L. Jones-Sprauve", "Island Administrator, St. John"),
    "78030": ("Kevin A. Rodriquez", "Acting Island Administrator, St. Thomas"),
}


def _read(url, maximum):
    with get(url, timeout=(6, 25), stream=True, allow_redirects=False) as response:
        response.raise_for_status()
        if response.status_code != 200:
            raise ValueError(f"Island directory HTTP {response.status_code}")
        data = bytearray()
        for block in response.iter_content(65536):
            data.extend(block)
            if len(data) > maximum:
                raise ValueError("Island directory exceeds expected size")
        return bytes(data)


def _verify(mp, vi):
    def clean(value):
        return " ".join(unescape(re.sub("<[^>]+>", " ", value)).split())
    found = {}
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", mp.decode("utf-8"), re.I | re.S):
        cells = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.I | re.S)
        if len(cells) >= 2:
            name, title = map(clean, cells[:2])
            if title.casefold().startswith("mayor of "):
                found.setdefault(title, []).append(name)
    if any(found.get(title) != [name] for name, title in MAYORS.values()):
        raise ValueError("北马里亚纳群岛市长名录有变，请核对后再更新")
    if sha256(vi).hexdigest() != VI_DIGEST:
        raise ValueError("美属维尔京群岛第 43 页行政官名录文件有变，请人工核对")


def _bundle(day):
    rows = {}
    for code, (name, title) in {**MAYORS, **ADMINISTRATORS}.items():
        admin = code in ADMINISTRATORS
        ref = "island:" + name
        pid = sha256(ref.encode()).hexdigest()[:20]
        oid = sha256((ref + "\0" + title).encode()).hexdigest()[:20]
        rows[code] = [dict(id=f"county-office-{code}-{oid}", personId=f"county-{code}-{pid}",
                           name=name, title=title, role="administrator" if admin else "municipal_mayor",
                           url=VI+"#page=43" if admin else MP, checked=day,
                           asOf=VI_DATE if admin else "")]
    return dict(rows=rows, sources=[MP, VI], checked=day)


def refresh(previous, day):
    day = date.fromisoformat(str(day)).isoformat()
    current = _bundle(day)
    if previous == current:
        return previous
    _verify(_read(MP, 1_000_000), _read(VI, 9_000_000))
    return current
