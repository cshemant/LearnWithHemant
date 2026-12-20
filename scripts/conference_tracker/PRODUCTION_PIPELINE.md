# Production conference pipeline (500 verified upcoming events target)

Apply this patch on top of the national registry and discovery diagnostics updates.
Keep institutions.csv, host_institutions.py, conference_details.py,
publication_tracker.py, portal_view.py, state/, output/, and the existing website
files. Do not delete state/ or replace the current conference JSON with an older ZIP.

## Local testing (Windows, repository root)

    python -m pip install -r scripts/conference_tracker/requirements.txt
    python -m unittest discover -s scripts/conference_tracker -p "test_production_pipeline.py" -v
    REFRESH_CONFERENCES.bat

The existing batch file collects one batch, generates the website and validates.
To collect without changing the local website:

    python scripts/conference_tracker/conference_tracker.py --collect-only

Then publish without broad crawling:

    REFRESH_CONFERENCES.bat --publish-only

Each collection has up to 250 rotating campus sites, 40 deep slots, 60 research
slots and 150+ broad slots (unused deep/priority capacity falls back to broad).
It also refreshes curated feeds, scans the EasyChair India public CFP directory,
and verifies up to 30 previously unseen/due CFP candidates against the actual
conference site. Failed CFPs retry after a bounded exponential backoff; verified
ones wait seven days before rechecking. Source data accumulates in state.json.
Candidate records are never published merely because they appeared in a directory.
A batch may take minutes or longer; this is not a 500-row-per-run guarantee.

Optional: set BRAVE_SEARCH_API_KEY locally or as a GitHub Actions repository secret
for up to 15 search queries per batch (four cross-discipline queries and the rest
rotating campus queries). Check the API plan quota before enabling. Without the
key, the public sources and campus discovery continue. Conference listings retain
their existing verification, deduplication, submission status and publication rules.

## GitHub

Research Conference Collection: 05:20, 11:20, 17:20 and 23:20 IST.
Also runs on relevant code pushes and manually. Persists state.json and
collection.json on main. It does not publish website files.
Daily Research Conference Update: 04:00 IST, or manual dispatch.
Reads saved evidence and prior output, rebuilds and validates the six-column
page, commits the output on main, then updates exactly the conference index.html
and conferences.json on the existing protected production branch (ordinary
fast-forward push; no force push). Both jobs use the existing job-data-writes-main
concurrency group. Scheduled times are approximate because GitHub may queue runs.
If the production branch is missing or protected against bot pushes, the workflow
fails visibly rather than overwriting unrelated content.

To run immediately, manually run Research Conference Collection and wait for
success, then run Daily Research Conference Update. Check the Cloudflare Pages
deployment from production and reload the conference page.
Monitor state/collection.json and state/coverage.json and the workflow artifacts.
The target flag describes the verified count, not arbitrary added rows.
raw_rows_today is a legacy field for the latest batch's raw verified rows (may
include existing events); net_change is the change in deduplicated published
rows. last_productive_collection is separate from the publish timestamp.
Unknown or stale submission deadlines cannot be counted as confirmed open.

Tested: existing self-test, 14 unittest cases including five new pipeline tests,
six-column publishing on a copied V189 snapshot, protected-branch isolation in a
temporary Git repository, and a small live EasyChair sample (47 eligible
candidates from 87 directory rows; 2 of 8 checked against original sites passed).
No full nationwide crawl or real GitHub/Cloudflare deployment was performed in
the test workspace. Reaching 500 depends on legitimate announcements, access,
verification and search coverage; no fabricated, duplicate or unverified entries
are added for the target.
