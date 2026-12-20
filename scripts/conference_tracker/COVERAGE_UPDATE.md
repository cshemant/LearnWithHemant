# College discovery expansion
The bundled institutions.csv contains distinct website domains extracted from the Government of India's Unnat Bharat Abhiyan AISHE college directory, survey year 2022–23 (generated 30 January 2023), 4,437 pages:
https://unnatbharatabhiyan.gov.in/public/uploads/aishe_codes/College%20Institution%20AISHE%20Code.pdf

Columns: Name, City (directory district, used only as a discovery hint), Website, State, AISHE_ID, Directory. Only rows with a college ID, name, district, state and syntactically usable website were included. Domains were deduplicated; common social, email and hosted platform domains were excluded. Bare domains were assigned HTTPS. This is a historical starting registry, not a live verification of domain ownership or conference availability. Existing UGC/ROR entries and their scan history are retained. The directory is not a list of conferences. No new conference is inserted simply because an institution appears in it.

The daily workflow is unchanged. The tracker revisits productive campuses and rotates through the unscanned or least recently scanned sites; broad scans have separate time/page/sitemap budgets. Existing source-specific crawlers, official evidence, date filtering, publication details and prior records remain. Generic navigation/committee headings are excluded. The optional BRAVE_SEARCH_API_KEY GitHub Actions secret still enables independent search; without it, the direct crawler and public feeds work. A 1,000-conference target is diagnostic only, not a quota.

Offline regression command:
python scripts/conference_tracker/test_coverage.py
