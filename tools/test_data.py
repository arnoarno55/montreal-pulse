"""Offline release checks. Run python3 -I tools/test_data.py after tools/data.py."""
import importlib.util
import io
import json
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import URLError


spec = importlib.util.spec_from_file_location('data', Path(__file__).with_name('data.py'))
data = importlib.util.module_from_spec(spec)
spec.loader.exec_module(data)


class Snapshots(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.current = json.loads((data.ROOT / 'now.json').read_bytes())
        cls.history = json.loads((data.ROOT / 'history.json').read_bytes())
        cls.day = date.fromisoformat(cls.current['asOf'])

    def test_history(self):
        self.assertEqual(set(self.history), {'latest', 'boroughs', 'years'})
        self.assertEqual(self.history['latest'], self.current['latest'])
        self.assertEqual(self.history['boroughs'], data.BOROUGHS)
        years = self.history['years']
        self.assertEqual([y['year'] for y in years], list(range(1990, int(self.current['latest'][:4]) + 1)))
        total = mapped = 0
        for year in years:
            self.assertEqual(set(year), {'year', 'counts', 'bins'})
            self.assertEqual(len(year['counts']), 19)
            remaining = [list(row) for row in year['counts']]
            for row in remaining:
                self.assertEqual(len(row), 4)
                self.assertTrue(all(type(v) is int and v >= 0 for v in row))
                total += sum(row)
            for lat, lon, b, *values in year['bins']:
                self.assertTrue(45.37 <= lat <= 45.74 and -74.0 <= lon <= -73.42)
                self.assertIn(b, range(19))
                self.assertEqual(len(values), 4)
                self.assertTrue(all(type(v) is int and v >= 0 for v in values))
                mapped += sum(values)
                for i, value in enumerate(values):
                    remaining[b][i] -= value
                    self.assertGreaterEqual(remaining[b][i], 0)
        self.assertGreaterEqual(total, 550_000)
        self.assertGreaterEqual(mapped, total * .92)

    def test_records(self):
        fields = {
            'permits': 'id lat lon b date type street use',
            'roads': 'id lat lon b start end street from to walk bike reason',
            'alerts': 'id lat lon b start end url title type',
        }
        self.assertEqual(set(self.current), {'latest', 'asOf', 'updated', 'boroughs', 'events', 'collections', *fields})
        self.assertEqual(set(self.current['updated']), {'permits', 'roads', 'impacts', 'alerts'})
        for key, stamp in self.current['updated'].items():
            age = (self.day - date.fromisoformat(data.local_day(stamp))).days
            self.assertIn(age, range(22 if key == 'permits' else 5))
        self.assertEqual(self.current['boroughs'], data.BOROUGHS)
        latest = date.fromisoformat(self.current['latest'])
        self.assertIn((self.day - latest).days, range(31))
        self.assertGreater(len(self.current['permits']), 500)
        self.assertGreater(len(self.current['roads']), 10)
        for group, keys in fields.items():
            records = self.current[group]
            self.assertEqual(len(records), len({r['id'] for r in records}))
            for r in records:
                self.assertEqual(set(r), set(keys.split()))
                self.assertRegex(r['id'], '^' + group[0] + '[0-9a-f]{16}$')
                if group == 'alerts' and r['lat'] is None:
                    self.assertIsNone(r['lon'])
                else:
                    self.assertTrue(data.valid(r['lat'], r['lon']))
                if group == 'alerts':
                    self.assertTrue(all(b in range(19) for b in r['b']))
                    self.assertIn(r['type'], {*data.ALERTS.values(), 'other'})
                    if r['url'] != data.NOTICE_INDEX:
                        self.assertEqual(data.notice_link(r['url']), r['url'])
                    self.assertNotRegex(r['url'], data.STREET_NUMBER)
                    self.assertNotRegex(r['title'], data.STREET_NUMBER)
                    self.assertEqual(data.text(r['title']), r['title'])
                    self.assertIn((self.day - date.fromisoformat(r['start'])).days, range(14))
                    self.assertGreaterEqual(date.fromisoformat(r['end']), self.day)
                    continue
                self.assertIn(r['b'], range(19))
                for label in ('street', 'from', 'to'):
                    value = r.get(label, '')
                    self.assertNotRegex(value, r'^\d+\b')
                    self.assertNotRegex(value, data.STREET_NUMBER)
                    self.assertEqual(data.text(value), value)
                if group == 'permits':
                    self.assertNotRegex(r['street'], r'\b\d+\b')
                    self.assertIn((latest - date.fromisoformat(r['date'])).days, range(90))
                    self.assertIn(r['type'], data.TYPES)
                    self.assertIn(r['use'], {'home', 'commerce', 'industry', 'public', 'other'})
                    self.assertEqual(r['lat'], round(r['lat'], 3))
                    self.assertEqual(r['lon'], round(r['lon'], 3))
                else:
                    end = date.fromisoformat(r['end'])
                    self.assertGreaterEqual(end, max(self.day, date.fromisoformat(r['start'])))
                    self.assertIn(r['walk'], (0, 1, 2))
                    self.assertIn(r['bike'], (0, 1, 2))
                    self.assertIn(r['reason'], {'work', 'move', 'water', 'upkeep', 'street',
                                                'utility', 'sidewalk', 'other'})

    def test_sanitization(self):
        self.assertEqual(data.street('  1234  rue Example'), 'rue Example')
        self.assertEqual(data.street('1234  22e Avenue'), '22e Avenue')
        self.assertEqual(data.street('1234  rue Example, local 501'), '')
        self.assertEqual(data.street_name('123, rue Example'), '')
        self.assertEqual(data.street_name('autoroute 520'), 'autoroute 520')
        for value in ('<span>', 'contact@example.test', '514-555-0100'):
            with self.assertRaises(ValueError):
                data.text(value)
        for link in ('http://montreal.ca/alertes/test', 'https://fake.montreal.ca/alertes/x',
                     'https://montreal.ca@invalid.test/alertes/x', 'https://montreal.ca/alertes/../x',
                     'https://montreal.ca/alertes/x?input=private', 'javascript:alert(1)'):
            with self.assertRaises(ValueError):
                data.notice_link(link)

    def test_failure_and_recovery(self):
        with TemporaryDirectory() as folder:
            folder = Path(folder)
            snapshots = {'history.json': self.history, 'now.json': self.current}
            with patch('sys.stdout', new=io.StringIO()):
                data.save(snapshots, folder)
            before = {name: (folder / name).read_bytes() for name in snapshots}
            for name, original in before.items():
                self.assertEqual(original, (data.ROOT / name).read_bytes())
            with patch('sys.argv', ['data.py', '--output', str(folder)]), \
                 patch.object(data, 'build_opener') as opener, patch.object(data.time, 'sleep'):
                opener.return_value.open.side_effect = URLError('offline')
                with self.assertRaises(URLError):
                    data.main()
                self.assertEqual(opener.return_value.open.call_count, 3)
            with patch('sys.argv', ['data.py', '--output', str(folder)]), \
                 patch.object(data, 'download', return_value=({'permits': folder / 'empty.csv'}, {})):
                (folder / 'empty.csv').write_text('date_emission\n', encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'Incomplete permit records'):
                    data.main()
            # A newer history file must not be saved if current data fails validation.
            bad = {'history.json': {**self.history, 'latest': '2099-01-01'},
                   'now.json': {**self.current, 'latest': '1989-01-01'}}
            with patch('sys.stdout', new=io.StringIO()), self.assertRaisesRegex(ValueError, 'regressed'):
                data.save(bad, folder)
            for name, original in before.items():
                self.assertEqual((folder / name).read_bytes(), original)
            with patch('sys.stdout', new=io.StringIO()):
                data.save(snapshots, folder)
            for name, original in before.items():
                self.assertEqual((folder / name).read_bytes(), original)


if __name__ == '__main__':
    unittest.main()
