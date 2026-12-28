"""Build lightweight Montréal basemap and street ranges for offline interpolation.

Source: Ville de Montréal, CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/).
For each source below, see https://donnees.montreal.ca/dataset/<slug>.
Simplified and quantized. Not surveyed boundaries or guaranteed civic addresses.
Python 3.10+ standard library only. Run from any working directory:
  python3 -I tools/geo.py
Use --offline <dir> to reprocess local <slug>.geojson snapshots.
"""
import argparse
from collections import defaultdict
import gzip
from itertools import chain
import json
from pathlib import Path
from statistics import median
import unicodedata
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

OUTPUT = Path(__file__).resolve().parents[1] / 'public' / 'montreal-pulse'
ADMIN = 'limites-administratives-agglomeration'
LAND = 'limites-terrestres'
PARKS = 'grands-parcs-parcs-d-arrondissements-et-espaces-publics'
ROADS = 'geobase'
SOURCES = {
    ADMIN: '9797a946-9da8-41ec-8815-f6b276dec7e9/resource/e18bfd07-edc8-4ce8-8a5a-3b617662a794/download/limites-administratives-agglomeration.geojson',
    LAND: 'b628f1da-9dc3-4bb1-9875-1470f891afb1/resource/92cb062a-11be-4222-9ea5-867e7e64c5ff/download/limites-terrestres.geojson',
    PARKS: '2e9e4d2f-173a-4c3d-a5e3-565d79baa27d/resource/35796624-15df-4503-a569-797665f8768e/download/espace_vert.json',
    ROADS: '984f7a68-ab34-4092-9204-4bdfcca767c5/resource/9d3d60d8-4e7f-493e-8d6a-dcd040319d8d/download/geobase.json',
}

# Stable keys shared with the permit and alert feeds.
BOROUGHS = [
    'Ahuntsic-Cartierville', 'Anjou', 'Côte-des-Neiges–Notre-Dame-de-Grâce',
    'L’Île-Bizard–Sainte-Geneviève', 'Lachine', 'LaSalle', 'Le Plateau-Mont-Royal',
    'Le Sud-Ouest', 'Mercier–Hochelaga-Maisonneuve', 'Montréal-Nord', 'Outremont',
    'Pierrefonds-Roxboro', 'Rivière-des-Prairies–Pointe-aux-Trembles',
    'Rosemont–La Petite-Patrie', 'Saint-Laurent', 'Saint-Léonard', 'Verdun',
    'Ville-Marie', 'Villeray–Saint-Michel–Parc-Extension'
]


def key(value):
    return ''.join(c for c in unicodedata.normalize('NFD', value).lower() if c.isalnum())


IDS = {key(name): i for i, name in enumerate(BOROUGHS)}


