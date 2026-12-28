"""Build the two Montréal Pulse data snapshots. Python 3.10+, no dependencies.

Only metadata and allowlisted public downloads are read. Original exports,
applicants, house numbers, descriptions and contractor details are not published.
Source: Ville de Montréal, données ouvertes, CC BY 4.0. See DATASETS below.
"""
import argparse
import csv
import gzip
import hashlib
import json
import os
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import re
from runpy import run_path
from tempfile import TemporaryDirectory
import time
import unicodedata
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1] / 'public' / 'montreal-pulse'
TZ = ZoneInfo('America/Toronto')
ORIGIN = 'https://donnees.montreal.ca'
DATASETS = {
    'permis-construction': {'permits': '5232a72d-235a-48eb-ae20-bb9d501300ad'},
    'info-travaux': {'roads': 'cc41b532-f12d-40fb-9f55-eb58c9a2b12b',
                     'impacts': 'a2bc8014-488c-495d-941b-e7ae1999d1bd'},
    'avis-alertes': {'alerts': 'd249e452-46f5-422f-91ae-898c98eea6cc'},
}
BOROUGHS = [
    'Ahuntsic-Cartierville', 'Anjou', 'Côte-des-Neiges–Notre-Dame-de-Grâce',
    'L’Île-Bizard–Sainte-Geneviève', 'Lachine', 'LaSalle', 'Le Plateau-Mont-Royal',
    'Le Sud-Ouest', 'Mercier–Hochelaga-Maisonneuve', 'Montréal-Nord', 'Outremont',
    'Pierrefonds-Roxboro', 'Rivière-des-Prairies–Pointe-aux-Trembles',
    'Rosemont–La Petite-Patrie', 'Saint-Laurent', 'Saint-Léonard', 'Verdun',
    'Ville-Marie', 'Villeray–Saint-Michel–Parc-Extension',
]
TYPES = ('CO', 'TR', 'DE', 'CA')
ALERTS = {'Circulation et transport': 'traffic', 'Déchets et recyclage': 'waste',
          'Eau et aqueduc': 'water', 'Parcs et bâtiments municipaux': 'parks',
          'Séances publiques': 'meeting', 'Urgence': 'urgent', 'Stationnement': 'parking',
          'Déneigement': 'snow', 'Complexes sportifs': 'sports'}
NOTICE_INDEX = 'https://montreal.ca/avis-et-alertes'
STREET_NUMBER = re.compile(r'\b\d{1,6}[a-df-z]?(?:[ ,\-]+(?:\d+(?:e|re)[ -]+)?'
                           r'(?:rue|avenue|chemin|boulevard|boul|place|terrasse|av|ch|route)\b)', re.I)
CONTACT = re.compile(r'@|(?:\+?1[.\s-]*)?\(?\d{3}\)?[.\s-]*\d{3}[.\s-]*\d{4}\b')


def check(ok, message):
    if not ok:
        raise ValueError(message)


def key(s):
    return re.sub('[^a-z0-9]', '', unicodedata.normalize('NFKD', s).lower())


BOROUGH = {key(name): i for i, name in enumerate(BOROUGHS)}
BOROUGH.update({'stlaurent': 14, 'plateaumontroyal': 6, 'sudouest': 7})


def text(s):
    s = ' '.join(s.split())
    check(len(s) < 450 and not re.search(r'[<>\x00-\x1f]', s)
          and not CONTACT.search(s), 'Unexpected display string')
    return s


def uid(*parts):
    return hashlib.sha256('\n'.join(parts).encode()).hexdigest()[:16]


