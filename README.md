# Montréal Pulse

Explore streets, permit activity and a daily location challenge in [English](https://arnaudjoakim.com/montreal-pulse/) or [French](https://arnaudjoakim.com/fr/montreal-pulse/). Type **4000 Saint-Denis**, choose the street, then select permits, roadwork or notices. Use the bookmark to compare new entries on a future visit. Address interpolation is approximate. Places, history and game results stay on the device.

## Direct links

| Task | English | Français |
| --- | --- | --- |
| Neighbourhood map | [My Montréal](https://arnaudjoakim.com/montreal-pulse/) | [Mon Montréal](https://arnaudjoakim.com/fr/montreal-pulse/) |
| Permit history | [Time Machine](https://arnaudjoakim.com/montreal-pulse/time-machine/) | [Voyage dans le temps](https://arnaudjoakim.com/fr/montreal-pulse/voyage-dans-le-temps/) |
| Daily map game | [Guess Montréal](https://arnaudjoakim.com/montreal-pulse/guess-montreal/) | [Devinez le lieu](https://arnaudjoakim.com/fr/montreal-pulse/devinez-le-lieu/) |
| Collection days | [Waste pickup](https://arnaudjoakim.com/montreal-pulse/waste-collection/) | [Collectes](https://arnaudjoakim.com/fr/montreal-pulse/collectes/) |
| Seven-day calendar | [Free events](https://arnaudjoakim.com/montreal-pulse/free-events/) | [Sorties gratuites](https://arnaudjoakim.com/fr/montreal-pulse/sorties-gratuites/) |

The first three tasks are always in the header. Open the other two from the weekly summary or the guide. The events map has a drop-in filter. Share a game result to send the localized game link. The summary belongs to the current map selection. Layer combinations, radius, slider position, quiz rounds and saved places stay off public URLs. Session storage restores the tab’s progress on navigation and language changes where available.

## Near you this week

Open the calendar below the area selector. Search an address or choose a point for estimated collection days, the nearest street impact scheduled this week and free events within your radius. The overview and boroughs show activities without claiming a local pickup day. The summary remains available with every map layer turned off. A saved location compares new permit, roadwork and notice records for the same radius on the next visit.

Browse three free events at a time. The calendar covers today and six more Toronto dates. Dated options normally appear before ongoing listings. From 6 pm, listings ending today move down the list. An empty area can show three clearly labelled alternatives. Distances are straight-line estimates. The browser matches records locally without sending a location to the City.

## Map layers

Start in My Montréal with Roadwork selected. Use the check marks to combine Permits, Roadwork and Notices, or use All and None. None clears the results and leaves the street map, search location and radius available. The selection stays in this browser tab through reloads, mode changes and language switches. Clear saved data also resets the layer choice.

The result list alternates selected categories, keeping distance order for nearby permits and street impacts. Notices apply across the borough. Unlocated notices appear only in the list. A multicolour ring identifies the categories in a mixed cluster. The number counts mapped records in that cluster. The category totals cover the selected area, even if you pan away.

## Data

[Ville de Montréal open data](https://donnees.montreal.ca/), adapted under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Resource IDs are in tools/data.py, tools/collection.py, tools/events.py and tools/geo.py. The city does not endorse this project.

- [Collection zones](https://donnees.montreal.ca/dataset/info-collectes). Monthly source, checked daily. Garbage, recycling, food scraps and organic waste use separate polygons. The build simplifies the boundaries and extracts regular weekdays when both language versions agree. Near a boundary (20 m), or where building, alternate week or holiday rules apply, confirm the address and set-out instructions in [Info-collections](https://montreal.ca/en/info-collections). A routine weekday cannot guarantee a particular date.
- [Public events](https://donnees.montreal.ca/dataset/evenements-publics). Daily source. Includes free, located, in-person listings with French official titles and admission requirements. The feed provides date ranges and an extra day for midnight rollover. Verify session times, exceptions and availability with the organizer.

- [Permits](https://donnees.montreal.ca/dataset/permis-construction). Weekly source. Includes authorizations. An issue date does not establish work or completion. The dashboard lists mapped records from the 90 days through the most recent issue date. Coordinates are rounded and civic numbers removed. Annual totals include unmapped records. Map circles aggregate approximate 700 m cells by borough. The latest year may be partial. Borough reporting begins between 1990 and 2016 in the initial release. Historical maps use today's geography.
- [Street impacts](https://donnees.montreal.ca/dataset/info-travaux). Daily source, one record per affected segment where available. A project may affect several segments. Point locations and scheduled periods cannot establish current road conditions.
- [Notices](https://donnees.montreal.ca/dataset/avis-alertes). Daily source, recent publication windows. Official French titles appear as quotations. Notices cover a borough or the city, even in radius mode. Check the official links for current instructions.
- [Street ranges](https://donnees.montreal.ca/dataset/geobase), [parks](https://donnees.montreal.ca/dataset/grands-parcs-parcs-d-arrondissements-et-espaces-publics), [shorelines](https://donnees.montreal.ca/dataset/limites-terrestres) and [boundaries](https://donnees.montreal.ca/dataset/limites-administratives-agglomeration) are simplified. The map is for exploration, not navigation or legal determinations. Guess Montréal uses 36 representative park and public space points, one per Toronto calendar day plus practice. No live GPS required.

## Local checks

Use Python 3.11+ with an IANA time zone database and Node 20+. No package installation is needed for publishing. Run from the repo root.

```sh
python3 -I tools/test_data.py
python3 -I tools/test_collection.py
python3 -I tools/test_events.py
python3 -I test_deploy.py
python3 -I deploy.py check
```

Edit the two localized root HTML shells and the route copy in tools/pages.py. Run `python3 -I tools/pages.py` before the checks. The packer rejects missing, extra or stale output. Each feature has its own HTML, heading, example, language links, metadata and structured data. All share the same four snapshots.

To refresh the baseline, run `python3 -I tools/data.py` and `python3 -I tools/geo.py` before the checks. The first can download hundreds of MB. Serve public/ on a loopback-only HTTP server with the existing portfolio /brand/ directory and map /fr/montreal-pulse/ and its descendants to public/montreal-pulse/fr/. Production JSON files contain a gzip stream in a base64 JSON string. The browser can also read unpacked development JSON.

Test both languages on phone and desktop. Verify invalid search recovery, save and reopen, clearing data, an empty filter, history playback and comparison, keyboard guessing, language switch during a round, score retention, inaccessible storage, opt-outs, failed downloads and blocked tracking in development. Open every route directly, reload and use Back and Forward. Check that switching language keeps the current task and in-progress selections. Verify the game share URL, event markers, collection lookup and removal of stored data.

Compare pickup days with the source for a known zone, an edge, a hole and a conditional schedule. Confirm event radius, registration, empty states, moving between pages with the keyboard and restoring the same selections after switching languages. Test a day rollover in Toronto with both an unavailable source and a newer snapshot. Source timestamps appear under Sources & privacy.

## Release and recovery

Only the 18 paths in files.json are deployable from main. Push publishes the reviewed baseline. Refresh Montréal Pulse runs daily at 11:37 UTC and dispatches Publish to InMotion on main. Check both runs. A dispatch rebuilds data and reuses the validated basemap within the same ISO week. Checks reject inconsistent, stale and regressing snapshots, oversize files and unexpected paths. The validation job passes the checked data to the publication job with a bundle digest. No commits or website secrets are required for data updates. Hosted data can be newer than the example snapshot in Git. GitHub can pause schedules on inactive public repositories, so check the displayed data date and workflow status during maintenance.

A failed input check leaves production untouched. If verification fails after publishing, compare all ten canonical pages and each public file to the validated release before retrying. Check the latest main and deployment state on any 409. Do not override divergent work. For a regression, revert just the affected commits on a new branch, refresh the baseline if stale, run the checks and merge after review. Confirm both languages, assets, data dates, search and game. The first pre-release state has no app files. For first-release removal, pause both workflows and restore only those paths to their previous state using the private hosting snapshot and reconcile the homepage and sitemap. Keep backups outside the web root. Use the last green and HTTPS-verified release as the recovery point.

The last verified release before dedicated URLs was 885479e. Rehearse in an isolated checkout with that revision and the four latest validated data files. Run its tests and package it. Compare the ten original paths to the pre-release copy. Recheck both root pages, all eight layer combinations, history, quiz, weekly summary and sources. The 18-path release requires matching server registration. For a full rollback coordinate the original ten-path registration and release state, restore the ten files, remove only the eight new routes and their rules, and revert only their sitemap changes. Use the private hosting backup, account for any newer data and reconcile main before resuming automatic updates. Test HTTPS with and without cache, both language switches and the next refresh. Never send a ten-file bundle under the expanded registration.

Both new feeds travel in now.json. A bad download or date regression stops publication. A visible dashboard rolls the calendar over at midnight and checks for newer snapshots at half-hour intervals until the current date arrives. The app retries inconsistent snapshot groups once. Live verification checks ordinary and cache-bypassed responses for all 18 files with a shared retry deadline.

## Measurement

Eligible feature navigations use view_nearby, view_history, view_pickups and view_events. Changing the drop-in filter sends event_filter. The game has a page view only. Private selections and history state are excluded.

The summary records deliberate opens (week_open), successful page changes (event_browse) and clicks through to the calendar entries (event_open) and pickup lookup (collection_source). Official links use one action per click. No event titles, dates, distances, addresses or saved choices are included in these actions. Restoring and automatically updating the dashboard are excluded.

Each explicit layer change sends one filter_change when eligible, including the All and None shortcuts. Actions that leave the selection unchanged, restored choices and map redraws add no filter event. Selection values stay on the device.

On the production domain the shared analytics preference and Global Privacy Control govern collection. One eligible view per navigation. A fresh homepage handoff produces one app_select / card_click. app_action uses montreal-pulse and fixed codes from the inline allowlist. Search success or empty result, save or remove success, category or radius change, mapped group zoom, record open, history controls, language change and data failures are distinct outcomes. Footer links use portfolio_action. Exclude location values, typed text, game interactions, scores, privacy settings, focus, repeated draws and timers. A queued action does not confirm receipt in reporting.
