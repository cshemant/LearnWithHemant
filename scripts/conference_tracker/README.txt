LWH INDIA CONFERENCE TRACKER — V7
============================================
A login-free research conference directory for learnwithhemant.com.

UPGRADE FROM V5.1
To keep your existing records, replace the Python scripts, sources.json and batch file in
your existing tracker folder (or use the new folder and reconfigure its
scheduled task). Leave your current output/conferences.json and state/ intact.
Run the batch file with --details-only to enrich your saved list. Use
--format-only to rebuild HTML/Excel without crawling (missing new fields remain
unknown). The supplied prebuilt output has details for the 65-event snapshot.

START (Windows)
1. Extract the complete ZIP into one folder, e.g. D:\LWH_Conference_Tracker.
2. Install Python 3.10+ if it is not already installed (Add Python to PATH).
3. Close Conference_List.xlsx if it is open. Double-click RUN_CONFERENCE_TRACKER.bat.
   It checks dependencies, installs missing Python packages, and refreshes the list.
   It opens the Excel file after a successful run.
4. Open output\Conference_List.xlsx (one sheet, 16 decision and reference columns).
   Open output\index.html for the public list with topic, hosting institution/type, location, submission status, mode, publication, indexing-evidence filters and expandable details.

The initial output is a real, dated snapshot from live source tests, not a
mock list. Running the script refreshes it. Discovery of all conferences is
not guaranteed: there is no single complete public Indian conference registry.

DAILY AUTOMATION (Windows)
Open Command Prompt in the extracted folder and run:
    RUN_CONFERENCE_TRACKER.bat --install-daily
This creates a Windows Scheduled Task at 06:00 local time. The machine must
be switched on, Python installed, and internet available. It does not require
the conference website visitor to log in. If the folder is moved, reinstall
the scheduled task to update its path. Check state\run.log for results.

OPTIONAL MODES (same batch file)
    RUN_CONFERENCE_TRACKER.bat --quick
        Refreshes configured feeds/official event pages, skips institution scan.
    RUN_CONFERENCE_TRACKER.bat --deep
        Larger scan: up to 300 new/oldest-scanned institution sites per run;
        more ROR pages and conference-alert candidates; can take hours.
    RUN_CONFERENCE_TRACKER.bat --details-only
        Collect submission details for the saved list, without rediscovering events.
    RUN_CONFERENCE_TRACKER.bat --format-only
        Rebuild the HTML and Excel from the existing saved list without crawling.
        The original data refresh date is preserved.
    RUN_CONFERENCE_TRACKER.bat --publication-only
        Refresh publication classification for the existing output list only.
    RUN_CONFERENCE_TRACKER.bat --self-test
        Offline validation of parsers, Excel/JSON/HTML, filtering and deduplication.

FOR LEARNWITHHEMANT.COM (Linux server)
The public HTML and JSON have no account, API key, database or login dependency.
Upload output/index.html and optionally conferences.json and Conference_List.xlsx
to your desired public URL, e.g. /conferences/. Keep the Python application,
sources.json, institutions.csv, and state/ OUTSIDE the web document root.

Install and test on the server (adjust paths to your hosting):
    cd /home/ubuntu/LWH_India_Conference_Tracker_V7
    python3 -m venv .venv
    .venv/bin/python -m pip install -r requirements.txt
    .venv/bin/python conference_tracker.py --output-dir /var/www/learnwithhemant/conferences

Daily 06:00 IST using a Linux cron daemon configured for UTC:
    30 0 * * * /home/ubuntu/LWH_India_Conference_Tracker_V7/.venv/bin/python /home/ubuntu/LWH_India_Conference_Tracker_V7/conference_tracker.py --output-dir /var/www/learnwithhemant/conferences >> /home/ubuntu/LWH_India_Conference_Tracker_V7/state/cron.log 2>&1
If your server uses IST, use "0 6 * * *" instead. Configure path and write
permissions for your actual hosting. If hosting is static-only, run this
collector on a PC, Linux VM, or CI runner and deploy only output/ files
after a successful run. The website itself is not modified by this package.

HOW V7 WORKS
- Public UGC directory: refresh weekly; only public university name, address
  and website are used. ROR public API discovers additional Indian colleges,
  universities and institutes. Only the registry, not the full API response,
  is retained. Optional institutions.csv accepts Name,City,Website to expand
  coverage using a trusted academic directory you already possess.
- Up to 120 institution websites scanned per normal run, oldest-scanned first;
  up to 8 relevant pages per institution plus limited public sitemap discovery.
  Rotates over registry; it does not scan every one of 1,300+ sites every day.
- Configured sources refreshed daily: NPTEL, INFYMEET, IEEE Hyderabad Section,
  Academic Connect, public Conference Alerts discovery and official
  institutional event calendars and conference pages.
- General public listings are discovery only: original event page/brochure
  must confirm title, event date and Indian academic host/location.
- Uses PDF text extraction. If scanned PDFs or image posters have no text,
  optional Tesseract OCR can be used, and scanned PDFs also require Poppler
  pdftoppm on PATH. On Windows, install those two optional system utilities
  separately from trusted distributions. They are not required for normal runs.
  OCR is best-effort; ambiguous or missing dates/hosts are excluded.
- Date, location and link checks, duplicate handling and role contact extraction.
  No guessing a missing year, no fabricated contacts, no submission deadlines
  used as start dates. Some complex pages may still be misinterpreted; check
  the linked official event page before submitting or paying.
- Failed fetches/blocked sites are skipped. Recent cached events are retained
  on source failure within the freshness limit, future-date only; direct
  events with no confidently parsed event after a successful request are
  removed from the cache. No empty output replacement after all-source failure.
