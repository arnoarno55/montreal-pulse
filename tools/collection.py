"""Info-collectes, Ville de Montréal (CC BY 4.0), adapted to usual pickup days.

https://donnees.montreal.ca/dataset/info-collectes
Order: garbage, recycling, food scraps, organics. The last two are alternatives.
Each polygon has an absolute box and closed-by-implication rings. First vertex
is absolute in the Pulse atlas grid, remaining vertices are relative to the last.
No City prose, addresses or HTML pass through to the public snapshot.
"""
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from runpy import run_path
from zoneinfo import ZoneInfo

GEO = run_path(str(Path(__file__).with_name('geo.py')))
TZ = ZoneInfo('America/Toronto')
ORIGIN = 'https://donnees.montreal.ca'
PACKAGE = '2df0fa28-7a7b-46c6-912f-93b215bd201e'
SOURCES = (
    ('5f3fb372-64e8-45f2-a406-f1614930305c', 'ordures-menageres', 'Ordures ménagères'),
    ('d02dac7d-a114-4113-8e52-266001447591', 'matieres-recyclables', 'Matières recyclables'),
    ('61e8c7e6-9bf1-45d9-8ebe-d7c0d50cfdbb', 'residus-alimentaires', 'Résidus alimentaires'),
    ('06ec4987-47c9-4f05-a1ae-e164a96699c7', 'matieres-organiques', 'Matières organiques'),
)
EN = 'Sunday Monday Tuesday Wednesday Thursday Friday Saturday'.split()
FR = 'Dimanche Lundi Mardi Mercredi Jeudi Vendredi Samedi'.split()
CHECK = ['Check address', 'Vérifier l’adresse', None]
QUALIFIERS = {
    'week': ('Check week', 'Semaine à vérifier'),
    'dates': ('Check dates', 'Dates à vérifier'),
    'address': ('Check address', 'Vérifier l’adresse'),
}


def check(ok, message):
    if not ok:
        raise ValueError('Info-collectes: ' + message)


def label(day, qualifier=None):
    if qualifier is None:
        return [EN[day], FR[day], day]
    en, fr = QUALIFIERS[qualifier]
    return [EN[day] + ' · ' + en, FR[day] + ' · ' + fr, None]


# JOUR and FREQUENCE are normally empty. Require both official messages to
# agree on an explicit pickup heading, never the first weekday anywhere in
# instructions (which can refer to placing a bin out, or a different service).
HEADING_FR = (r'(?:jours?(?:\(s\))? de collecte(?: zone \d+)?[ :]+'
              r'(?:secteur \d+ |pour tous les immeubles[ :]+)?'
              r'|(?:a|ont) lieu (?:une semaine sur deux |1 fois par semaine, soit )?les? )')
HEADING_EN = (r'(?:collection days?(?:\(s\))?(?: zone \d+)?[ :]+'
              r'(?:sector \d+ |all buildings[ :]+)?'
              r'|takes? place (?:every other week |once a week )?on )')


def heading(message, pattern, names):
    # Some City fields concatenate adjacent words, e.g. "TuesdayHours".
    normalized = message.casefold()
    days = [i for i, name in enumerate(names) if name.casefold() in normalized]
    if len(days) == 1 and re.search(pattern + names[days[0]].casefold(), normalized):
        return days[0]
    return None


def schedule(props):
    def read(key):
        raw = props[key] or ''
        check(isinstance(raw, str) and len(raw) < 12_000, 'unexpected instruction field')
        return ' '.join(raw.split()).casefold()

    fr, en = read('MESSAGE_FR'), read('MESSAGE_EN')
    fr_ex, en_ex = read('EXCEPTION_FR'), read('EXCEPTION_EN')
    if not fr and not en:
        return None
    if (fr.startswith('la collecte des résidus alimentaires est incluse dans la collecte des matières organiques')
            or fr.startswith('la collecte des matières organiques est offerte via les collectes')):
        return None  # The other layer provides the actual pickup, avoid duplicating it.
    if re.search(r"aucune collecte|pas de collecte|no collection|not collected", fr + ' ' + en):
        return CHECK
    day = heading(fr, HEADING_FR, FR)
    if day is None or day != heading(en, HEADING_EN, EN):
        return CHECK

    # The city sometimes places dates, seasonal frequencies and different
    # schedules for particular buildings in separate exception fields.
    notes = ' '.join((fr, fr_ex, en, en_ex))
    if re.search(r'sur (?:deux|2)|(?:deux|2) semaines|every (?:other|two|2)|bi-?weekly|altern', notes):
        return label(day, 'week')
    if re.search(r'férié|holiday|\b20\d\d\b|reportée?|rescheduled|annul|cancel|'
                 r'saison|season|semaine [ab]\b|monthly|par mois', notes):
        return label(day, 'dates')
    if (fr_ex or en_ex or props.get('JOUR') or props.get('FREQUENCE')
            or re.search(r'logement|dwelling|adresse|address|sauf|except|appartement|apartment|'
                         r'buildings? with|immeubles? de |bâtiments? de |unités? d.occupation', notes)):
        return label(day, 'address')
    return label(day)


def bounds(points):
    xs, ys = zip(*points)
    return [min(xs), min(ys), max(xs), max(ys)]