class PublicFiles(HTTPRedirectHandler):
    """Only follow the City's redirects for the exact public resource."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        dest = urlsplit(newurl)
        pieces = dest.path.split('/')
        if not (dest.scheme == 'https' and dest.netloc == 'montreal-prod.storage.googleapis.com'
                and len(pieces) == 4 and pieces[1] == 'resources'
                and '/resource/' + pieces[2] + '/download/' in req.full_url):
            raise ValueError('Unexpected map redirect')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def read_city(path, limit):
    request = Request('https://donnees.montreal.ca/' + path,
                      headers={'User-Agent': 'MontrealPulse/1.0 (arnaudjoakim.com)'})
    with build_opener(PublicFiles).open(request, timeout=100) as response:
        raw = response.read(limit + 1)
    if len(raw) > limit:
        raise ValueError('Unexpected map data size')
    return raw


def load(slug, offline):
    if offline:
        raw = (offline / (slug + '.geojson')).read_bytes()
    else:
        catalog = json.loads(read_city('api/3/action/package_show?id=' + slug, 2_000_000))['result']
        if catalog['name'] != slug or 'creativecommons.org/licenses/by/4.0' not in catalog['license_url']:
            raise ValueError('Review map data source or licence')
        resource = next(r for r in catalog['resources'] if r['id'] == SOURCES[slug].split('/')[2])
        raw = read_city('dataset/' + SOURCES[slug], 80_000_000)
        if resource['size'] and len(raw) != int(resource['size']):
            raise ValueError('Incomplete map download')
    rows = json.loads(raw)['features']
    if len(rows) < {ADMIN: 30, LAND: 50, PARKS: 1400, ROADS: 42000}[slug]:
        raise ValueError('Incomplete or unexpected data: ' + slug)
    return rows


def xy(points):
    result = []
    for lon, lat, *_ in points:
        if not (-74.2 < lon < -73.25 and 45.25 < lat < 45.85):
            raise ValueError('Coordinates outside Montréal')
        pt = round((lon + 74) * 100000), round((lat - 45) * 100000)
        if not result or result[-1] != pt:
            result.append(pt)
    return result


def simplify(points, tolerance):
    """Douglas-Peucker in metres around 45.5° N, preserving all endpoints."""
    if len(points) <= 2:
        return points
    keep = {0, len(points)-1}
    work = [(0, len(points)-1)]
    while work:
        first, last = work.pop()
        a, b = points[first]
        dx = (points[last][0]-a)*0.78
        dy = (points[last][1]-b)*1.11
        length2 = dx*dx + dy*dy
        dist, pivot = tolerance*tolerance, None
        for k in range(first+1, last):
            x, y = (points[k][0]-a)*0.78, (points[k][1]-b)*1.11
            t = min(1, max(0, (x*dx + y*dy)/length2)) if length2 else 0
            d = (x-t*dx)**2 + (y-t*dy)**2
            if d > dist:
                dist, pivot = d, k
        if pivot is not None:
            keep.add(pivot)
            work.extend([(first, pivot), (pivot, last)])
    return [points[i] for i in sorted(keep)]


def flatten(points):
    return list(chain.from_iterable(points))


def rings(feature, tolerance, holes=True):
    shape = feature['geometry']
    polygons = shape['coordinates']
    if shape['type'] == 'Polygon':
        polygons = [polygons]
    elif shape['type'] != 'MultiPolygon':
        raise ValueError('Expected polygon')
    for polygon in polygons:
        for ring in polygon if holes else polygon[:1]:
            path = simplify(xy(ring), tolerance)
            if len(path) >= 4:
                yield flatten(path)


def outlines(paths):
    """Join consecutive arterial segments by street before simplifying."""
    for name in sorted(paths):
        start = defaultdict(list)
        end = defaultdict(list)
        lines = paths[name]
        for i, line in enumerate(lines):
            start[line[0]].append(i)
            end[line[-1]].append(i)
        used = set()
        for i in sorted(range(len(lines)), key=lambda i: lines[i][0] in end):
            if i in used:
                continue
            path = list(lines[i])
            used.add(i)
            while len(start[path[-1]]) == 1:
                j = start[path[-1]][0]
                if j in used:
                    break
                used.add(j)
                path.extend(lines[j][1:])
            line = simplify(path, 20)
            if len(line) > 1 and line[0] != line[-1]:
                yield flatten(line)


def network(rows):
    names, segments, centers, arterial = set(), [], defaultdict(list), defaultdict(list)
    for feature in rows:
        p = feature['properties']
        category = p['CLASSE']
        if category == 9:  # proposed roads
            continue
        name = ' '.join(p['ODONYME'].split())
        line = xy(feature['geometry']['coordinates'])
        if len(line) < 2:
            continue
        if category in (7, 8):
            arterial[name].append(line)
        left, right = (IDS.get(key(p['ARR_'+side]), -1) for side in ['GCH', 'DRT'])
        if left == right == -1:
            continue  # independent municipalities
        a, b, c, d = (p[field] for field in ('DEB_GCH', 'FIN_GCH', 'DEB_DRT', 'FIN_DRT'))
        if left == -1:
            a = b = 0
        if right == -1:
            c = d = 0
        if not (a or c) and (category == 8 or name == 'Voie Non-nommée'):
            continue
        names.add(name)
        major = int(category >= 6)
        path = flatten(simplify(line, 7))
        def add(index, l1, l2, r1, r2):
            segments.append([name, index, l1, l2, r1, r2, major, *path])
            if l1 or r1:
                centers[index].append(((path[0]+path[-2])//2, (path[1]+path[-1])//2))
        if left != right and a and c:
            add(left, a, b, 0, 0)
            add(right, 0, 0, c, d)
        else:
            add(right if left == -1 or (not a and c) else left, a, b, c, d)
    labels = sorted(names)
    codes = {name: i for i, name in enumerate(labels)}
    for line in segments:
        line[0] = codes[line[0]]
    segments.sort(key=lambda s: (s[0], s[1], s[2] or s[4], s[7], s[8]))
    if len(segments) < 30000 or len(labels) < 2500:
        raise ValueError('Unexpected street coverage')
    return dict(names=labels, segments=segments), centers, sorted(outlines(arterial))


def center(locations):
    # Use an actual address-bearing segment, not the center of a water polygon.
    x, y = map(median, zip(*locations))
    return min(locations, key=lambda p: ((p[0]-x)*.7)**2 + (p[1]-y)**2)


def build(offline):
    streets, centers, roads = network(load(ROADS, offline))
    land = [ring for feature in load(LAND, offline) for ring in rings(feature, 13)]
    areas = {}
    for feature in load(ADMIN, offline):
        p = feature['properties']
        if p['TYPE'] == 'Arrondissement':
            i = IDS[key(p['NOM'])]
            areas[i] = list(rings(feature, 6))
    boroughs = [[name, *center(centers[i]), areas[i]] for i, name in enumerate(BOROUGHS)]
    parks = []
    for feature in load(PARKS, offline):
        p = feature['properties']
        if p['TYPO1'] in ("Parc d'arrondissement", 'Grand parc') and p['COMPETENCE'] != 'Privé':
            for ring in rings(feature, 9, holes=False):
                parks.append([' '.join((p['Nom'] or '').split()), ring])
    if len(parks) < 1000 or len(roads) < 100 or len(land) < 30 or not all(areas.values()):
        raise ValueError('Unexpected map coverage')
    for label in chain(streets['names'], (park[0] for park in parks)):
        if len(label) > 160 or not label.isprintable() or any(char in label for char in '<>@'):
            raise ValueError('Unexpected map label')
    return {'streets.json': streets, 'city.json': dict(land=sorted(land), boroughs=boroughs,
                                                       parks=sorted(parks), roads=roads)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--offline', type=Path)
    args = parser.parse_args()
    files = {}
    for name, obj in build(args.offline).items():
        content = (json.dumps(obj, ensure_ascii=False, separators=(',', ':'), allow_nan=False)+'\n').encode()
        if len(content) >= 3_800_000:
            raise ValueError('File too large: ' + name)
        files[name] = content
        print(name, len(content), 'bytes, gzip', len(gzip.compress(content, 6)))
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        (OUTPUT/name).write_bytes(data)


if __name__ == '__main__':
    main()