- Private coverage metrics in state/coverage.json and run.log. Never publish
  the state/ directory. Public HTML shows six compact columns and expandable
  conference details. Excel has one sheet with 16 searchable fields. JSON
  preserves all structured classification and decision evidence.

LIMITS
The 500-conference goal is a coverage target, not a guarantee. Some sites
require JavaScript, prohibit crawlers, publish only posters or brochures,
change dates, or are not part of any directory. UGC lists universities,
not every Indian affiliated college. ROR coverage is also incomplete.
The normal scan can take many minutes depending on site responsiveness.
The script has not been configured or scheduled on your hosting account.
Scopus/IEEE publication or indexing are not guaranteed by organizer claims.


SUBMISSION DECISIONS — V7
The directory remains public, without an account or paid API. External portals
such as Microsoft CMT, EasyChair or conference registration may require an
account; the tracker does not attempt to log in or submit a paper.
The main list has six columns: conference (title, hosting institution and automatic domain tags),
conference date, submission deadline/status, location/mode, indexing, and
publication source. Click a conference name to expand its details. Search
and filters combine across domain, institution type, location, mode, submission status,
publication/indexing and whether an independent named-source match exists.
Sort by conference date or submission deadline. Expired events are hidden;
deadline-passed conferences remain visible unless filtered out.

V7 automatically extracts explicitly dated full-paper and abstract submission
deadlines, opening dates, organizer submission and guideline links, student/
author registration fee statements, conference mode, and paper templates
from matching event-edition sites and up to three relevant public child pages.
Research domain is inferred from the event title and marked automatic.
Open/due today means an extracted deadline has not passed, NOT confirmation
that a portal accepts submissions. Where an abstract deadline has passed,
a later paper date is conditional and not counted as open. If opening dates
are future, show Not yet open. Conflicting dates remain unknown. Dates without
explicit years are skipped; registration and camera-ready dates are excluded.
Fees are exact source snippets, not total payable costs; fee tiers, GST,
publication charges or other conditions may differ. Missing fields are shown
as not found, never invented. More than one link tier may be listed. Source
hyperlinks and check date accompany entries. Web status recalculates in IST
on page load/filtering; Excel status is a snapshot as of export.

INDEX VERIFICATION
A publication route is distinct from indexing. Organizer Scopus/WoS claims
are labelled as claimed/proposed and are not independent confirmation.
Where organizers provide an exact official Scopus source-ID or Clarivate
journal profile link with a named source or ISSN, V7 tries the official
public record, checks source identity and explicit active coverage evidence.
If matched, label Named source coverage found. That applies only to the
named source, NOT the conference edition or the future paper. Missing exact
links, unavailable/blocked source pages, JavaScript-only records and unclear
coverage are NOT independently verified. The supplied snapshot has zero
independent source-coverage matches. The detail panel provides official
Scopus Sources, Clarivate Master Journal List and IEEE Xplore links for
manual checks. Never promise that a paper will be included in an index.
Publication source claims retain announced/planned/selected-papers and
proposed/organizer-claim labels. Evidence links open organizer sources.

DAILY REFRESH
Full run discovers conferences using existing sources, refreshes publication
claims and collects submission information. Details have separate two-day
cache and bounded 120-event scan budget; --deep expands to 300. Cached dates
recalculate automatically; source checks older than seven days or failed
refreshes are not counted as confirmed open. A details-only scan updates
individual check dates without changing the discovery timestamp. Adjust
detail_child_pages, detail_cache_days and max_detail_events_per_run in
sources.json. A regular daily run is still required to discover new events
and remove old events; --format-only has no network calls.

The classification and extraction are rules-based, best effort and
source-backed; please verify completeness and current eligibility using the
linked organizer page. PDF layout and dynamic data can be misinterpreted.
The supplied snapshot preserves the V5.1 65 conferences. It intentionally
does not create records from inaccessible, ambiguous or non-event-specific
information. No changes have been made to the live website.
To test the package offline:
    python conference_tracker.py --self-test
    python test_details.py


HOSTING INSTITUTIONS — V7
The six-column website layout stays unchanged. The academic institution is
shown directly below the conference title and included in free-text search.
Use the Institution type filter; the Excel report adds Hosting Institution
and Institution Type immediately after Name. The expanded conference panel
links each source and distinguishes Host, Organizer and Event institution.
A masthead or institutional event page that identifies an institution but
does not explicitly name the host is labeled Event institution, not a
confirmed host. The scanner excludes sponsor, publisher, partner and speaker
affiliations and does not equate a venue with an organizer. It uses the
matching current event edition, including official brochure text.
The public UGC university directory provides Central/State (Government
university), Private, and Deemed university types where matched. IIT, NIT,
IIIT and IIM identify institute designations. Other institution does not
claim government/private ownership; Not classified means type evidence is
missing or ambiguous. The bundled alias list helps resolve standard aliases;
new names come from the UGC/ROR institution registry. Type is not a ranking,
accreditation, indexing assurance, or conference endorsement. Multiple
explicit academic organizers are retained; industry and non-academic
partners are not listed as hosting institutions. Unidentified hosts are Not
stated. Directory types refresh weekly as part of normal daily refresh.
For upgrades use the new folder and run --details-only to backfill saved
event data. The provided prebuilt snapshot includes the prior 65 entries
and reuses matching organizer page/brochure snapshots; UGC types were
refreshed on 20 Dec 2026. No login or paid API required.
Test independently with python test_hosts.py.

V8: Dedicated College / University column and exact institution filter, including unverified entries. Institution names link to source evidence. Host/organizer is not necessarily the physical venue. Existing source extraction is retained.