def utc(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00')).replace(tzinfo=timezone.utc)


def local_day(s):
    return utc(s).astimezone(TZ).date().isoformat()


class CityDownloads(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urlsplit(newurl)
        check(target.scheme == 'https' and target.netloc == 'montreal-prod.storage.googleapis.com'
              and target.path.startswith('/resources/') and len(target.path.split('/')) == 4
              and '/resource/' + target.path.split('/')[2] + '/download/' in req.full_url,
              'Unexpected download redirect')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url, target, expected):
    check(url.startswith(ORIGIN + '/'), 'Unknown data host')
    for attempt in range(3):
        try:
            req = Request(url, headers={'User-Agent': 'MontrealPulse/2.0 (arnaudjoakim.com)'})
            with build_opener(CityDownloads).open(req, timeout=90) as response, target.open('wb') as out:
                while block := response.read(512 * 1024):
                    out.write(block)
                    check(out.tell() <= expected, 'Oversized response')
            return
        except (URLError, TimeoutError, ConnectionError):
            if attempt == 2:
                raise
            time.sleep(3 * (attempt + 1))


def download(folder, today):
    paths, timestamps = {}, {}
    for name, resources in DATASETS.items():
        target = folder / (name + '.json')
        fetch(ORIGIN + '/api/3/action/package_show?id=' + name, target, 2_000_000)
        dataset = json.loads(target.read_bytes())['result']
        check(dataset['name'] == name and 'creativecommons.org/licenses/by/4.0' in dataset['license_url'],
              'Review source or license for ' + name)
        catalog = {row['id']: row for row in dataset['resources']}
        for tag, identifier in resources.items():
            row = catalog[identifier]
            url = row['url']
            check('/resource/' + identifier + '/download/' in url, 'Resource changed')
            paths[tag] = folder / (tag + '.download')
            size = int(row['size'])
            check(100 < size < (350_000_000 if tag == 'permits' else 20_000_000), 'Unexpected size')
            updated = utc(row['last_modified'])
            age = (today - updated.astimezone(TZ).date()).days
            check(0 <= age <= (21 if tag == 'permits' else 4), 'Stale source: ' + tag)
            timestamps[tag] = updated.strftime('%Y-%m-%dT%H:%M:%SZ')
            fetch(url, paths[tag], size)
            check(paths[tag].stat().st_size == size, 'Incomplete download: ' + tag)
    return paths, timestamps


def rows(path):
    with path.open('r', encoding='utf-8-sig', newline='') as f:
        yield from csv.DictReader(f, strict=True)


def valid(lat, lon):
    return 45.38 < lat < 45.73 and -73.99 < lon < -73.43


def use(s):
    s = key(s)
    if s in ('habitation', 'residentiel'):
        return 'home'
    if s.startswith('commerc') or s == 'service':
        return 'commerce'
    if s.startswith('industrie'):
        return 'industry'
    if s.startswith(('gouvernement', 'institution', 'public', 'parc', 'proprietepublique')):
        return 'public'
    return 'other'


def street(s):
    # Drop the whole field unless we can separate the civic number and street.
    m = re.fullmatch(r'\d+[a-zA-Z]?\s+((?:[^\d\W]|\d+(?:e|re)\s).*)', s.strip())
    return text(m[1]) if m and not re.search(r'\b\d+\b', m[1]) else ''


def street_name(s):
    value = text(s)
    return '' if re.match(r'^\d+\b', value) or STREET_NUMBER.search(value) else value


def permits(path, today):
    counts = defaultdict(lambda: [[0] * 4 for _ in BOROUGHS])
    bins = defaultdict(lambda: defaultdict(lambda: [0] * 4))
    recent, latest, total, mapped = [], '', 0, 0
    minimum = (today - timedelta(days=120)).isoformat()
    for row in rows(path):
        day = row['date_emission']
        year = date.fromisoformat(day).year
        latest = max(day, latest)
        code = row['code_type_base_demande']
        category = TYPES.index(code)
        b = BOROUGH[key(row['arrondissement'])]
        counts[year][b][category] += 1
        total += 1
        lat, lon = float(row['latitude'] or 0), float(row['longitude'] or 0)
        if not valid(lat, lon):
            continue
        mapped += 1
        # Approx. 670 × 700 m cells. Include borough so map filters match totals.
        cell = (round(round(lat / .006) * .006, 3), round(round(lon / .009) * .009, 3), b)
        bins[year][cell][category] += 1
        if day >= minimum:
            recent.append(dict(id='p' + uid(row['id_permis']), date=day, type=code, b=b,
                               lat=round(lat, 3), lon=round(lon, 3),
                               street=street(row['emplacement']), use=use(row['description_type_batiment'])))
    check(total >= 550_000 and mapped >= total * .92, 'Incomplete permit records')
    check(0 <= (today - date.fromisoformat(latest)).days <= 30, 'Unexpected latest permit')
    check(sorted(counts) == list(range(1990, max(counts) + 1)), 'Missing or unexpected years')
    cutoff = (date.fromisoformat(latest) - timedelta(days=89)).isoformat()
    recent = [r for r in recent if r['date'] >= cutoff]
    recent.sort(key=lambda r: (r['date'], r['id']), reverse=True)
    check(len(recent) >= 500, 'Not enough recent permits')
    history = dict(latest=latest, boroughs=BOROUGHS, years=[
        dict(year=y, counts=counts[y], bins=[[*k, *v] for k, v in sorted(bins[y].items())])
        for y in sorted(counts)])
    print(f'Permits: {total:,} total, {mapped:,} mapped, {len(recent):,} mapped in latest 90 days')
    return recent, history


def reason(s):
    categories = {'construction': 'work', 'toiture': 'work', 'demenagement': 'move',
                  'egouts': 'water', 'entretien': 'upkeep', 'reseauxroutier': 'street',
                  's2infrastructure': 'utility', 's3infrastructure': 'utility', 'trottoir': 'sidewalk'}
    return next((v for k, v in categories.items() if key(s).startswith(k)), 'other')


def impact(s):
    return 2 if s.startswith('Barr') else 1 if s.startswith('Obstru') else 0


def roads(works, impacts, today):
    segments, output = defaultdict(list), {}
    for row in rows(impacts):
        segments[row['id_request']].append(row)
    joined = 0
    for r in rows(works):
        if r['currentstatus'] != 'Permis émis':
            continue
        start, end = local_day(r['duration_start_date']), local_day(r['duration_end_date'])
        check(start <= end, 'Invalid roadwork period')
        if end < today.isoformat():
            continue
        lat, lon = float(r['latitude'] or 0), float(r['longitude'] or 0)
        if not valid(lat, lon):
            continue
        links = segments[r['id']]
        joined += len(links)
        for seg in links or [{}]:
            name = street_name(seg.get('name') or r['occupancy_name'])
            if not seg and (re.search(r'\d', name) or not name.startswith(('Parc ', 'Mairie ', 'Place ', 'Ruelle'))):
                name = ''
            first, last = street_name(seg.get('fromname', '')), street_name(seg.get('toname', ''))
            identifier = 'r' + uid(r['id'], name, first, last)
            record = dict(id=identifier, lat=round(lat, 5), lon=round(lon, 5), start=start, end=end,
                          b=BOROUGH[key(r['boroughid'])], reason=reason(r['reason_category']),
                          street=name, to=last, walk=impact(seg.get('sidewalk_blockedtype', '')),
                          bike=impact(seg.get('bikepath_blockedtype', '')))
            record['from'] = first
            if identifier in output:
                for field in ('walk', 'bike'):
                    record[field] = max(record[field], output[identifier][field])
            output[identifier] = record
    check(joined > 0 and len(output) > 10, 'Missing roadwork or segment data')
    return sorted(output.values(), key=lambda r: (r['start'], r['id']), reverse=True)


def coordinates(value):
    if value and isinstance(value[0], (float, int)):
        if valid(value[1], value[0]):
            yield (value[1], value[0])
    else:
        for item in value:
            yield from coordinates(item)


def alert_boroughs(title):
    aliases = {**BOROUGH, 'cdnndg': 2, 'mhm': 8, 'rdppat': 12}
    tail = key(title.split('rrondissement')[-1])
    return sorted({b for name, b in aliases.items() if tail.endswith(name)})


def notice_link(url):
    parts = urlsplit(url)
    check(parts.scheme == 'https' and parts.netloc == 'montreal.ca'
          and re.fullmatch(r'/alertes/[\w\-\u2009]+', parts.path)
          and not parts.query and not parts.fragment and not re.search(r'[\x00-\x20]', url),
          'Unknown municipal link')
    return url


def alerts(path, today):
    # Publication windows are not event dates. Only recent announcements appear.
    items = json.loads(path.read_bytes())['features']
    check(len(items) > 10, 'Incomplete alert feed')
    notices = {}
    for feature in items:
        r = feature['properties']
        start, end = local_day(r['date_debut']), local_day(r['date_fin'])
        if not (today - timedelta(days=13)).isoformat() <= start <= today.isoformat() <= end:
            continue
        url = notice_link(r['lien'])
        points = list(coordinates((feature['geometry'] or {}).get('coordinates', [])))
        lat, lon = (round(sum(axis) / len(axis), 4) for axis in zip(*points)) if points else (None, None)
        title = text(r['titre'])
        boroughs = alert_boroughs(title)
        identifier = 'a' + uid(url)
        # Some City notices and their slugs quote civic addresses. Avoid exposing them.
        if STREET_NUMBER.search(title) or STREET_NUMBER.search(url):
            title = r['type'] if r['type'] in ALERTS else 'Avis'
            url = NOTICE_INDEX
            lat, lon = None, None
        if identifier not in notices or start >= notices[identifier]['start']:
            notices[identifier] = dict(id=identifier, title=title, url=url, b=boroughs,
                                       start=start, end=end, type=ALERTS.get(r['type'], 'other'),
                                       lat=lat, lon=lon)
    return sorted(notices.values(), key=lambda r: (r['start'], r['id']), reverse=True)


def build(paths, timestamps, today):
    recent, history = permits(paths['permits'], today)
    now = dict(asOf=today.isoformat(), latest=history['latest'], updated=timestamps,
               boroughs=BOROUGHS, permits=recent, roads=roads(paths['roads'], paths['impacts'], today),
               alerts=alerts(paths['alerts'], today))
    for table in ('permits', 'roads', 'alerts'):
        check(len({r['id'] for r in now[table]}) == len(now[table]), 'Duplicate ' + table)
    return {'history.json': history, 'now.json': now}


def save(snapshots, output):
    payloads = {}
    for name, data in snapshots.items():
        raw = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode()
        compressed = len(gzip.compress(raw, mtime=0))
        print(f'{name}: {len(raw):,} bytes, {compressed:,} compressed')
        check(len(raw) < 3_800_000 and compressed < (350_000 if name == 'history.json' else 450_000),
              'Review snapshot size')
        path = output / name
        if path.exists():
            old = json.loads(path.read_bytes())
            check(data['latest'] >= old['latest'], 'Permit date regressed')
            if name == 'now.json':
                for k, v in data['updated'].items():
                    check(v >= old['updated'][k], 'Source date regressed')
                for feed in ('collections', 'events'):
                    check(data[feed]['updated'] >= old.get(feed, {}).get('updated', ''),
                          feed + ' source date regressed')
        payloads[name] = raw
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output) as folder:
        for filename, raw in payloads.items():
            (Path(folder) / filename).write_bytes(raw)
        for filename in payloads:
            os.replace(Path(folder) / filename, output / filename)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT)
    args = parser.parse_args()
    today = datetime.now(TZ).date()
    with TemporaryDirectory() as folder:
        sources, modified = download(Path(folder), today)
        snapshots = build(sources, modified, today)
        # Workers run with -I. Load only these two sibling modules by absolute path.
        tools = Path(__file__).resolve().parent
        current = snapshots['now.json']
        current['collections'] = run_path(str(tools / 'collection.py'))['build'](Path(folder), today, fetch)
        current['events'] = run_path(str(tools / 'events.py'))['build'](Path(folder), today, fetch, BOROUGHS)
        save(snapshots, args.output)


if __name__ == '__main__':
    main()
