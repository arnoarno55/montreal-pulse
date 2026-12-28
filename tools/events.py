"""Free in-person listings from the Ville de Montréal daily public events CSV.

https://donnees.montreal.ca/dataset/evenements-publics (CC BY 4.0).
The feed gives local date ranges, French titles and registration requirements.
It does not specify session times, days open within a range or seat availability.
"""
import csv
from datetime import date, datetime, timedelta, timezone
import gzip
import json
from pathlib import Path
import re
from zoneinfo import ZoneInfo


TZ = ZoneInfo('America/Toronto')
NAME = 'evenements-publics'
ORIGIN = 'https://donnees.montreal.ca'
CATALOG = ORIGIN + '/api/3/action/package_show?id=' + NAME
RESOURCE = '6decf611-6f11-4f34-bb36-324d804c9bad'
DOWNLOAD = (ORIGIN + '/dataset/6a4cbf2c-c9b7-413a-86b1-e8f7081e2578/resource/'
            + RESOURCE + '/download/evenements.csv')
CITY = Path(__file__).resolve().parents[1] / 'public' / 'montreal-pulse' / 'city.json'
REGISTRATION = {'Entrée libre': 'open', 'Sur inscription': 'register', 'Avec billet': 'ticket'}
REQUIRED = set('titre description url_fiche date_debut date_fin emplacement inscription '
               'cout arrondissement lat long'.split())
LINK = re.compile(r'https://montreal\.ca/evenements/[a-z0-9-]{1,200}-[0-9]{1,10}')
UNAVAILABLE = re.compile(
    r'\b(?:annul(?:ée?s?|ation)|reportée?s?|complets?|complètes?|épuisée?s?|'
    r'plus de places? disponibles?|cancelled|canceled|postponed|sold[ -]out|fully booked)\b', re.I)
# Some public hearings include residential addresses in the title and slug.
PRIVATE = re.compile(
    r'@|(?:\+?1[.\s-]*)?\(?\d{3}\)?[.\s-]*\d{3}[.\s-]*\d{4}\b|'
    r'\b\d{1,6}[a-df-z]?(?:[ ,\-]+(?:\d+(?:e|re)[ -]+)?'
    r'(?:rue|avenue|chemin|boulevard|boul|place|terrasse|av|ch|route)\b)', re.I)


def check_stamp(stamp, today):
    if not 0 <= (today - stamp.astimezone(TZ).date()).days <= 4:
        raise ValueError('Stale or future events source')


def download(folder, today, fetch):
    catalog, source = folder / 'events.json', folder / 'events.csv'
    fetch(CATALOG, catalog, 2_000_000)
    dataset = json.loads(catalog.read_bytes())['result']
    if (dataset['name'] != NAME or not re.fullmatch(
            r'https?://creativecommons\.org/licenses/by/4\.0/?', dataset['license_url'])):
        raise ValueError('Review events source or licence')
    resource = next((r for r in dataset['resources'] if r['id'] == RESOURCE), None)
    if not resource or resource['format'] != 'CSV' or resource['url'] != DOWNLOAD:
        raise ValueError('Unexpected events resource')
    size = int(resource['size'])
    if not 100 < size < 20_000_000:
        raise ValueError('Unexpected events size')
    stamp = datetime.fromisoformat(resource['last_modified'].replace('Z', '+00:00'))
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)  # CKAN timestamps are UTC
    check_stamp(stamp, today)
    fetch(DOWNLOAD, source, size)
    if source.stat().st_size != size:
        raise ValueError('Incomplete events download')
    return source, stamp.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def contains(ring, x, y):
    inside = False
    a, b = ring[-2:]
    for i in range(0, len(ring), 2):
        c, d = ring[i], ring[i + 1]
        if (b > y) != (d > y) and x < (c - a) * (y - b) / (d - b) + a:
            inside = not inside
        a, b = c, d
    return inside


def locate(areas, lat, lon):
    # Where the organizer is the whole city, resolve the published point
    # against the same quantized borough map used by My Montréal.
    x, y = (lon + 74) * 100_000, (lat - 45) * 100_000
    return next((name for name, _, _, rings in areas
                 if sum(contains(ring, x, y) for ring in rings) % 2), None)


def displayable(title, url):
    return (isinstance(title, str) and 0 < len(title) <= 200 and title.casefold() != 'nan'
            and ' '.join(title.split()) == title
            and not re.search(r'[<>\x00-\x1f\u202a-\u202e\u2066-\u2069]', title)
            and not UNAVAILABLE.search(title) and not PRIVATE.search(title)
            and isinstance(url, str) and not PRIVATE.search(url))


