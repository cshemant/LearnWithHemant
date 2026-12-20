# Conference discovery upgrade

This patch overlays the previously installed LWH_Conference_Production_Pipeline_500
pipeline and deadline/detail UI. It does not contain jobs, existing state, generated
conference data, or a replacement site. Work on a clean main checkout, after pulling.

## Main list and SEO
- All upcoming records remain available; default order is confirmed open/due first,
  then nearest deadlines, then other events by date. Switch sort to Conference date
  under Filters if preferred. Counts reflect filters; All/Open chips show global counts.
- Search across the summary and expanded details; 7/30-day chips require confirmed
  open/due deadlines. Dates remain red/green/amber/neutral. The full evidence is retained.
- Calendar download is an all-day start-date or confirmed submission-deadline event,
  not a multi-day schedule, email subscription or guaranteed reminder. Recheck the
  organizer before submitting. Unknown/stale dates cannot be exported as deadlines.
- Explicit acceptance notification evidence is extracted on subsequent detail crawls;
  conflicting notification dates remain unresolved and never count as deadlines.
- Dedicated event pages and selected browse pages are generated from the same snapshot.
  A browse page requires at least three matching records. Publication claims are not
  indexing guarantees. JSON-LD is conservative and not a guarantee of rich results.
- Submit https://learnwithhemant.com/research/conferences/sitemap.xml in Search Console.
  The root sitemap is intentionally untouched. Old generated URLs get a noindex notice.
- No fixed minimum list size: search intent now rotates CFP, abstract, paper deadlines
  and brochures within the existing query budget (Brave API key required for search).
  Check coverage.json for confirmed deadline evidence, host and publication coverage.
  Four bounded collection batches per day remain; publish around 04:00 IST. GitHub
  scheduling can be delayed. No live crawl was used to inflate the test list.

## Preview locally (PowerShell or Git Bash)
Run from the website repository root after copying the patch:
```
python -m pip install -r scripts/conference_tracker/requirements.txt
python scripts/conference_tracker/conference_tracker.py --publish-only
python scripts/publish_conferences.py scripts/conference_tracker/output/index.html
python scripts/validate_conference_publish.py
python -m http.server 8000
```
Open http://localhost:8000/research/conferences/ and refresh (Ctrl+F5).
This does not run live discovery and changes only generated conference files locally.
The static preview cannot execute Cloudflare Pages Functions.

## Deploy only conference changes
After copying the ZIP over the synchronized main checkout and before previewing/committing:
```
git add .github/workflows/collect-conferences.yml .github/workflows/daily-conference-update.yml scripts/publish_conferences.py scripts/conference_explore.py scripts/conference_styles.css scripts/validate_conference_publish.py scripts/conference_tracker/conference_tracker.py scripts/conference_tracker/conference_details.py scripts/conference_tracker/portal_view.py scripts/conference_tracker/organizer_queue.py scripts/conference_tracker/test_conference_upgrade.py scripts/conference_tracker/CONFERENCE_UPGRADE.md scripts/conference_tracker/admin/submissions.sql functions/api/conference-submissions.js research/conferences/submit/index.html research/conferences/moderate/index.html
git diff --cached --name-only
git commit -m "Improve conference discovery and submission experience"
git push origin main
```
Do not use git add . or push jobs. If push is rejected because main advanced, stop and
review; never force push. In Actions, let Research Conference Collection finish,
then manually run Daily Research Conference Update on main. The publishing workflow
updates the existing protected production snapshot with conference files and its API only.
No job paths are staged by this workflow. Verify the Cloudflare production deployment,
then hard refresh the site. Check the publishing diagnostics artifact for counts.

## Optional public organizer submission / admin moderation
The public form and moderation pages are included, but submissions return 503 until
you configure D1. This does not prevent the ordinary conference tracker from running.
1. Create a Cloudflare D1 database (e.g. lwh-conference-submissions).
2. In the D1 console execute the SQL in admin/submissions.sql. It creates only the
   conference_submissions table and index, with CREATE IF NOT EXISTS.
3. In the existing Cloudflare Pages project bind the database to
   CONFERENCE_SUBMISSIONS_DB for production. Use a separate database for preview if needed.
4. Set two different strong randomly generated secrets (32+ characters) in Pages:
   CONFERENCE_MODERATION_TOKEN and CONFERENCE_EXPORT_TOKEN. Never commit these values.
5. In GitHub repository Settings > Secrets and variables > Actions, add a repository
   secret CONFERENCE_EXPORT_TOKEN with exactly the same export secret as in Pages.
   Keep the existing BRAVE_SEARCH_API_KEY if available.
6. Redeploy Pages; ensure the Pages project deploys the repository root/functions
   directory. Manually test a legitimate upcoming conference submission and open
   /research/conferences/moderate/ with your moderation token.
7. Approval queues the candidate; it does not publish it immediately. The collector
   checks the original event site against title, date and location. A rejected
   submission is excluded from future approval exports; previously verified events
   can still be found via independent sources and remain subject to normal refresh.
   Export is limited to 200 newest approved upcoming candidates and 20 verification
   attempts per collection. Do not treat this starter queue as a high-volume CMS.
8. The public form collects no personal identifiers. A global hourly cap, honeypot
   and duplicate constraint provide basic anti-spam; consider Cloudflare Turnstile
   or further rate limiting before advertising the form at scale.
9. To submit a conference: /research/conferences/submit/.
   To administer: /research/conferences/moderate/ (noindex, token required for API).
   Secrets are never embedded in the HTML. The admin page is public but queue data
   and changes require authentication.

## Tests
Offline existing detail, host, coverage, discovery and production pipeline tests passed.
New notification/slug/moderation tests:
```
python scripts/conference_tracker/test_conference_upgrade.py
```
Isolated snapshot: 109 upcoming records, 23 confirmed open/due, 109 generated event
pages and 119 sitemap URLs. Six-column structure, visible search outside hidden
panel, four filter controls, canonical URLs and linked sitemap files validated.
JavaScript syntax checks, D1 schema in SQLite and mocked submission API checks passed.
Browser runtime unavailable in this environment; visually test mobile/desktop,
filtering and .ics download locally. No actual Cloudflare D1, GitHub Actions or
production deployment was executed here. Your production baseline is different.
