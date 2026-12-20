CREATE TABLE IF NOT EXISTS conference_alert_subscribers (
 id TEXT PRIMARY KEY,
 email TEXT UNIQUE NOT NULL,
 topics TEXT NOT NULL,
 city TEXT NOT NULL DEFAULT '',
 confirmed INTEGER NOT NULL DEFAULT 0,
 created_at TEXT NOT NULL,
 last_attempt TEXT NOT NULL DEFAULT '',
 last_seen TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS conference_alert_send_queue ON conference_alert_subscribers(confirmed,last_attempt);
CREATE TABLE IF NOT EXISTS conference_alert_rate (
 id TEXT PRIMARY KEY,
 created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS conference_alert_rate_time ON conference_alert_rate(created_at);