def local_point(lat, lon):
    return (type(lat) in (int, float) and 45.38 < lat < 45.73
            and type(lon) in (int, float) and -73.99 < lon < -73.43)


def identity(item):
    return (item['title'].casefold(), item['start'], item['end'], item['lat'],
            item['lon'], item['registration'])


def listings(source, today, through, boroughs):
    by_name = {name.replace('’', "'"): i for i, name in enumerate(boroughs)}
    areas = None
    unique = {}
    with source.open(encoding='utf-8-sig', newline='') as f:
        rows = csv.DictReader(f, strict=True)
        if not REQUIRED.issubset(rows.fieldnames or []) or len(set(rows.fieldnames)) != len(rows.fieldnames):
            raise ValueError('Unexpected events fields')
        count = 0
        for r in rows:
            count += 1
            if None in r or None in r.values():
                raise ValueError('Malformed events row')
            if r['cout'] != 'Gratuit' or r['emplacement'].replace('’', "'") not in ('En salle', "À l'extérieur"):
                continue
            start, end = date.fromisoformat(r['date_debut']), date.fromisoformat(r['date_fin'])
            if end < start:
                raise ValueError('Reversed event dates')
            if start > through or end < today:
                continue
            title = ' '.join(r['titre'].split())
            url = r['url_fiche']
            if (not displayable(title, url) or UNAVAILABLE.search(r['description'])
                    or UNAVAILABLE.search(r['inscription'])):
                continue
            if not LINK.fullmatch(url) or r['inscription'] not in REGISTRATION:
                raise ValueError('Unexpected event link or registration requirement')
            try:
                lat, lon = float(r['lat']), float(r['long'])
            except ValueError:
                continue
            if not local_point(lat, lon):
                continue
            name = r['arrondissement']
            if name == 'Ville de Montréal':
                if areas is None:
                    areas = json.loads(CITY.read_bytes())['boroughs']
                name = locate(areas, lat, lon)
                if not name:
                    continue
            b = by_name[name.replace('’', "'")]
            item = dict(title=title, start=start.isoformat(), end=end.isoformat(),
                        b=b, lat=round(lat, 4), lon=round(lon, 4),
                        registration=REGISTRATION[r['inscription']], url=url)
            key = identity(item)
            if key not in unique or url < unique[key]['url']:
                unique[key] = item
        if not count:
            raise ValueError('Empty events export')
    return sorted(unique.values(), key=lambda item: (item['start'], item['end'], item['url']))


def validate(snapshot_events, today):
    """Validate the public payload both when building it and before deployment."""
    data = snapshot_events
    if (not isinstance(data, dict) or set(data) != {'updated', 'through', 'items'}
            or not isinstance(data['items'], list) or not isinstance(data['updated'], str)
            or not re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ', data['updated'])):
        raise ValueError('Unexpected events snapshot')
    check_stamp(datetime.fromisoformat(data['updated'][:-1] + '+00:00'), today)
    through = today + timedelta(days=7)
    if data['through'] != through.isoformat():
        raise ValueError('Incorrect events window')
    keys = set()
    for item in data['items']:
        if (not isinstance(item, dict) or set(item) != {
                'title', 'start', 'end', 'b', 'lat', 'lon', 'registration', 'url'}
                or not displayable(item['title'], item['url']) or not LINK.fullmatch(item['url'])
                or item['registration'] not in REGISTRATION.values()
                or not local_point(item['lat'], item['lon'])
                or type(item['b']) is not int or item['b'] not in range(19)
                or not isinstance(item['start'], str) or not isinstance(item['end'], str)):
            raise ValueError('Invalid event data')
        start, end = date.fromisoformat(item['start']), date.fromisoformat(item['end'])
        if (start.isoformat() != item['start'] or end.isoformat() != item['end']
                or start > end or start > through or end < today):
            raise ValueError('Invalid event dates')
        key = identity(item)
        if key in keys:
            raise ValueError('Duplicate event')
        keys.add(key)
    raw = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode()
    if len(gzip.compress(raw, mtime=0)) > 70_000:
        raise ValueError('Review events size')


def build(folder: Path, today: date, fetch, boroughs: list):
    source, updated = download(folder, today, fetch)
    # Seven days including today plus the next day for the overnight rollover.
    through = today + timedelta(days=7)
    result = dict(updated=updated, through=through.isoformat(),
                  items=listings(source, today, through, boroughs))
    validate(result, today)
    return result
