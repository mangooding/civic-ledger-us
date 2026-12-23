"""Census county polygons and land overlaps matched to the roster's Congress.

The county-within-district DBF supplies the actual relationships, independent
of map scale or the availability of a current member for a seat. Never use
simplified visualization boundaries to infer membership or residential votes.
"""
from collections import defaultdict
from datetime import date
from io import BytesIO
import math
import re
from struct import unpack_from, iter_unpack
from zipfile import ZipFile

if __package__:
    from . import http_client
else:
    import http_client

CONGRESS = 119
COUNT = 3235
DELEGATES = {'DC', 'AS', 'GU', 'MP', 'PR', 'VI'}


def _sources(congress, vintage):
    # Census names CB archives by year, and includes the specific Congress in
    # both the filename and DBF field. A 404 raises before any data is returned.
    base = f'https://www2.census.gov/geo/tiger/GENZ{vintage}/shp/cb_{vintage}_us_county'
    return [base + '_5m.zip', base + f'_within_cd{congress}_500k.zip']


def _read(zf, suffix):
    member, = [f for f in zf.infolist() if f.filename.endswith(suffix)]
    if member.file_size > 16 * 1024 * 1024:
        raise ValueError('Unexpected Census file size')
    return zf.read(member)


def _table(zf):
    """Read only the character and integer fields in these dBASE tables."""
    buf = _read(zf, '.dbf')
    count, start, width = unpack_from('<IHH', buf, 4)
    columns = []
    for offset in range(32, start - 1, 32):
        field = buf[offset:offset + 11].split(b'\0')[0].decode('ascii')
        columns.append((field, buf[offset + 16]))
    if (start > len(buf) or start + width * count > len(buf)
            or sum(length for _, length in columns) + 1 != width):
        raise ValueError('Invalid Census attributes')
    for pos in range(start, start + width * count, width):
        if buf[pos] != 32:
            raise ValueError('Unexpected deleted county record')
        row = {}
        pos += 1
        for field, length in columns:
            row[field] = buf[pos:pos + length].decode('utf8').strip()
            pos += length
        yield row


def _polygons(zf):
    """Shapefile polygon rings in DBF order. Unwrap Alaska at 180°."""
    buf = _read(zf, '.shp')
    pos = 100
    while pos < len(buf):
        length = unpack_from('>I', buf, pos + 4)[0] * 2
        pos += 8
        parts, size = unpack_from('<II', buf, pos + 36)
        if (unpack_from('<I', buf, pos)[0] != 5 or not 0 < parts <= size
                or 44 + parts * 4 + size * 16 != length):
            raise ValueError('Invalid Census polygon')
        offsets = unpack_from(f'<{parts}I', buf, pos + 44) + (size,)
        coords = buf[pos + 44 + parts * 4:pos + length]
        points = [(x - 360 if x > 165 else x, y) for x, y in iter_unpack('<dd', coords)]
        yield [points[a:b] for a, b in zip(offsets, offsets[1:])]
        pos += length


def _view(polygons, rows):
    """State-local equirectangular SVG. Quantize shared vertices identically."""
    coords = [pt for rings in polygons.values() for ring in rings for pt in ring]
    xs, ys = zip(*coords)
    west, north = min(xs), max(ys)
    aspect = math.cos(math.radians((north + min(ys)) / 2))
    w, h = (max(xs) - west) * aspect, north - min(ys)
    scale = 1024 / max(w, h)
    for code, rings in polygons.items():
        paths = []
        for ring in rings:
            points = []
            for lon, lat in ring:
                point = (8 + round((lon - west) * aspect * scale), 8 + round((north - lat) * scale))
                if not points or point != points[-1]:
                    points.append(point)
            if points and points[-1] == points[0]:
                points.pop()
            if len(set(points)) < 3:
                continue
            x, y = points[0]
            parts = [f'M{x} {y}l']
            for a, b in points[1:]:
                parts.append(f'{a-x} {b-y}')
                x, y = a, b
            paths.append(' '.join(parts) + 'Z')
        if not paths:
            raise ValueError('Missing county boundary ' + code)
        rows[code]['path'] = ''.join(paths)
    return f'0 0 {round(w * scale) + 16} {round(h * scale) + 16}'


