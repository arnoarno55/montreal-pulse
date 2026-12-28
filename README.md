# Montréal Pulse

Explore streets, permit activity and a daily location challenge in [English](https://arnaudjoakim.com/montreal-pulse/) or [French](https://arnaudjoakim.com/fr/montreal-pulse/). Type **4000 Saint-Denis**, choose the street, then select permits, roadwork or notices. Use the bookmark to compare new entries on a future visit. Address interpolation is approximate. Places, history and game results stay on the device.

## Map layers

Start in My Montréal with Roadwork selected. Use the check marks to combine Permits, Roadwork and Notices, or use All and None. None clears the results and leaves the street map, search location and radius available. The selection stays in this browser tab through reloads, mode changes and language switches. Clear saved data also resets the layer choice.

The result list alternates selected categories, keeping distance order for nearby permits and street impacts. Notices apply across the borough. Unlocated notices appear only in the list. A multicolour ring identifies the categories in a mixed cluster. The number counts mapped records in that cluster. The category totals cover the selected area, even if you pan away.

## Data

[Ville de Montréal open data](https://donnees.montreal.ca/), adapted under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See the resource IDs in tools/data.py and tools/geo.py. The city does not endorse this project.

- [Permits](https://donnees.montreal.ca/dataset/permis-construction). Weekly source. Includes authorizations. An issue date does not establish work or completion. The dashboard lists mapped records from the 90 days through the most recent issue date. Coordinates are rounded and civic numbers removed. Annual totals include unmapped records. Map circles aggregate approximate 700 m cells by borough. The latest year may be partial. Borough reporting begins between 1990 and 2016 in the initial release. Historical maps use today's geography.
- [Street impacts](https://donnees.montreal.ca/dataset/info-travaux). Daily source, one record per affected segment where available. A project may affect several segments. Point locations and scheduled periods cannot establish current road conditions.
- [Notices](https://donnees.montreal.ca/dataset/avis-alertes). Daily source, recent publication windows. Official French titles appear as quotations. Notices cover a borough or the city, even in radius mode. Check the official links for current instructions.
- [Street ranges](https://donnees.montreal.ca/dataset/geobase), [parks](https://donnees.montreal.ca/dataset/grands-parcs-parcs-d-arrondissements-et-espaces-publics), [shorelines](https://donnees.montreal.ca/dataset/limites-terrestres) and [boundaries](https://donnees.montreal.ca/dataset/limites-administratives-agglomeration) are simplified. The map is for exploration, not navigation or legal determinations. Guess Montréal uses 36 representative park and public space points, one per Toronto calendar day plus practice. No live GPS required.

## Local checks

Use Python 3.11+ with an IANA time zone database and Node 20+. No package installation is needed for publishing. Run from the repo root.

```sh
python3 -I tools/test_data.py
python3 -I test_deploy.py
python3 -I deploy.py check
```

To refresh the baseline, run `python3 -I tools/data.py` and `python3 -I tools/geo.py` before the checks. The first can download hundreds of MB. Serve public/ on a loopback-only HTTP server with the existing portfolio /brand/ directory and map /fr/montreal-pulse/ to public/montreal-pulse/fr/index.html. Production JSON files contain a gzip stream in a base64 JSON string. The browser can also read unpacked development JSON.

Test both languages on phone and desktop. Verify invalid search recovery, save and reopen, clearing data, an empty filter, history playback and comparison, keyboard guessing, language switch during a round, score retention, inaccessible storage, opt-outs, failed downloads and blocked tracking in development. The two static HTML files contain the complete localized head, shared shell and initial text.

## Release and recovery

Only the ten paths in files.json are deployable from main. Push publishes the reviewed baseline. Refresh Montréal Pulse runs daily at 11:37 UTC and dispatches Publish to InMotion on main. Check both runs. A dispatch rebuilds data and reuses the validated basemap within the same ISO week. Checks reject inconsistent, stale and regressing snapshots, oversize files and unexpected paths. The validation job passes the checked data to the publication job with a bundle digest. No commits or website secrets are required for data updates. Hosted data can be newer than the example snapshot in Git. GitHub can pause schedules on inactive public repositories, so check the displayed data date and workflow status during maintenance.

A failed input check leaves production untouched. If verification fails after publishing, compare both canonical pages and each public file to the validated release before retrying. Check the latest main and deployment state on any 409. Do not override divergent work. For a regression, revert just the affected commits on a new branch, refresh the baseline if stale, run the checks and merge after review. Confirm both languages, assets, data dates, search and game. The first pre-release state has no app files. For first-release removal, pause both workflows and restore only those paths to their previous state using the private hosting snapshot and reconcile the homepage and sitemap. Keep backups outside the web root. Use the last green and HTTPS-verified release as the recovery point.

The last verified release before the layer update was 8ceb5db. For a UI rollback, restore only the five affected HTML, CSS and JavaScript files from that revision on a review branch. Keep current, validated data and subsequent unrelated changes. Test every combination of the three controls in both languages. Confirm the list and map agree, the map does not reset on toggle, and visiting Time Machine and returning preserves the selection. After rollback to the earlier interface, verify its single-category behaviour instead.

## Measurement

Each explicit layer change sends one filter_change when eligible, including the All and None shortcuts. Actions that leave the selection unchanged, restored choices and map redraws add no filter event. Selection values stay on the device.

On the production domain the shared analytics preference and Global Privacy Control govern collection. One eligible view per navigation. A fresh homepage handoff produces one app_select / card_click. app_action uses montreal-pulse and fixed codes from the inline allowlist. Search success or empty result, save or remove success, category or radius change, mapped group zoom, record open, history controls, language change and data failures are distinct outcomes. Footer links use portfolio_action. Exclude location values, typed text, game interactions, scores, privacy settings, focus, repeated draws and timers. A queued action does not confirm receipt in reporting.