def polygons(geometry):
    kind, coords = geometry['type'], geometry['coordinates']
    check(kind in ('Polygon', 'MultiPolygon') and coords, 'missing zone')
    for polygon in [coords] if kind == 'Polygon' else coords:
        check(polygon, 'empty polygon')
        rings = []
        for position, ring in enumerate(polygon):
            check(len(ring) >= 4 and ring[0] == ring[-1], 'open ring')
            raw = GEO['xy'](ring)
            points = GEO['simplify'](raw, 1.0)  # metres
            if len(points) < 4:
                points = raw  # Retain narrow islands and holes if possible.
            # Tiny slivers in the export can collapse to a line on the 1 m
            # grid. Do not interpret a hole as an exterior if this happens.
            if len(set(points)) < 3:
                if position == 0:
                    break
                continue
            if not rings:
                box = bounds(points)
            deltas = list(points[0])
            for (x, y), (u, v) in zip(points, points[1:-1]):
                deltas.extend([u - x, v - y])
            rings.append(deltas)
        if rings:
            yield box, rings


def fresh(stamp, today):
    age = (today - stamp.astimezone(TZ).date()).days
    check(0 <= age <= 45, 'stale or future collection data')


def build(folder, today, fetch):
    metadata = folder / 'info-collectes.json'
    fetch(ORIGIN + '/api/3/action/package_show?id=info-collectes', metadata, 2_000_000)
    dataset = json.loads(metadata.read_bytes())['result']
    check(dataset['id'] == PACKAGE and dataset['name'] == 'info-collectes'
          and re.fullmatch(r'https?://creativecommons\.org/licenses/by/4\.0/?', dataset['license_url']),
          'review source or licence')
    catalogue = {r['id']: r for r in dataset['resources']}
    schedules, zones, stamps = [], [], []
    for kind, (identifier, slug, material) in enumerate(SOURCES):
        row = catalogue[identifier]
        url = f'{ORIGIN}/dataset/{PACKAGE}/resource/{identifier}/download/collecte-des-{slug}.geojson'
        check(row['url'] == url, 'unexpected resource URL')
        size = int(row['size'])
        check(100 < size < 12_000_000, 'unexpected resource size')
        stamp = datetime.fromisoformat(row['last_modified'].replace('Z', '+00:00'))
        stamp = stamp.replace(tzinfo=timezone.utc) if stamp.tzinfo is None else stamp.astimezone(timezone.utc)
        fresh(stamp, today)
        stamps.append(stamp)
        target = folder / (slug + '.geojson')
        fetch(url, target, size)
        check(target.stat().st_size == size, 'incomplete download')
        data = json.loads(target.read_bytes())
        check(data['type'] == 'FeatureCollection'
              and data['crs']['properties']['name'] == 'urn:ogc:def:crs:OGC:1.3:CRS84',
              'unexpected coordinate system')
        check(len(data['features']) >= (80, 70, 70, 24)[kind], 'incomplete zone export')
        for feature in data['features']:
            p = feature['properties']
            item = schedule(p)
            if item is None:
                continue
            check(p['TYPE_DECHET'] == material, 'collection type changed')
            if item not in schedules:
                schedules.append(item)
            for box, rings in polygons(feature['geometry']):
                zones.append([kind, schedules.index(item), box, rings])
    # Report the oldest included update, so no stream appears fresher than it is.
    result = dict(updated=min(stamps).strftime('%Y-%m-%dT%H:%M:%SZ'), schedules=schedules, zones=zones)
    validate(result, today)
    return result


def validate(collections, today):
    """Recheck the generated payload before publishing, without external I/O."""
    check(set(collections) == {'updated', 'schedules', 'zones'}, 'unexpected fields')
    fresh(datetime.strptime(collections['updated'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc), today)
    schedules, zones = collections['schedules'], collections['zones']
    allowed = [CHECK] + [label(i, qualifier) for i in range(7) for qualifier in [None, *QUALIFIERS]]
    check(0 < len(schedules) <= len(allowed)
          and all(s in allowed and (s[2] is None or type(s[2]) is int) for s in schedules),
          'invalid schedule')
    counts = [0] * len(SOURCES)
    for kind, idx, box, rings in zones:
        check(type(kind) is int and kind in range(len(SOURCES))
              and type(idx) is int and idx in range(len(schedules)), 'invalid zone reference')
        check(rings and len(box) == 4 and all(type(i) is int for i in box), 'invalid zone bounds')
        if schedules[idx] != CHECK:
            counts[kind] += 1
        for pos, ring in enumerate(rings):
            check(len(ring) >= 6 and len(ring) % 2 == 0 and all(type(i) is int for i in ring),
                  'invalid ring')
            x = y = 0
            points = []
            for i in range(0, len(ring), 2):
                x, y = x + ring[i], y + ring[i + 1]
                check(0 < x < 60_000 and 37_000 < y < 74_000, 'outside Montréal')
                points.append((x, y))
            check(len(set(points)) >= 3 and (pos or bounds(points) == box), 'invalid geometry')
    check(all(count >= minimum for count, minimum in zip(counts, [70, 70, 50, 12])),
          'incomplete zone coverage')
