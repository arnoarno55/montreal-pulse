"""Offline coverage for the Montréal Pulse public events feed."""
import csv
from datetime import date
import importlib.util
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest


spec = importlib.util.spec_from_file_location('events', Path(__file__).with_name('events.py'))
events = importlib.util.module_from_spec(spec)
spec.loader.exec_module(events)
BOROUGHS = [row[0] for row in json.loads(events.CITY.read_bytes())['boroughs']]
DAY = date(2026, 12, 27)
ROW = dict(titre='Concert  en plein air', description='Détails non publiés',
           url_fiche='https://montreal.ca/evenements/concert-1234',
           date_debut='2026-12-27', date_fin='2026-12-27', emplacement="À l'extérieur",
           inscription='Entrée libre', cout='Gratuit', arrondissement='Ville-Marie',
           lat='45.508811', long='-73.554567', adresse_principale='123 rue Exemple')


class Events(unittest.TestCase):
    def build(self, *rows, resource=None, licence='http://creativecommons.org/licenses/by/4.0/'):
        buffer = io.StringIO(newline='')
        writer = csv.DictWriter(buffer, ROW.keys())
        writer.writeheader()
        writer.writerows(dict(ROW, **row) for row in rows)
        payload = buffer.getvalue().encode('utf-8-sig')
        item = dict(id=events.RESOURCE, url=events.DOWNLOAD, format='CSV', size=len(payload),
                    last_modified='2026-12-28T00:02:25.362873')
        item.update(resource or {})
        catalog = dict(result=dict(name=events.NAME, license_url=licence, resources=[item]))
        files = {events.CATALOG: json.dumps(catalog).encode(), events.DOWNLOAD: payload}

        def fetch(url, target, expected):
            body = files.pop(url)
            self.assertLessEqual(len(body), expected)
            target.write_bytes(body)

        with TemporaryDirectory() as tmp:
            result = events.build(Path(tmp), DAY, fetch, BOROUGHS)
            self.assertFalse(files)
            return result

    def test_toronto_dates_and_minimal_public_fields(self):
        data = self.build({})
        self.assertEqual(data, dict(
            updated='2026-12-28T00:02:25Z', through='2027-01-03',
            items=[dict(title='Concert en plein air', start='2026-12-27', end='2026-12-27',
                        b=17, lat=45.5088, lon=-73.5546, registration='open', url=ROW['url_fiche'])]))
        stamp = self.build({}, resource={'last_modified': '2026-12-27T19:02:25-05:00'})
        self.assertEqual(data, stamp)

    def test_overlap_overnight_buffer_and_filtering(self):
        data = self.build(
            dict(date_debut='2026-10-12', date_fin='2026-12-27', inscription='Sur inscription'),
            dict(date_debut='2027-01-03', date_fin='2027-01-03', inscription='Avec billet'),
            dict(date_debut='2027-01-04', date_fin='2027-01-04'),
            dict(date_debut='2026-12-26', date_fin='2026-12-26'),
            dict(cout='Payant'), dict(cout=''), dict(emplacement='En ligne'),
            dict(lat=''), dict(long='nan'), dict(lat='-73.51', long='45.51'))
        self.assertEqual([(r['start'], r['registration']) for r in data['items']],
                         [('2026-10-12', 'register'), ('2027-01-03', 'ticket')])

    def test_boroughs_and_missing_area(self):
        data = self.build(dict(arrondissement='Ville de Montréal', emplacement='En salle'),
                          dict(arrondissement='Ville de Montréal', lat='45.39', long='-73.45'),
                          dict(arrondissement="L'Île-Bizard–Sainte-Geneviève", lat='45.49', long='-73.9'))
        self.assertEqual(sorted(r['b'] for r in data['items']), [3, 17])

    def test_duplicates_preserve_distinct_dates_and_venues(self):
        duplicate = dict(titre='CONCERT en plein air', url_fiche='https://montreal.ca/evenements/concert-1337')
        tomorrow = dict(date_debut='2026-12-28', date_fin='2026-12-28')
        elsewhere = dict(long='-73.56')
        data = self.build(duplicate, {}, {}, tomorrow, elsewhere)
        self.assertEqual(len(data['items']), 3)
        self.assertTrue(all(r['url'] == ROW['url_fiche'] for r in data['items']))
        self.assertEqual(data, self.build({}, duplicate, tomorrow, elsewhere))

    def test_unavailable_private_and_unsafe_text(self):
        rows = [dict(titre=title) for title in (
            'Annulé – Concert', 'Reportée', 'Festival complet', 'Atelier sold out',
            'Séance au 123, rue Exemple', 'Appeler au 514-555-0123', '<b>Concert</b>')]
        data = self.build(*rows, dict(description='Billets épuisés'), dict(inscription='Complet'),
                          dict(url_fiche='https://montreal.ca/evenements/123-rue-exemple-71234'))
        self.assertEqual(data['items'], [])

    def test_quiet_period_vs_broken_feed(self):
        self.assertEqual(self.build(dict(date_fin='2026-12-21', date_debut='2026-12-21'))['items'], [])
        with self.assertRaises(ValueError):
            self.build()
        with self.assertRaises(ValueError):
            self.build({}, licence='https://example.org/')
        for change in (dict(id='another-feed'), dict(url='https://example.org/'), dict(size=12345),
                       dict(last_modified='2026-12-28T05:00:00Z'),
                       dict(last_modified='2026-12-23T04:59:59Z')):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.build({}, resource=change)
        for change in (dict(date_fin='2026-12-26'), dict(date_debut='bad'),
                       dict(inscription='Unknown'), dict(url_fiche='https://example.org/')):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.build(change)

    def test_deployment_validation(self):
        data = self.build({})
        item = data['items'][0]
        for change in (dict(items=[item, item]), dict(through='2027-01-04'), dict(updated=''),
                       dict(items=None), dict(extra='unexpected')):
            with self.subTest(change=change), self.assertRaises(ValueError):
                events.validate(dict(data, **change), DAY)
        for change in (dict(url='https://montreal.ca.example.org/evenements/fake-123'),
                       dict(url=ROW['url_fiche'] + '?q=123'), dict(title='<script>'),
                       dict(start='20261227'), dict(end='2026-12-26'), dict(b=True), dict(b=19),
                       dict(lat=float('nan')), dict(registration='paid'), dict(address='unexpected')):
            with self.subTest(change=change), self.assertRaises(ValueError):
                events.validate(dict(data, items=[dict(item, **change)]), DAY)


if __name__ == '__main__':
    unittest.main()