def _build(counties, districts, congress=CONGRESS, vintage=2025):
    rows, groups = {}, defaultdict(dict)
    with ZipFile(BytesIO(counties)) as zf:
        for record, rings in zip(_table(zf), _polygons(zf), strict=True):
            code, state = record['GEOID'], record['STUSPS']
            name = record['NAMELSAD']
            if (code in rows or not re.fullmatch(r'[0-9]{5}', code)
                    or not re.fullmatch('[A-Z]{2}', state) or not name or '<' in name):
                raise ValueError('Invalid county identifier or label')
            groups[state][code] = rings
            rows[code] = dict(state=state, name=name, districts=[])
    with ZipFile(BytesIO(districts)) as zf:
        for record in _table(zf):
            # Water-only overlaps (including any unassigned coastal waters)
            # do not make a district a land constituency of the county.
            if int(record['ALAND']) <= 0:
                continue
            code = record['STATEFP'] + record['COUNTYFP']
            row = rows[code]
            number = int(record[f'CD{congress}FP'])
            if row['state'] in DELEGATES and number == 98:
                number = 0
            if number not in range(53) or number in row['districts']:
                raise ValueError('Invalid congressional district ' + code)
            row['districts'].append(number)
    seats = defaultdict(set)
    for code, row in rows.items():
        row['districts'].sort()
        if not row['districts']:
            raise ValueError('No congressional coverage ' + code)
        seats[row['state']].update(row['districts'])
    if (len(rows) != COUNT or len(groups) != 56 or len(groups['CT']) != 9
            or len(groups['AK']) != 30 or sum(map(len, seats.values())) != 441
            or not all(seats[k] == {0} for k in DELEGATES)
            or any(ds != {0} and ds != set(range(1, len(ds) + 1)) for ds in seats.values())):
        raise ValueError(f'Incomplete Congress {congress} geography')
    views = {state: _view(groups[state], rows) for state in sorted(groups)}
    return dict(congress=congress, vintage=vintage, sources=_sources(congress, vintage),
                views=views, rows=dict(sorted(rows.items())))


def _get(url, stamp=None):
    headers = {'If-Modified-Since': stamp} if stamp else {}
    with http_client.get(url, stream=True, headers=headers, timeout=(6, 28),
                         allow_redirects=False) as res:
        if res.status_code == 304 and stamp:
            return None, stamp
        res.raise_for_status()
        if res.status_code != 200:
            raise ValueError(f'Census returned HTTP {res.status_code}')
        buf = bytearray()
        for chunk in res.iter_content(65536):
            buf.extend(chunk)
            if len(buf) > 24 * 1024 * 1024:
                raise ValueError('Unexpected Census archive size')
        return bytes(buf), res.headers.get('Last-Modified')


def refresh(previous, day, congress=CONGRESS):
    """Never mix Congress numbers. Publisher retains its old copy on errors.

    The 120th Congress files may be published after the transition. A stored
    119th Congress package is still valid for county boundaries during this gap
    but must not be used to assign districts to members of a different session.
    """
    day = date.fromisoformat(str(day)).isoformat()
    congress = int(congress)
    if congress not in (119, 120):
        raise ValueError(f'Unsupported county map for Congress {congress}')
    vintage = 2025 if congress == 119 else 2026
    sources = _sources(congress, vintage)
    old = previous or {}
    if (old.get('congress') != congress or old.get('vintage') != vintage
            or len(old.get('rows', {})) != COUNT or old.get('sources') != sources):
        old = {}
    if old.get('checked') == day:
        return old
    stamps = old.get('modified', {})
    files = {url: _get(url, stamps.get(url)) for url in reversed(sources)}
    if all(data is None for data, _ in files.values()):
        return dict(old, checked=day)
    for url, (data, _) in files.items():
        if data is None:
            files[url] = _get(url)
    result = _build(files[sources[0]][0], files[sources[1]][0], congress, vintage)
    return dict(result, checked=day, modified={url: m for url, (_, m) in files.items() if m})
