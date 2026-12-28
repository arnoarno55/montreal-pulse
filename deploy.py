"""Publish this static site from main using a one-time, payload-bound GitHub OIDC token."""
import base64
import gzip
import hashlib
import json
import os
from pathlib import Path
from datetime import date, datetime, timezone
from runpy import run_path
from zoneinfo import ZoneInfo
from io import BytesIO
import re
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urljoin, urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request

REPO = 'arnoarno55/montreal-pulse'
BASE = 'https://arnaudjoakim.com/'
TARGET = BASE + 'montreal-pulse/'
RECEIVER = BASE + 'aj-publish.php'
HERE = Path(__file__).resolve().parent
ROOT = HERE / 'public' / 'montreal-pulse'
FILES = tuple(json.loads((HERE / 'files.json').read_text(encoding='utf-8')))


class Direct(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def get(url, token=None, body=None):
    headers = {'Cache-Control': 'no-cache', 'User-Agent': 'portfolio-publish/1'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    if body:
        headers['Content-Type'] = 'application/octet-stream'
    request = Request(url, data=body, headers=headers)
    with build_opener(Direct).open(request, timeout=25) as response:
        return response.read(4_000_000)


def encode_bundle(release):
    files = {k: base64.b64encode(v).decode('ascii') for k, v in release.items()}
    body = base64.b64encode(gzip.compress(json.dumps(files).encode(), compresslevel=9, mtime=0))
    if len(body) > 2_500_000 or len(json.dumps(files)) > 6_500_000:
        sys.exit('Release too large')
    return body


APP_FILES = ('pulse.css', 'map.js', 'app.js', 'share.jpg', 'city.json', 'streets.json',
             'history.json', 'now.json', 'fr/index.html', 'index.html')
PAGES = run_path(str(HERE / 'tools' / 'pages.py'))
ROUTES = {PAGES['filename'](mode, fr): mode
          for mode in range(len(PAGES['SLUGS'])) for fr in (0, 1)}
APP_FILES += tuple(name for name in ROUTES if name not in APP_FILES)
DATA_FILES = APP_FILES[4:8]
FRENCH = BASE + 'fr/montreal-pulse/'


def remote_path(name):
    return ('fr/' if name.startswith('fr/') else '') + 'montreal-pulse/' + name.removeprefix('fr/')


def public_url(name):
    return BASE + name.removesuffix('index.html')


def data_file(data):
    # Preserve the receiver's text-only static-file policy and per-file limit.
    target = BytesIO()
    with gzip.GzipFile(fileobj=target, mode='wb', compresslevel=9, mtime=0) as f:
        f.write(data)
    return json.dumps(base64.b64encode(target.getvalue()).decode('ascii')).encode('ascii')


def unpack(data):
    encoded = base64.b64decode(json.loads(data), validate=True)
    with gzip.GzipFile(fileobj=BytesIO(encoded)) as f:
        raw = f.read(3_800_001)
    if len(raw) > 3_800_000:
        sys.exit('Unexpected data file size')
    return json.loads(raw)


def validate_data(data):
    now, history = data['now.json'], data['history.json']
    city, streets = data['city.json'], data['streets.json']
    names = now['boroughs']
    if (len(set(names)) != 19 or history['boroughs'] != names or
            [row[0] for row in city['boroughs']] != names):
        sys.exit('Borough indexes disagree')
    if (len(streets['segments']) < 30000 or len(streets['names']) < 2500
            or len(city['land']) < 30 or len(city['parks']) < 1000):
        sys.exit('Map data incomplete')
    if (now['latest'] != history['latest'] or len(now['permits']) < 500
            or len(now['roads']) < 10 or not isinstance(now['alerts'], list)):
        sys.exit('Snapshot incomplete or inconsistent')
    years = [y['year'] for y in history['years']]
    if years != list(range(1990, date.fromisoformat(now['latest']).year + 1)):
        sys.exit('Incomplete history')
    for row in now['alerts']:
        if (row['url'] != 'https://montreal.ca/avis-et-alertes' and
                not row['url'].startswith('https://montreal.ca/alertes/')):
            sys.exit('Unexpected city link')
    validate_week(now)


def validate_week(now):
    today = date.fromisoformat(now['asOf'])
    for feed, module in [('collections', 'collection.py'), ('events', 'events.py')]:
        validate = run_path(str(HERE / 'tools' / module))['validate']
        validate(now[feed], today)


def check_dates(now, today, prior=None):
    day = date.fromisoformat(now['asOf'])
    if not 0 <= (today - day).days <= 1:
        sys.exit('Stale build. Refresh data before deploying.')
    if not 0 <= (day - date.fromisoformat(now['latest'])).days <= 30:
        sys.exit('Stale permit history')
    for tag, max_days in dict(permits=21, roads=4, impacts=4, alerts=4, collections=45, events=4).items():
        nested = tag in ('collections', 'events')
        timestamp = now[tag]['updated'] if nested else now['updated'][tag]
        source_day = datetime.strptime(timestamp, '%Y-%m-%dT%H:%M:%SZ').replace(
            tzinfo=timezone.utc).astimezone(ZoneInfo('America/Toronto')).date()
        if not 0 <= (day - source_day).days <= max_days:
            sys.exit('Stale ' + tag)
        if prior and timestamp < (prior.get(tag, {}).get('updated', '') if nested else prior['updated'][tag]):
            sys.exit('Source date went backwards')
    if prior and (now['latest'] < prior['latest'] or now['asOf'] < prior['asOf']):
        sys.exit('Snapshot date went backwards')


def preflight(release, sha):
    try:
        prior = unpack(get(TARGET + 'now.json?before=' + sha + '-' + str(time.time_ns())))
    except HTTPError as exc:
        if exc.code != 404 or os.environ.get('GITHUB_EVENT_NAME') != 'push':
            raise
        prior = None  # Initial push into the empty, explicitly registered folder.
    today = datetime.now(ZoneInfo('America/Toronto')).date()
    check_dates(unpack(release[remote_path('now.json')]), today, prior)


def validate_page(html, name):
    url = public_url(remote_path(name))
    en, french = [BASE.rstrip('/') + PAGES['path'](ROUTES[name], fr) for fr in (0, 1)]
    lang = "fr-CA" if name.startswith("fr/") else "en-CA"
    required = [
        '<html lang="' + lang + '"', '<title>Montréal Pulse', '<meta name="description"',
        '<link rel="canonical" href="' + url + '"',
        '<link rel="alternate" hreflang="fr-CA" href="' + french + '"',
        '<link rel="alternate" hreflang="en-CA" href="' + en + '"',
        '<link rel="alternate" hreflang="x-default" href="' + en + '"',
        'data-mode="' + str(ROUTES[name]) + '"',
        'G-ED4JSV6HV7', 'id="aj-end"', 'id="language"', '<h1',
        '/brand/brand.css', '/brand/site.css', '/montreal-pulse/share.jpg',
        '/montreal-pulse/app.js', 'application/ld+json', '/montreal-pulse/map.js', '/montreal-pulse/pulse.css'
    ]
    for marker in required:
        if marker not in html:
            sys.exit('Missing ' + marker + ' on ' + name)
    if html.count('GTM-WFVJDPRF') != 1 or re.search(r'<meta\b[^>]*\bnoindex\b', html, re.I):
        sys.exit('Check indexing and analytics on ' + name)
    for value in re.findall(r'\b(?:src|href)=["\']([^"\']+)["\']', html, re.I):
        ref = urlsplit(urljoin(url, value))
        if ref.hostname == urlsplit(BASE).hostname and ref.path.startswith(('/montreal-pulse/', '/fr/montreal-pulse/')):
            path = ref.path.lstrip('/')
            if not path or path.endswith('/'):
                path += 'index.html'
            if path not in FILES:
                sys.exit('Unlisted file ' + path)
    for attrs, script in re.findall(r'<script\b([^>]*)>(.*?)</script>', html, re.I | re.S):
        if script.strip() and 'json' not in attrs.lower():
            subprocess.run(['node', '--check'], input=script.encode(), check=True)


def pack():
    if FILES != tuple(map(remote_path, APP_FILES)):
        sys.exit('Unexpected filename or order in files.json')
    if ROOT.is_symlink() or not ROOT.is_dir():
        sys.exit('Missing site directory')
    entries = list(ROOT.rglob('*'))
    directories = {Path(f).parent.as_posix() for f in APP_FILES if '/' in f}
    if any(p.is_symlink() for p in entries) or set(p.relative_to(ROOT).as_posix() for p in entries) != {*APP_FILES, *directories}:
        sys.exit('Unexpected release contents')
    for name, expected in PAGES['pages']():
        if (ROOT / name).read_bytes() != expected.encode():
            sys.exit('Rebuild localized pages with tools/pages.py before release: ' + name)
    release, snapshots = {}, {}
    for name in APP_FILES:
        p = ROOT / name
        if not p.is_file() or not 0 < p.stat().st_size <= 3_800_000:
            sys.exit('Invalid static file ' + name)
        data = p.read_bytes()
        if b'<?' in data:
            sys.exit('Static content rejected by receiver: ' + name)
        if name == 'share.jpg':
            if not data.startswith(bytes.fromhex('ffd8')) or not data.endswith(bytes.fromhex('ffd9')):
                sys.exit('Invalid share image')
        else:
            text = data.decode('utf-8')
            if not text.strip() or re.search(
                r'chatgpt\.com/space/|drive\.google\.com/|-----BEGIN .*PRIVATE KEY-----'
                r'|(?:sk-(?:proj-)?[A-Za-z0-9_-]{20,})|(?:[A-Z]:[\\/]+Users[\\/]+)'
                r'|127\.0\.0\.1|localhost:\d+|(?:chrome|file)://', text, re.I
            ):
                sys.exit('Check content of ' + name)
            if name.endswith('.js'):
                subprocess.run(['node', '--check'], input=data, check=True)
            if name in DATA_FILES:
                snapshots[name] = json.loads(text)
                data = data_file(data)
            if name.endswith('index.html'):
                validate_page(text, name)
        if len(data) > 1_500_000:
            sys.exit('Deployment file too large: ' + name)
        release[remote_path(name)] = data
    validate_data(snapshots)
    body = encode_bundle(release)
    print('Validated', len(release), 'files,', len(body), 'encoded bytes')
    return release


def verify_live(release, tag):
    # Proxy entries can expire at different times. Retry only pending paths,
    # sharing one deadline, and require identical origin and normal reads.
    pending = {public_url(name): value for name, value in release.items()}
    deadline = time.monotonic() + 330
    attempt = 0
    while pending:
        for url, expected in list(pending.items()):
            if time.monotonic() >= deadline:
                sys.exit('Live verification failed for ' + ', '.join(pending))
            try:
                if get(url + '?release=' + tag + '-' + str(attempt)) == expected and get(url) == expected:
                    print('Verified', url, hashlib.sha256(expected).hexdigest(), flush=True)
                    del pending[url]
            except (URLError, TimeoutError, ConnectionError):
                pass
        if pending:
            attempt += 1
            print('Waiting for matching HTTPS responses:', ', '.join(pending), flush=True)
            time.sleep(min(30, 5 * attempt))


def publish(release):
    env = os.environ
    if (env['GITHUB_REPOSITORY'] != REPO or env['GITHUB_REF'] != 'refs/heads/main'
            or env['GITHUB_REPOSITORY_ID'] != '1514472774'):
        sys.exit('Not the production branch')
    sha = env['GITHUB_SHA']
    head = json.loads(get('https://api.github.com/repos/' + REPO + '/commits/main', env['GH_TOKEN']))
    if head['sha'] != sha:
        sys.exit('Superseded commit. Run this workflow on the latest main instead.')
    preflight(release, sha)
    body = encode_bundle(release)
    audience = RECEIVER + '/' + hashlib.sha256(body).hexdigest()
    url = env['ACTIONS_ID_TOKEN_REQUEST_URL'] + '&audience=' + quote(audience, safe='')
    jwt = json.loads(get(url, env['ACTIONS_ID_TOKEN_REQUEST_TOKEN']))['value']
    print('::add-mask::' + jwt, flush=True)
    try:
        receipt = json.loads(get(RECEIVER, body=jwt.encode('ascii') + b'\n' + body))
    except HTTPError as e:
        reason = e.read(96)
        if re.fullmatch(rb'aj: [a-z -]+', reason):
            print(reason.decode())
        sys.exit('InMotion returned HTTP ' + str(e.code))
    if receipt.get('deployed') != sha:
        sys.exit('Missing deployment confirmation')
    print('InMotion accepted', sha, 'and updated', receipt['updated'], 'file(s)')
    verify_live(release, sha + '-' + env['GITHUB_RUN_ID'] + '-' + env['GITHUB_RUN_ATTEMPT'])
    with open(env['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as out:
        print('Verified [' + TARGET + '](' + TARGET + ') against ' + sha + ' for all ' + str(len(release)) + ' files.', file=out)


if __name__ == '__main__':
    if sys.argv[1:] == ['check']:
        pack()
    elif sys.argv[1:] == ['stage']:
        release = pack()
        digest = hashlib.sha256(encode_bundle(release)).hexdigest()
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='ascii') as out:
            print('digest=' + digest, file=out)
    elif sys.argv[1:] == ['publish']:
        release = pack()
        if hashlib.sha256(encode_bundle(release)).hexdigest() != os.environ['VALIDATED_SHA256']:
            sys.exit('Different release from the validation job')
        publish(release)
    else:
        sys.exit('Usage: python3 -I deploy.py check | stage | publish')
