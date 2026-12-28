"""Exercise packaging and deployment safeguards without making network requests."""
import base64
from datetime import date, timedelta
import gzip
from importlib.util import module_from_spec, spec_from_file_location
import json
import re
from tempfile import TemporaryDirectory
from pathlib import Path
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
spec = spec_from_file_location("deploy", HERE / "deploy.py")
deploy = module_from_spec(spec)
spec.loader.exec_module(deploy)


class ReleaseChecks(unittest.TestCase):
    def test_envelope_order_and_content(self):
        release = deploy.pack()
        bundle = json.loads(gzip.decompress(base64.b64decode(deploy.encode_bundle(release))))
        self.assertEqual(tuple(bundle), deploy.FILES)
        self.assertEqual({k: base64.b64decode(v) for k, v in bundle.items()}, release)

        for name in deploy.DATA_FILES:
            raw = (deploy.ROOT / name).read_bytes()
            self.assertEqual(deploy.unpack(release[deploy.remote_path(name)]), json.loads(raw))
            self.assertLessEqual(len(release[deploy.remote_path(name)]), 1_500_000)

    def test_public_urls(self):
        self.assertEqual(deploy.public_url(deploy.remote_path('index.html')), 'https://arnaudjoakim.com/montreal-pulse/')
        self.assertEqual(deploy.public_url(deploy.remote_path('fr/index.html')), 'https://arnaudjoakim.com/fr/montreal-pulse/')
        self.assertEqual(deploy.public_url(deploy.remote_path('now.json')), deploy.TARGET + 'now.json')

    def test_direct_feature_pages(self):
        routes = (
            ('', ''), ('time-machine/', 'voyage-dans-le-temps/'),
            ('guess-montreal/', 'devinez-le-lieu/'), ('waste-collection/', 'collectes/'),
            ('free-events/', 'sorties-gratuites/'),
        )
        paths = [(f'/montreal-pulse/{en}', f'/fr/montreal-pulse/{fr}') for en, fr in routes]
        titles, descriptions, headings = set(), set(), set()
        self.assertEqual(len(deploy.ROUTES), 10)
        self.assertEqual(len(deploy.FILES), 18)
        for mode, pair in enumerate(paths):
            for fr, path in enumerate(pair):
                url = deploy.BASE.rstrip('/') + path
                file = path.replace('/montreal-pulse/', '/').lstrip('/') + 'index.html'
                self.assertEqual(deploy.ROUTES[file], mode)
                self.assertEqual(deploy.public_url(deploy.remote_path(file)), url)
                html = (deploy.ROOT / file).read_text(encoding='utf-8')
                self.assertEqual(html.count(f'<link rel="canonical" href="{url}">'), 1)
                self.assertIn(f'<meta property="og:url" content="{url}">', html)
                self.assertIn(f'data-mode="{mode}"', html)
                self.assertIn('<section class="guide"><h2>', html)
                for lang, target in zip(('en', 'fr'), pair):
                    self.assertIn(f'<a href="{target}" lang="{lang}"', html)
                    self.assertIn(f'hreflang="{lang}-CA" href="{deploy.BASE.rstrip("/")}{target}"', html)
                for i, target in enumerate(paths):
                    if i != mode or i < 3:
                        self.assertIn(f'<a href="{target[fr]}" data-tab="{i}"', html)
                data = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', html)[1])
                self.assertEqual(data['url'], url)
                self.assertEqual(data['inLanguage'], ('en-CA', 'fr-CA')[fr])
                self.assertIn(f'<meta name="description" content="{data["description"]}">', html)
                titles.add(re.search(r'<title>([^<]+)</title>', html)[1])
                descriptions.add(data['description'])
                headings.add(re.search(r'<h1>(.*?)</h1>', html)[1])
        self.assertEqual([len(s) for s in (titles, descriptions, headings)], [10, 10, 10])

    def test_stale_or_missing_route(self):
        with TemporaryDirectory() as tmp, patch.object(deploy, 'ROOT', Path(tmp)):
            for name in deploy.APP_FILES:
                file = Path(tmp) / name
                file.parent.mkdir(exist_ok=True, parents=True)
                file.touch()
            with self.assertRaisesRegex(SystemExit, 'Rebuild localized pages'):
                deploy.pack()
            (Path(tmp) / 'fr/collectes/index.html').unlink()
            with self.assertRaisesRegex(SystemExit, 'Unexpected release contents'):
                deploy.pack()
            (Path(tmp) / 'unapproved.html').touch()
            with self.assertRaisesRegex(SystemExit, 'Unexpected release contents'):
                deploy.pack()

    def test_localized_home_links(self):
        for file in deploy.ROUTES:
            home = '/fr/' if file.startswith('fr/') else '/'
            html = (deploy.ROOT / file).read_text(encoding='utf-8')
            self.assertIn(f'class="aj-sign" href="{home}"', html)
            for target, section in [('home', ''), ('tools', '#tools'), ('profile', '#profile')]:
                self.assertIn(f'href="{home}{section}" data-foot="{target}"', html)

    def test_map_index(self):
        streets = json.loads((deploy.ROOT / 'streets.json').read_bytes())
        city = json.loads((deploy.ROOT / 'city.json').read_bytes())
        for name, borough, left, left_end, right, right_end, major, *xy in streets['segments']:
            self.assertIn(name, range(len(streets['names'])))
            self.assertIn(borough, range(len(city['boroughs'])))
            self.assertTrue(0 <= left <= left_end and 0 <= right <= right_end)
            self.assertIn(major, (0, 1))
            self.assertTrue(len(xy) >= 4 and len(xy) % 2 == 0)
            self.assertTrue(all(type(v) is int for v in xy))
        for name, x, y, shapes in city['boroughs']:
            self.assertTrue(name and 0 < x < 56000 and 39000 < y < 74000)
            self.assertTrue(shapes and all(p[:2] == p[-2:] for p in shapes))

    def test_initial_push_only(self):
        release = {deploy.remote_path('now.json'): deploy.data_file((deploy.ROOT / 'now.json').read_bytes())}
        for event, code in (('workflow_dispatch', 404), ('push', 503), ('push', 404)):
            failure = deploy.HTTPError(deploy.TARGET, code, 'simulated', {}, None)
            with patch.dict(deploy.os.environ, {'GITHUB_EVENT_NAME': event}), \
                 patch.object(deploy, 'get', side_effect=failure), patch.object(deploy, 'check_dates') as dates:
                if event == 'push' and code == 404:
                    deploy.preflight(release, 'new')
                    dates.assert_called_once()
                    self.assertIsNone(dates.call_args.args[2])
                else:
                    with self.assertRaises(deploy.HTTPError):
                        deploy.preflight(release, 'new')
                    dates.assert_not_called()

    def test_snapshot_protection(self):
        now = json.loads((deploy.ROOT / 'now.json').read_bytes())
        today = date.fromisoformat(now['asOf'])
        deploy.check_dates(now, today, now)
        with self.assertRaises(SystemExit):
            deploy.check_dates(now, today + timedelta(days=2))
        with self.assertRaises(SystemExit):
            deploy.check_dates(now, today, {**now, 'latest': '2099-01-01'})
        with self.assertRaises(SystemExit):
            deploy.check_dates({**now, 'updated': {**now['updated'], 'roads': '1991-01-01T00:00:00Z'}}, today)
        with self.assertRaises(SystemExit):
            deploy.check_dates(now, today, {**now, 'updated': {**now['updated'], 'roads': '2099-12-25T00:00:00Z'}})

    def test_wrong_order(self):
        with patch.object(deploy, "FILES", deploy.FILES[::-1]), self.assertRaises(SystemExit):
            deploy.pack()

    def test_neighbourhood_sources(self):
        now = json.loads((deploy.ROOT / 'now.json').read_bytes())
        day = date.fromisoformat(now['asOf'])
        v1 = {k: v for k, v in now.items() if k not in ('collections', 'events')}
        deploy.check_dates(now, day, v1)
        for feed in ('collections', 'events'):
            for stamp in ('1991-01-01T00:00:00Z', '2099-01-01T00:00:00Z'):
                with self.assertRaises(SystemExit):
                    deploy.check_dates({**now, feed: {**now[feed], 'updated': stamp}}, day)
            with self.assertRaises(SystemExit):
                deploy.check_dates(now, day, {**now, feed: {'updated': '2099-01-01T00:00:00Z'}})
        with self.assertRaises(ValueError):
            deploy.validate_week({**now, 'events': {**now['events'], 'through': now['asOf']}})
        with self.assertRaises(ValueError):
            deploy.validate_week({**now, 'collections': {**now['collections'], 'zones': []}})

    def test_verify_live_retries_only_stale_paths(self):
        release = {'one': b'a', 'two': b'b'}
        with patch.object(deploy, 'get', side_effect=[b'a', b'old', b'b', b'b', b'a', b'a']) as get, \
             patch.object(deploy.time, 'sleep') as sleep:
            deploy.verify_live(release, 'test')
            self.assertEqual([c.args[0] for c in get.call_args_list][-2:],
                             [deploy.BASE + 'one?release=test-1', deploy.BASE + 'one'])
            sleep.assert_called_once()
        with patch.object(deploy.time, 'monotonic', side_effect=[0, 0, 331]), \
             patch.object(deploy, 'get', return_value=b'bad'), self.assertRaises(SystemExit):
            deploy.verify_live(release, 'test')

    def test_invalid_pages(self):
        for name in deploy.ROUTES:
            html = (deploy.ROOT / name).read_text(encoding='utf-8')
            for match, replacement in (
                    ('aj-end', 'incorrect'), ('GTM-WFVJDPRF', 'GTM-WFVJDPRF GTM-WFVJDPRF'),
                    ('rel="canonical"', 'rel="incorrect"'), ('map.js', 'unknown.js'),
                    ('<meta name="description"', '<meta name="missing"'),
                    ('</head>', '<meta name="robots" content="noindex"></head>')):
                with self.subTest(match=match, name=name), self.assertRaises(SystemExit):
                    deploy.validate_page(html.replace(match, replacement), name)

    def test_publish_guard(self):
        env = {'GITHUB_REPOSITORY': deploy.REPO, 'GITHUB_REF': 'refs/heads/main',
               'GITHUB_REPOSITORY_ID': '1514472774', 'GITHUB_SHA': 'new', 'GH_TOKEN': 'mock'}
        for key in ('GITHUB_REPOSITORY', 'GITHUB_REF', 'GITHUB_REPOSITORY_ID'):
            with patch.dict(deploy.os.environ, {**env, key: 'other'}), patch.object(deploy, 'get') as get:
                with self.assertRaises(SystemExit):
                    deploy.publish({})
                get.assert_not_called()
        with patch.dict(deploy.os.environ, env), patch.object(deploy, 'get', return_value=b'{"sha":"other"}') as get:
            with self.assertRaises(SystemExit):
                deploy.publish({})
            get.assert_called_once()


if __name__ == '__main__':
    unittest.main()
