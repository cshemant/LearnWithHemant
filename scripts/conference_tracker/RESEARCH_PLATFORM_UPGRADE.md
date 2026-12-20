# Research conference decision platform — deployment

Patch based on the repository's existing conference collection and publishing code.
Extract at the root of LearnWithHemant. No jobs files, state snapshots or generated
conference datasets are included. Do not replace the current state with an older ZIP.

## What is in the patch
- Bounded collection retries for transient failures; alternate HTTPS www hostname
  only for recoverable errors. Robots and rate-limit/403 responses remain respected.
- Reserved failed-campus and API-discovery slots, search attempt/error metrics,
  tracking-parameter deduplication, up to eight PDF text pages and three optional
  OCR pages. Existing checkpoint and deduplication are retained.
- Explicit deadline extensions, fee evidence filtering, evidence gaps, official
  IEEE event-date/title matches, optional Elsevier ISSN and exact title metadata
  matches. These do not establish acceptance, accreditation, indexing of this
  conference, or future publication. No guessed dates or guaranteed publications.
- Existing six-column directory is retained. Research tools adds browser-only
  paper title/abstract keyword matching, watchlist, compare up to 3, and a compact
  data feed. A saved conference may become unavailable; remove unavailable saves
  in the watchlist. Watchlists are per browser/device, not a user account.
- SEO pages for hybrid, open IEEE claims, IIT/NIT/IIM and explicitly stated INR
  fees <=3000 when there are at least three matching rows. The price filter means
  at least one listed fee meets the limit, not the full cost for every attendee.
- Opt-in topic/city email alerts; confirm from email before delivery; unsubscribe
  removes email/preferences. No paper text is sent to the server.

## Local preview (PowerShell or Git Bash, repo root)
Install the existing requirements if needed:
    python -m pip install -r scripts/conference_tracker/requirements.txt

Build from your current checkpoint, no web crawl:
    python scripts/conference_tracker/conference_tracker.py --publish-only
    python scripts/publish_conferences.py scripts/conference_tracker/output/index.html
    python scripts/validate_conference_publish.py
    python scripts/conference_tracker/test_research_quality.py --published
    python -m http.server 8000

Open http://localhost:8000/research/conferences/ and
http://localhost:8000/research/conferences/tools/.
Local static HTTP preview does not run Cloudflare Functions; email is unavailable
in that preview. On supported Node 22.13+ run:
    node scripts/conference_tracker/test_research_tools.mjs
    node scripts/conference_tracker/test_conference_alerts.mjs
The test uses in-memory SQLite and mock mail, not the real provider.
Do not stage generated output, state or jobs from this preview.

## Git Bash deployment
Start with a clean/synchronized main before extracting if possible; if the
repository has other local changes, do not discard or force push. Stage only the
source files from this patch. Review git diff --cached --name-only first (no other
staged changes should be present).

    git add -- .github/workflows/collect-conferences.yml .github/workflows/conference-alerts.yml .github/workflows/daily-conference-update.yml functions/api/conference-alerts.js research/conferences/tools/index.html research/conferences/tools/tools.js scripts/conference_explore.py scripts/conference_tracker/RESEARCH_PLATFORM_UPGRADE.md scripts/conference_tracker/admin/alerts.sql scripts/conference_tracker/conference_details.py scripts/conference_tracker/conference_tracker.py scripts/conference_tracker/portal_view.py scripts/conference_tracker/research_quality.py scripts/conference_tracker/test_conference_alerts.mjs scripts/conference_tracker/test_research_quality.py scripts/conference_tracker/test_research_tools.mjs scripts/publish_conferences.py
    git diff --cached --name-only
    git commit -m "Upgrade research conference discovery and decision tools"
    git push origin main

After pushing, wait for Research Conference Collection to finish, then manually
run Daily Research Conference Update on main to build and publish the website to
the production branch (or wait for its 04:00 IST schedule). The separate jobs
workflows are not modified. The collection job uses the existing recurring
schedule (05:20, 11:20, 17:20 and 23:20 IST) and bounded checkpoints.
Check the production deployment, not just the green collection run. Verify
https://learnwithhemant.com/research/conferences/tools/ and
https://learnwithhemant.com/research/conferences/research-tools.json.

## Optional discovery credentials
GitHub repo Settings > Secrets and variables > Actions > New repository secret:
- BRAVE_SEARCH_API_KEY: your own Brave Search API key. Without one, curated
  and institution discovery continue but search API discovery does not run.
  https://api-dashboard.search.brave.com/
- ELSEVIER_API_KEY: your own Elsevier developer key, if authorized for the serial
  metadata endpoint. https://dev.elsevier.com/
  Limit: 20 attempted serial lookups per collector process, at most 2 per event;
  metadata availability depends on the key and publisher rights. Matching metadata
  is not proof of current source coverage. Never put keys in sources.json.

## Optional production email alerts
This is a separate Cloudflare D1 database; do not reuse or overwrite your jobs or
organizer-submission database. In the Cloudflare D1 SQL console of the new database,
execute the statements in scripts/conference_tracker/admin/alerts.sql.
Bind that database to the production Pages project as CONFERENCE_ALERTS_DB.
Add the following environment variables/secrets to the Pages production environment:
- RESEND_API_KEY: a key authorized to send from a verified Resend domain.
- CONFERENCE_ALERT_FROM: a verified sender, e.g. "Learn with Hemant <alerts@learnwithhemant.com>"
  (example only, set your real verified sender).
- CONFERENCE_ALERT_SIGNING_KEY: unique random secret of at least 32 characters.
- CONFERENCE_ALERT_JOB_TOKEN: another unique random secret of at least 32 characters.
  Add exactly this same token to GitHub Actions as CONFERENCE_ALERT_JOB_TOKEN.
- CONFERENCE_ALERT_BATCH (optional): 1–20; defaults to 20. Check provider quotas.

Redeploy Pages after binding and setting secrets. Subscribe with your own email,
confirm using the email link, then run Research Conference Alerts manually on
main after today's published snapshot has appeared. Test unsubscribe. The job
normally runs 05:30/06:30/07:30 IST, bounded at 20 subscribers per run; it sends
new or changed open deadlines only, up to 12 per digest. Unconfirmed subscriptions
are purged after 48h on subsequent subscribe requests. If email does not arrive
check spam/provider status and retry after expiration. Starter limits are not
intended as a mass-email service; monitor mail quota and errors before widening.
No credentials are embedded or provisioned by the patch. Before enabling public
mail, publish your privacy/contact information and confirm your applicable consent,
data retention and provider obligations. Existing organizer submission feature
requires its own separate D1 setup from the preceding release.

## Monitor
Use the collector's conference-collection-diagnostics artifact:
collection.json (search API enabled/attempts/errors, batch counts),
institution_coverage.csv (attempt and error diagnoses), run.log.
Use publishing coverage.json for total and open/due counts and verification
quality. Compare multiple full days, not a single run. A 500 genuine upcoming
conference target is an objective, not a guaranteed daily count. Do not publish
unverified items or stale deadlines to reach a number. A missed source or API
failure should be investigated instead of increasing counts artificially.

## Test scope
Offline regression tests and an existing 109-record fixture were used, not live
production data. Six columns, 109 event pages, 123 sitemap URLs and the feed
were validated. Browser interactions were simulated via Node, not a full visual
browser test. Email was tested using mocked provider and in-memory SQLite; real
Cloudflare/Resend calls, OCR on live brochures, live source coverage and any
increase in actual conference count remain to be verified in production.
