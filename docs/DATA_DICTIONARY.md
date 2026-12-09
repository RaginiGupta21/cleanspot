# Data dictionary

## Table `reports`
| Column | Type | Meaning |
|---|---|---|
| id | integer | internal key |
| public_id | text | e.g. `CS-7K3Q9A`, shown to users |
| category | text | garbage_accumulation, overflowing_bin, illegal_dumping, other |
| description | text | optional free text (PII masked) |
| severity | int 1-4 | 1 Minor, 2 Moderate, 3 Serious, 4 Severe |
| latitude, longitude | real | exact position (rounded to ~11 m in public views) |
| location_label | text | optional landmark |
| status | text | new, verified, resolved, rejected (platform lifecycle only) |
| resolution_source | text | community or admin (only when resolved) |
| reporter_hash | text | salted HMAC of an anonymous session token (not an identity) |
| is_synthetic | 0/1 | 1 = generated demo data |
| created_at, updated_at, resolved_at | text (UTC) | timestamps |

## Other tables
| Table | Purpose |
|---|---|
| report_photos | file name (random UUID), SHA-256 of original, kind before/after |
| feedback | one changeable vote per anonymous reporter per report: still_there, also_seen, looks_cleaned, not_an_issue |
| status_history | every status change with actor (system, community, admin) and note |
| authority_responses | official responses with a mandatory reference: forwarded, acknowledged, action_reported, cleared_confirmed; stores who (user id), their role and organisation at the time |
| users | accounts: username (case-insensitive unique), PBKDF2 password hash, role (citizen, analyst, authority, admin), display name, organisation, active flag, must-change-password flag, recovery-code hash, failed-login counter, lock time, created by, timestamps |
| audit_log | append-only record of sensitive actions: actor id/name/role, action, target, detail, time |
| analytics_runs | each run: algorithm, parameters, number of reports, clusters, noise ratio, silhouette |
| hotspots | per run: cluster label (-1 = isolated), landmark label, centroid, radius, counts, trend, optional recurrence risk |
| hotspot_members | which reports belong to which hotspot in a run |
| priority_scores | score, level, four components, confidence, explanation text |

## Priority-score components (0 to 1)
severity, frequency, recency, feedback: see PROJECT_REPORT.md Section 7.3.

## Recurrence-model features (per hotspot per snapshot, past only)
| Feature | Meaning |
|---|---|
| n_total | all reports ever made at this hotspot |
| n_open | reports still open |
| n_reporters | distinct anonymous reporters |
| mean_sev, max_sev | severity of open reports |
| n_last7, n_last14, n_last28 | new reports in the last 7/14/28 days |
| n_prev14 | new reports 14-28 days ago |
| rate_per_day | average reports per day since the first report |
| days_since_last | days since the latest report |
| days_since_resolved | days since a report here was resolved (365 = never) |
| mean_open_age | mean age of open reports (days) |
| net_feedback | confirmations minus denials as of the snapshot |
| share_resolved | share of reports already resolved |
**Label:** 1 if any new report appears within the hotspot radius during the following 7 days, else 0.
**Baseline score:** the priority score at the snapshot (used only as a baseline, not a model input).
