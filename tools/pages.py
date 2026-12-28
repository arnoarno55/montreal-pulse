"""Build crawlable Pulse pages from the two localized app shells. No data or visitor state in paths."""
from html import escape
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1] / 'public' / 'montreal-pulse'
BASE = 'https://arnaudjoakim.com'
SLUGS = (('', ''), ('time-machine', 'voyage-dans-le-temps'),
         ('guess-montreal', 'devinez-le-lieu'), ('waste-collection', 'collectes'),
         ('free-events', 'sorties-gratuites'))
NAMES = (('My Montréal', 'Mon Montréal'), ('Time Machine', 'Voyage dans le temps'),
         ('Guess Montréal', 'Devinez le lieu'), ('Waste pickup', 'Collectes'),
         ('Free events', 'Sorties gratuites'))
ICONS = ('M3 5l6-2 6 2 6-2v16l-6 2-6-2-6 2z M9 3v16m6-14v16',
         'M3 4v6h6 M3 10a9 9 0 1 1 2 8 M12 7v5l3 2',
         'M8 6h8q4 0 5 6l1 5q0 5-5 1l-2-2H9l-2 2q-5 4-5-1l1-5q1-6 5-6z M6 11h4m-2-2v4m7-2h.1m2.5-2h.1')

# Search title, description, headline, introduction, guide and practical example.
COPY = (
    (
        ('Roadwork, building permits and city notices',
         'Search a Montréal address to map roadwork, recent building permits and city notices. Save a neighbourhood and see what changed since your last visit.',
         'Montréal <span>Pulse</span>', 'Find out what’s changing on your street.',
         'Explore Montréal by street or borough',
         'Try “4000 Saint-Denis” and choose a radius. Combine permits, roadwork and notices or choose None for a clear map. Notices can cover the whole borough.',
         'Save a place in this browser to compare updates on your next visit. Open “Near you this week” for pickup days and free activities.'),
        ('Travaux, permis de construction et avis',
         'Recherchez une adresse à Montréal pour voir les travaux, les permis récents et les avis de la Ville. Enregistrez un lieu pour repérer les nouveautés.',
         'Montréal <span>Pulse</span>', 'Découvrez ce qui change dans votre rue.',
         'Explorez Montréal par rue ou par arrondissement',
         'Essayez « 4000 Saint-Denis » et choisissez un rayon. Combinez les permis, les travaux et les avis ou choisissez « Rien » pour voir le fond de carte seul. Les avis peuvent concerner tout l’arrondissement.',
         'Enregistrez un lieu dans ce navigateur pour repérer les nouveautés à votre prochaine visite. Ouvrez « Cette semaine près de vous » pour consulter les jours de collecte et les sorties gratuites.')
    ),
    (
        ('Time Machine · Building permits since 1990',
         'Compare Montréal building permits by year, borough and type. Play the historical map from 1990 onward to see where construction and renovations were authorized.',
         'Time <span>Machine</span>', 'Explore Montréal’s building permits since 1990.',
         'How has construction changed in your borough?',
         'Choose a borough and move the year slider. Select a permit type to isolate construction, alterations, demolition or authorizations. Press Play to follow the changes on the map.',
         'Try comparing 2015 and 2025 in Verdun. Larger circles indicate more mapped permits. Totals include permits without coordinates. Coverage varies by borough and the latest year may be incomplete.'),
        ('Voyage dans le temps · Permis depuis 1990',
         'Comparez les permis de construction à Montréal par année, arrondissement et type. Suivez sur la carte les travaux autorisés depuis 1990.',
         'Voyage dans <span>le temps</span>', 'Explorez les permis délivrés à Montréal depuis 1990.',
         'Comment évolue la construction dans votre arrondissement ?',
         'Choisissez un arrondissement et déplacez le curseur pour changer d’année. Filtrez les permis par type ou lancez la lecture pour suivre leur évolution sur la carte.',
         'Essayez de comparer 2015 et 2025 à Verdun. Plus le cercle est grand, plus il y a de permis localisés. Les totaux comprennent aussi les permis sans coordonnées. La couverture varie selon l’arrondissement et la dernière année peut être incomplète.')
    ),
    (
        ('Guess Montréal · Daily map game',
         'Can you find a Montréal landmark from a clue? Place a pin, check your distance and earn up to 5,000 points in this free daily geography game.',
         'Guess <span>Montréal</span>', 'One mystery location. How close can you get?',
         'How to play Guess Montréal',
         'Read the clue and study the small map. Need help? Reveal a nearby street. Tap the large map or move it with the arrow keys and press Enter. Move your pin as often as you like before confirming.',
         'Land within 75 metres for 5,000 points. Share your score without revealing the answer, or play a practice round. The daily challenge changes at midnight in Montréal.'),
        ('Devinez le lieu · Jeu de géographie',
         'Saurez-vous retrouver un lieu de Montréal à partir d’un indice ? Placez un repère sur la carte et gagnez jusqu’à 5 000 points. Un jeu gratuit chaque jour.',
         'Devinez <span>le lieu</span>', 'Un lieu mystère à Montréal. À vous de le retrouver !',
         'Comment jouer à Devinez le lieu ?',
         'Lisez l’indice et observez la petite carte. Besoin d’aide ? Affichez le nom d’une rue voisine. Touchez la grande carte ou déplacez-la avec les flèches puis appuyez sur Entrée. Vous pouvez déplacer votre repère avant de valider.',
         'À 75 mètres ou moins de la cible, vous gagnez 5 000 points. Partagez votre score sans dévoiler la réponse ou entraînez-vous sur un autre lieu. Le défi change à minuit, heure de Montréal.')
    ),
    (
        ('Waste collection schedule by address',
         'Look up usual garbage, recycling and food or organic waste collection days near a Montréal address. Check holiday and building exceptions with the City.',
         'Waste <span>pickup</span>', 'Find your usual collection days in Montréal.',
         'When should I put my bins out?',
         'Enter a street number and name, or select a point near your building. The map matches that point to the City’s garbage, recycling and food or organic waste collection zones.',
         'Collection zones can change across a street. For alternating weeks, apartment buildings, set-out times and holidays, confirm the exact address with Info-collections. The City publishes the zone data monthly.'),
        ('Horaire des collectes par adresse',
         'Consultez les jours de collecte des ordures, du recyclage et des matières organiques à Montréal. Vérifiez les exceptions pour votre immeuble et les jours fériés.',
         'Jours de <span>collecte</span>', 'Retrouvez les jours de collecte à votre adresse à Montréal.',
         'Quand sortir mes bacs ?',
         'Saisissez le numéro et le nom de la rue ou choisissez un point près de votre immeuble. La carte identifie les secteurs de collecte des ordures, du recyclage et des résidus alimentaires ou des matières organiques.',
         'Le secteur peut changer d’un côté de la rue à l’autre. Pour les semaines alternées, les immeubles, les heures de dépôt et les jours fériés, vérifiez votre adresse dans Info-collectes. La Ville publie les secteurs chaque mois.')
    ),
    (
        ('Free events in Montréal this week',
         'Find free events in Montréal over the next seven days. Browse by borough or distance and see which activities need registration or a ticket.',
         'Free <span>events</span>', 'Find free things to do in Montréal over the next seven days.',
         'What can I do for free near me?',
         'Choose a borough or search a street and set a radius. Browse free in-person activities three at a time. If there are no local listings, the suggestions are labelled as outside your area.',
         'Drop-in events do not require registration. Other free activities may need a ticket or advance booking. Date ranges can include days without a session. Open the City’s French listing for times and availability.'),
        ('Sorties gratuites à Montréal cette semaine',
         'Trouvez des activités gratuites à Montréal dans les sept prochains jours. Choisissez un arrondissement ou une adresse et vérifiez les modalités d’inscription.',
         'Sorties <span>gratuites</span>', 'Que faire à Montréal dans les sept prochains jours ?',
         'Quelles activités gratuites près de chez moi ?',
         'Choisissez un arrondissement ou recherchez une rue et indiquez un rayon. Parcourez les activités gratuites sur place, trois par trois. Si aucune ne correspond, les suggestions hors de votre secteur sont signalées.',
         'Certaines activités sont en entrée libre, d’autres nécessitent une inscription ou un billet gratuit. Une période peut inclure des jours sans séance. Consultez la fiche de la Ville pour connaître les horaires et les places disponibles.')
    )
)


