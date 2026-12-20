CREATE TABLE IF NOT EXISTS conference_submissions (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  institution TEXT NOT NULL,
  city TEXT NOT NULL,
  event_date TEXT NOT NULL,
  official_url TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','approved','rejected')),
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  UNIQUE(official_url,event_date)
);
CREATE INDEX IF NOT EXISTS conference_submissions_status ON conference_submissions(status,event_date);
