V9 upgrade: extract into a new folder and run RUN_CONFERENCE_TRACKER.bat.
Normal budget 500 institutions; adaptive crawl up to 30 pages, deep mode 750/40.
Existing output and state are included unchanged until a successful refresh.
Amrita event and events listing are priority URLs, not fabricated conference rows.
Optional Brave Search API: set BRAVE_SEARCH_API_KEY in your environment before running. API may incur charges; default is disabled without a key. Up to 20 queries per run. Official pages are fetched and parsed; snippets are not published.
Coverage report: state/institution_coverage.csv after a run. Counts are raw parser results, not unique verified events; no events parsed does not mean no conferences exist. Failed scans are prioritized on later days.
The existing publisher/directory feeds remain enabled. No new publisher-specific feeds have been added. Live crawl and API have not been tested here. A full run can take hours.
Website: use your existing V3 replacement publishing script to import the refreshed output/index.html; do not overwrite the website page with the standalone tracker page.
