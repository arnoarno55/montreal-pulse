"""Offline Info-collectes checks. Run python3 -I tools/test_collection.py."""
from datetime import date, timedelta
import gzip
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest


TOOLS = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('collection', TOOLS / 'collection.py')
collection = importlib.util.module_from_spec(spec)
spec.loader.exec_module(collection)


def message(fr='Jour de collecte : Jeudi', en='Collection day: Thursday', **fields):
    return dict(MESSAGE_FR=fr, MESSAGE_EN=en, EXCEPTION_FR=None, EXCEPTION_EN=None) | fields


def contains(rings, x, y):
    """Independent parity check, including the implicit closing segment."""
    inside = False
    for ring in rings:
        a, b = sum(ring[::2]), sum(ring[1::2])
        u = v = 0
        for dx, dy in zip(ring[::2], ring[1::2]):
            u, v = u + dx, v + dy
            if (b > y) != (v > y) and x < a + (y - b) * (u - a) / (v - b):
                inside = not inside
            a, b = u, v
    return inside


class Schedules(unittest.TestCase):
    def test_bilingual_days_and_concatenated_fields(self):
        for day, (en, fr) in enumerate(zip(collection.EN, collection.FR)):
            item = message(f'Jour(s) de collecte : {fr}Heures de dépôt',
                           f'Collection day(s) : {en}Hours')
            self.assertEqual(collection.schedule(item), [en, fr, day])
        item = message('La collecte a lieu les MARDIS.', 'Collections take place on TUESDAYS.')
        self.assertEqual(collection.schedule(item), ['Tuesday', 'Mardi', 2])

    def test_no_day_from_a_bin_instruction_or_a_conflict(self):
        for item in (message(en=None), message(en='Collection day: Friday'),
                     message('Dépôt le jeudi', 'Put bins out on Thursday'),
                     message('Aucune collecte a lieu le jeudi', 'No collection takes place on Thursday'),
                     message('Jour de collecte : jeudi ou samedi', 'Collection day: Thursday or Saturday')):
            self.assertEqual(collection.schedule(item), collection.CHECK)
        self.assertIsNone(collection.schedule(message(None, None)))
        self.assertIsNone(collection.schedule(message(
            'La collecte des résidus alimentaires est incluse dans la collecte des matières organiques.',
            'Food waste is included in organic waste.')))

    def test_no_weekly_projection_for_exceptions(self):
        for item, reason in (
            (message(EXCEPTION_FR='Une fois toutes les deux semaines.'), 'week'),
            (message(en='Collection day: Thursday, every other week.'), 'week'),
            (message(EXCEPTION_EN='Holiday rescheduled to Friday.'), 'dates'),
            (message(EXCEPTION_FR='Côté pair uniquement.'), 'address'),
            (message(fr='Jour de collecte : Jeudi, immeubles de 8 logements.'), 'address'),
            (message(FREQUENCE='variable'), 'address'),
        ):
            result = collection.schedule(item)
            self.assertEqual(result, collection.label(4, reason))
            self.assertIsNone(result[2])

    def test_only_fixed_labels_are_republished(self):
        item = message(en='Collection day: Thursday. <a>private@example.test</a>')
        self.assertEqual(collection.schedule(item), ['Thursday', 'Jeudi', 4])
        with self.assertRaises(ValueError):
            collection.schedule(message(en='x' * 12_000))


class Geometry(unittest.TestCase):
    def test_holes_multipart_and_closure(self):
        def square(x, y, side):
            return [[u / 100000 - 74, v / 100000 + 45] for u, v in
                    [(x, y), (x, y + side), (x + side, y + side), (x + side, y), (x, y)]]

        outer, hole, island = square(41000, 51000, 400), square(41100, 51100, 100), square(42000, 51000, 80)
        geometry = dict(type='MultiPolygon', coordinates=[[outer, hole], [island]])
        (bounds, rings), (_, other) = collection.polygons(geometry)
        self.assertEqual(bounds, [41000, 51000, 41400, 51400])
        self.assertTrue(contains(rings, 41040, 51040))
        self.assertFalse(contains(rings, 41150, 51150))
        self.assertFalse(contains(rings, 42010, 51010))
        self.assertTrue(contains(other, 42010, 51010))
        with self.assertRaises(ValueError):
            list(collection.polygons(dict(type='Polygon', coordinates=[outer[:-1]])))


class Freshness(unittest.TestCase):
    def test_reject_missing_licence_changed_url_stale_and_truncated_data(self):
        identifier, slug, _ = collection.SOURCES[0]
        origin = collection.ORIGIN
        package = collection.PACKAGE
        url = f'{origin}/dataset/{package}/resource/{identifier}/download/collecte-des-{slug}.geojson'
        resource = dict(id=identifier, size=5000, url=url, last_modified='2026-12-27T06:00:00')
        licence = 'https://creativecommons.org/licenses/by/4.0/'
        today = date(2026, 12, 27)
        for change, link, error in (
            ({}, '', 'licence'),
            ({'url': url + '?redirect=1'}, licence, 'URL'),
            ({'last_modified': '2026-10-01T06:00:00'}, licence, 'stale'),
            ({'last_modified': '2026-12-28T06:00:00'}, licence, 'future'),
            ({}, licence, 'incomplete download'),
        ):
            dataset = dict(id=package, name='info-collectes', license_url=link, resources=[resource | change])

            def fetch(source, target, limit):
                if source == origin + '/api/3/action/package_show?id=info-collectes':
                    target.write_bytes(json.dumps(dict(result=dataset)).encode())
                else:
                    self.assertEqual(source, url)
                    self.assertEqual(limit, 5000)
                    target.write_bytes(b'{}')

            with TemporaryDirectory() as folder, self.assertRaisesRegex(ValueError, error):
                collection.build(Path(folder), today, fetch)


class Snapshot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        now = json.loads((TOOLS.parent / 'public/montreal-pulse/now.json').read_bytes())
        cls.day = date.fromisoformat(now['asOf'])
        cls.feed = now['collections']

    def test_size_and_freshness(self):
        collection.validate(self.feed, self.day)
        with self.assertRaises(ValueError):
            collection.validate(self.feed, self.day + timedelta(days=46))
        raw = json.dumps(self.feed, ensure_ascii=False, separators=(',', ':')).encode()
        self.assertLess(len(gzip.compress(raw, 6)), 175_000)

    def test_invalid_snapshots(self):
        first = self.feed['zones'][0]
        for changes in ({'extra': 'private'}, {'schedules': [['unexpected', 'value', 0]]},
                        {'zones': []}, {'zones': [[first[0], -1, *first[2:]]]},
                        {'zones': [[*first[:3], [[0, 1, 2, 3, 4, 5]]]]}):
            with self.assertRaises(ValueError):
                collection.validate(self.feed | changes, self.day)

    def test_representative_locations_without_freezing_weekdays(self):
        # City sectors in Ville-Marie, Plateau, Lachine and MHM. Do not pin
        # particular weekdays. They are expected to change on refresh.
        for x, y, compost in [(44500, 50500, 2), (41500, 53000, 3), (29600, 44000, 3), (47000, 56000, 2)]:
            kinds = {k for k, _, (w, s, e, n), rings in self.feed['zones']
                     if w <= x <= e and s <= y <= n and contains(rings, x, y)}
            self.assertEqual(kinds, {0, 1, compost})


if __name__ == '__main__':
    unittest.main()