def path(mode, fr):
    slug = SLUGS[mode][fr]
    return ('/fr' if fr else '') + '/montreal-pulse/' + (slug + '/' if slug else '')


def filename(mode, fr):
    return ('fr/' if fr else '') + path(mode, fr).split('/montreal-pulse/')[1] + 'index.html'


def mode_link(mode, fr, current, icon=False):
    selected = ' aria-current="page"' if mode == current else ''
    picture = (f'<svg aria-hidden="true" width="21" height="21" viewBox="0 0 24 24" fill="none" '
               f'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
               f'<path d="{ICONS[mode]}"/></svg>') if icon else ''
    return (f'<a href="{path(mode, fr)}" data-tab="{mode}"{selected}>'
            f'{picture}{NAMES[mode][fr]}</a>')


def render(shell, mode, fr):
    title, desc, heading, intro, help_title, steps, example = COPY[mode][fr]
    title = 'Montréal Pulse | ' + title
    url = BASE + path(mode, fr)
    en, french = (BASE + path(mode, lng) for lng in (0, 1))
    head = f"""<title>{title}</title><meta name="description" content="{escape(desc)}">
<link rel="canonical" href="{url}">
<link rel="alternate" hreflang="en-CA" href="{en}">
<link rel="alternate" hreflang="fr-CA" href="{french}">
<link rel="alternate" hreflang="x-default" href="{en}">
<meta name="referrer" content="no-referrer"><meta name="theme-color" content="#0b1833">
<meta property="og:url" content="{url}"><meta property="og:title" content="{title}">
<meta property="og:description" content="{escape(desc)}"><meta property="og:type" content="website">
"""
    schema = {'@context': 'https://schema.org', '@type': 'WebApplication',
              'name': 'Montréal Pulse' if not mode else 'Montréal Pulse · ' + NAMES[mode][fr],
              'url': url, 'description': desc, 'inLanguage': ('en-CA', 'fr-CA')[fr],
              'isAccessibleForFree': True, 'applicationCategory': 'GameApplication' if mode == 2 else 'UtilitiesApplication',
              'operatingSystem': 'Web', 'image': BASE + '/montreal-pulse/share.jpg'}
    if mode:
        schema['isPartOf'] = {'@type': 'WebSite', 'name': 'Montréal Pulse', 'url': BASE + path(0, fr)}
    nav = ''.join(mode_link(i, fr, mode, True) for i in range(3))
    switch = ''
    for i, lang in enumerate(('en', 'fr')):
        current = ' aria-current="page"' if i == fr else ''
        switch += f'<a href="{path(mode, i)}" lang="{lang}"{current}>{lang.upper()}</a>'
    sub = ' · '.join(mode_link(i, fr, mode) for i in (0, 3, 4) if i != mode)
    source = (
        ('https://montreal.ca/entraves-travaux', 'Official roadwork map', 'Carte officielle des travaux'),
        ('https://donnees.montreal.ca/dataset/permis-construction', 'Permit data', 'Données sur les permis'),
        ('/fr/city-quests/' if fr else '/city-quests/', 'City Quests', 'Défis urbains'),
        ('https://montreal.ca/info-collectes' if fr else 'https://montreal.ca/en/info-collections', 'Info-collections', 'Info-collectes'),
        ('https://montreal.ca/calendrier', 'City calendar (French)', 'Calendrier de la Ville'),
    )[mode]
    links = f'<a href="{source[0]}">{source[fr+1]}</a>'
    if not mode:
        links += ' · <a href="https://montreal.ca/avis-et-alertes">' + ('Avis de la Ville' if fr else 'City notices') + '</a>'
        links += ' · ' + ('<a href="/fr/city-quests/">Défis urbains</a>' if fr else '<a href="/city-quests/">City Quests</a>')
    guide = (f'<section class="guide"><h2>{help_title}</h2>\n<p>{steps}</p>\n<p>{example}</p>\n'
             f'<p class="related">{sub}</p>\n{links}</section>')
    hero = '<h1>' + heading
    if not mode:
        hero += re.search(r'<h1>.*?(<svg .*?</svg>)', shell)[1]
    hero += f'<span class="sr"> · {title.split(" | ")[1] if not mode else "Montréal Pulse"}</span></h1>'
    substitutions = [
        (r'<title>.*?(?=<meta property="og:image")', head),
        (r'(?<=<script type="application/ld\+json">).*?(?=</script>)',
         json.dumps(schema, separators=(',', ':'), ensure_ascii=False)),
        (r'<body class="aj-app" id="top"[^>]*>', f'<body class="aj-app" id="top" data-mode="{mode}">'),
        (r'(<nav id="tabs"[^>]*>).*?</nav>', r'\g<1>' + nav + '</nav>'),
        (r'(<nav id="language"[^>]*>).*?</nav>', r'\g<1>' + switch + '</nav>'),
        (r'<h1>.*?</h1>', hero),
        (r'<p id="intro">.*?</p>', f'<p id="intro">{intro}</p>'),
        (r'(<div id="fresh"></div>\s*)<p>.*?</p>', r'\g<1><p>' + desc + '</p>'),
        (r'<section class="guide">.*?</section>', guide),
    ]
    for pattern, replacement in substitutions:
        shell, count = re.subn(pattern, replacement, shell, flags=re.S)
        if count != 1:
            raise ValueError('Unexpected shell markup for ' + pattern)
    return shell


def pages():
    for fr in (0, 1):
        shell = (ROOT / filename(0, fr)).read_text(encoding='utf-8')
        for mode in range(len(SLUGS)):
            yield filename(mode, fr), render(shell, mode, fr)


if __name__ == '__main__':
    for name, html in pages():
        target = ROOT / name
        target.parent.mkdir(exist_ok=True, parents=True)
        target.write_bytes(html.encode())
