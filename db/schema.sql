PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
  id                   INTEGER PRIMARY KEY AUTOINCREMENT,
  username             TEXT UNIQUE NOT NULL COLLATE NOCASE,
  password_hash        TEXT NOT NULL,
  role                 TEXT NOT NULL CHECK (role IN ('citizen','analyst','authority','admin')),
  display_name         TEXT,
  organisation         TEXT,                 -- e.g. department or ward, shown beside authority responses
  is_active            INTEGER NOT NULL DEFAULT 1,
  must_change_password INTEGER NOT NULL DEFAULT 0,
  recovery_hash        TEXT,                 -- hash of a one-time recovery code (no email needed)
  failed_logins        INTEGER NOT NULL DEFAULT 0,
  locked_until         TEXT,
  created_by           INTEGER REFERENCES users(id),
  created_at           TEXT NOT NULL DEFAULT (datetime('now')),
  last_login_at        TEXT
);

-- Append-only record of security-relevant actions (who did what, when).
CREATE TABLE IF NOT EXISTS audit_log (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  actor_id   INTEGER,
  actor_name TEXT,
  actor_role TEXT,
  action     TEXT NOT NULL,
  target     TEXT,
  detail     TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS reports (
  id                INTEGER PRIMARY KEY AUTOINCREMENT,
  public_id         TEXT UNIQUE NOT NULL,
  category          TEXT NOT NULL CHECK (category IN
                      ('garbage_accumulation','overflowing_bin','illegal_dumping','other')),
  description       TEXT,
  severity          INTEGER NOT NULL CHECK (severity BETWEEN 1 AND 4),
  latitude          REAL NOT NULL CHECK (latitude BETWEEN -90 AND 90),
  longitude         REAL NOT NULL CHECK (longitude BETWEEN -180 AND 180),
  location_label    TEXT,
  status            TEXT NOT NULL DEFAULT 'new' CHECK (status IN
                      ('new','verified','resolved','rejected')),
  resolution_source TEXT CHECK (resolution_source IN ('community','admin')),
  reporter_hash     TEXT NOT NULL,   -- salted HMAC of an anonymous token, NOT an identity
  is_synthetic      INTEGER NOT NULL DEFAULT 0,
  created_at        TEXT NOT NULL DEFAULT (datetime('now')),   -- UTC
  updated_at        TEXT NOT NULL DEFAULT (datetime('now')),
  resolved_at       TEXT
);

CREATE TABLE IF NOT EXISTS report_photos (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  report_id  INTEGER NOT NULL REFERENCES reports(id) ON DELETE CASCADE,
  file_name  TEXT NOT NULL,
  sha256     TEXT NOT NULL,
  kind       TEXT NOT NULL DEFAULT 'before' CHECK (kind IN ('before','after')),
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS feedback (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  report_id     INTEGER NOT NULL REFERENCES reports(id) ON DELETE CASCADE,
  reporter_hash TEXT NOT NULL,
  feedback_type TEXT NOT NULL CHECK (feedback_type IN
                  ('still_there','also_seen','looks_cleaned','not_an_issue')),
  created_at    TEXT NOT NULL DEFAULT (datetime('now')),
  UNIQUE (report_id, reporter_hash)
);

CREATE TABLE IF NOT EXISTS status_history (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  report_id  INTEGER NOT NULL REFERENCES reports(id) ON DELETE CASCADE,
  old_status TEXT,
  new_status TEXT NOT NULL,
  actor      TEXT NOT NULL CHECK (actor IN ('system','community','admin')),
  note       TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Authority action exists ONLY if a government account (or, for 'forwarded', a moderator) logs it with a reference.
-- No row  =>  the UI says "No authority response recorded".
CREATE TABLE IF NOT EXISTS authority_responses (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  report_id     INTEGER NOT NULL REFERENCES reports(id) ON DELETE CASCADE,
  response_type TEXT NOT NULL CHECK (response_type IN
                  ('forwarded','acknowledged','action_reported','cleared_confirmed')),
  reference     TEXT NOT NULL,
  logged_by     INTEGER REFERENCES users(id),
  actor_role    TEXT,                        -- snapshot, so history stays correct if the account changes
  actor_org     TEXT,
  created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS analytics_runs (
  id                INTEGER PRIMARY KEY AUTOINCREMENT,
  run_at            TEXT NOT NULL DEFAULT (datetime('now')),
  algorithm         TEXT,
  params_json       TEXT,
  n_reports         INTEGER,
  n_clusters        INTEGER,
  noise_ratio       REAL,
  silhouette        REAL,
  include_synthetic INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS hotspots (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id        INTEGER NOT NULL REFERENCES analytics_runs(id) ON DELETE CASCADE,
  cluster_label INTEGER NOT NULL,          -- -1 = isolated report (DBSCAN noise)
  label         TEXT,                      -- most common landmark among members
  centroid_lat  REAL,
  centroid_lon  REAL,
  radius_m      REAL,
  n_reports     INTEGER,
  n_open        INTEGER,
  n_reporters   INTEGER,
  trend         TEXT,                      -- rising / stable / falling
  recurrence_risk REAL                     -- ML probability of new reports within the horizon (NULL if no model)
);

CREATE TABLE IF NOT EXISTS hotspot_members (
  hotspot_id INTEGER NOT NULL REFERENCES hotspots(id) ON DELETE CASCADE,
  report_id  INTEGER NOT NULL REFERENCES reports(id) ON DELETE CASCADE,
  PRIMARY KEY (hotspot_id, report_id)
);

CREATE TABLE IF NOT EXISTS priority_scores (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  hotspot_id  INTEGER NOT NULL REFERENCES hotspots(id) ON DELETE CASCADE,
  score       REAL NOT NULL,
  level       TEXT NOT NULL CHECK (level IN ('Critical','High','Medium','Low')),
  severity_c  REAL, frequency_c REAL, recency_c REAL, feedback_c REAL,
  confidence  TEXT CHECK (confidence IN ('Low','Medium','High')),
  explanation TEXT
);

CREATE INDEX IF NOT EXISTS idx_reports_geo      ON reports(latitude, longitude);
CREATE INDEX IF NOT EXISTS idx_reports_status   ON reports(status, created_at);
CREATE INDEX IF NOT EXISTS idx_reports_reporter ON reports(reporter_hash, created_at);
CREATE INDEX IF NOT EXISTS idx_feedback_report  ON feedback(report_id);
CREATE INDEX IF NOT EXISTS idx_photos_sha       ON report_photos(sha256);
CREATE INDEX IF NOT EXISTS idx_hotspots_run     ON hotspots(run_id);
CREATE INDEX IF NOT EXISTS idx_audit_time       ON audit_log(created_at);
