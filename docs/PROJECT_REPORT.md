# CleanSpot: Community Cleanliness Intelligence Platform
### Project report (BSc Data Science)

> All numbers in this report come from a real run of the code in this repository on **synthetic, clearly flagged data**
> (see Section 6) generated with a **fixed anchor date** so you can reproduce them exactly (Appendix A). They demonstrate that the
> methods work. They are not evidence of accuracy on real communities. Replace them with your own results once you have real reports (Section 6.2).

---

## 1. Abstract
CleanSpot lets residents report garbage accumulation, overflowing dustbins and improper dumping with a photo, a severity
rating and a map location. It stores reports privately, clusters them into geographic hotspots with DBSCAN, scores each
hotspot with an explainable priority formula (severity, frequency, recency, community feedback), and ranks locations as
Critical, High, Medium or Low. A supervised model additionally estimates whether a hotspot will receive new reports in the
next 7 days; it is compared against baselines and used only if it beats them. The system never implies that an authority has
acted: authority responses exist only when a moderator logs one with a reference.

## 2. Problem statement and objectives
**Problem.** Municipal teams receive scattered complaints with no consistent way to see which places need attention first.
Residents cannot tell whether a problem was seen by others, and "nothing happened" is often wrongly read as "someone is dealing with it".

**Objectives**
1. Collect structured, privacy-preserving community reports.
2. Detect geographic hotspots without knowing their number in advance.
3. Rank locations with a transparent score that decision-makers can audit.
4. Test, with proper train/test discipline, whether future recurrence can be predicted.
5. Be honest: separate community evidence from authority action; label synthetic data; state limitations.

## 3. Scope and users
Residents (report, confirm), moderators (verify, log authority responses, re-run analytics), and analysts/authorities
(read rankings and trends). One pilot area, one SQLite database, no accounts.

## 4. Background and methods used
- **DBSCAN** (Ester, Kriegel, Sander & Xu, 1996): density-based clustering that needs no number of clusters, finds arbitrary shapes and marks isolated points as noise.
- **Haversine distance**: great-circle distance on a sphere, correct for latitude/longitude.
- **Exponential decay** for recency (half-life): recent reports matter more, smoothly.
- **Logistic regression, random forest, gradient boosting** (scikit-learn, Pedregosa et al., 2011) for the recurrence model.
- **ROC-AUC, average precision, Brier score, calibration, permutation importance** for evaluation.

## 5. System architecture
```
Streamlit pages (ui/) -> services/ (rules, privacy, images, workflow) -> db/repositories (SQL only) -> SQLite
                     \-> analytics/ (EDA, DBSCAN, priority, trends, recurrence model, pipeline) -> snapshots in SQLite
```
Pages hold no SQL or ML code. Rules such as rate limits, duplicate checks and status transitions live in `services/`. Every
analytics run is stored (`analytics_runs`, `hotspots`, `priority_scores`), so any ranking can be reproduced and audited.

### Database (SQLite, 10 tables)
`reports`, `report_photos`, `feedback` (one changeable vote per anonymous reporter per report), `status_history`,
`authority_responses`, `admins`, `analytics_runs`, `hotspots`, `hotspot_members`, `priority_scores`. Key design choices:
- `status` (new/verified/resolved/rejected) is the lifecycle **on the platform**. Authority action lives in a separate table and can only be created by an admin with a reference.
- CHECK constraints, foreign keys with cascades, parameterised SQL, WAL mode.
- `reporter_hash` is a salted HMAC of an anonymous session token, used only for rate limits and vote de-duplication.

## 6. Data strategy
### 6.1 What is in the repository today
No real community data exists yet, so development uses a **synthetic generator** (`analytics/synthetic.py`). It is flagged
`is_synthetic=1`, hidden from analytics by default, and never receives authority responses. It is deliberately dynamic:

| Real-world behaviour | How the generator mimics it |
|---|---|
| Some places are chronic, some emerge, some fade, some flicker | Four site types with different report-rate curves over time |
| Clean-ups happen | Periodic clean-ups resolve ~90% of open reports and suppress new ones for a week |
| Piles get worse if ignored | Severity rises with days since the last clean-up |
| Weekend and rush-hour peaks | Weekend multiplier; morning and evening hour distribution |
| A few people report most | Zipf-like reporter weights |
| Some areas report more | Per-site reporting multiplier (0.7, 1.0, 1.5): volume is not the same as waste |
| One-off strays | 120 scattered isolated reports |

The reference world (seed 42, anchor date 2026-06-30) has 24 sites, 240 days, 892 reports (863 after removing rejected), 60 anonymous reporters and 1,821 votes. 732 of the 863 are resolved by the end of the window because periodic clean-ups resolve most open reports. **Why an anchor date?** The generator places events relative to a calendar, so the weekday pattern shifts if you generate data on a different day, which changes results slightly. Fixing the anchor makes every number here exactly reproducible.

### 6.2 Getting real data (recommended)
1. **Pilot collection:** choose a campus or neighbourhood; recruit 10-20 classmates for 2 weeks; aim for 150-300 reports; photograph issues, not people.
2. **Public records for method validation:** download a city's open-data waste/sanitation complaints CSV and load it with `scripts/import_csv.py` into a **separate** data folder. These records have no severity, so only the geographic and temporal methods are meaningful on them. This is real data, but it is not community reports on this platform; say so in your report.
3. Train on real data with `python scripts/train_model.py` (it refuses to train unless there are enough examples).

### 6.3 Quality controls
Bounding box, per-reporter daily limit, global hourly limit, same-reporter duplicate block (30 m, same category, 48 h),
SHA-256 photo reuse check, moderation queue, data-quality panel (reporter concentration, photo share, verification share, window length).

## 7. Methodology
### 7.1 Exploratory data analysis
Category mix, severity distribution, status funnel, severity by category, day-of-week by hour heatmap (local time),
weekly counts with 4-week rolling average, resolution-time distribution.

### 7.2 Hotspot detection (DBSCAN)
Coordinates in radians; `eps = 75 m / 6,371,000 m`; `min_samples = 3`; metric `haversine`. Isolated reports (label -1) are kept and ranked individually.
**Parameter choice** is supported by a k-distance plot and an eps grid (Analytics > Hotspot detection):

| eps (m) | clusters | noise | silhouette |
|---|---|---|---|
| 30 | 23 | 16.2% | 0.954 |
| 50 | 24 | 13.7% | 0.953 |
| 75 | 24 | 13.4% | 0.953 |
| 100 | 24 | 13.0% | 0.951 |
| 150 | 26 | 11.5% | 0.945 |
| 200 | 28 | 10.4% | 0.935 |

The number of clusters is stable between 50 and 100 m, so 75 m sits in a plateau. At 150 to 200 m, clusters start splitting, so the
result becomes parameter-dependent. **Validation:** on 10 fresh synthetic worlds (about 20 detectable planted hotspots each) DBSCAN recovered 100% of
planted centres within 100 m at eps 50, 75 and 100. **Caution:** silhouette ≈ 0.95 is unusually high because synthetic sites are tight (σ ≈ 22 m) and
at least 300 m apart. Real data will be messier.

### 7.3 Priority score (explainable, rule-based)
For each hotspot, using its **open** reports:

`Score = 100 × (0.35·Severity + 0.25·Frequency + 0.20·Recency + 0.20·Feedback)`

| Component | Definition |
|---|---|
| Severity | 0.6 × mean + 0.4 × max of (severity − 1)/3 |
| Frequency | log(1 + open reports in last 30 days) / log(1 + 10), capped at 1 |
| Recency | mean of exp(−ln 2 · age_days / 7) |
| Feedback | clip(net confirmations / 5, 0, 1) (still there/also seen = +1, looks cleaned/not an issue = −1) |

Levels: Critical ≥ 75, High ≥ 55, Medium ≥ 35, Low otherwise. **Confidence** (Low/Medium/High) comes from independent reporters
and moderator verification; **low confidence cannot be Critical**.

**Worked example.** A location has 6 open reports with severities [3, 4, 2, 3, 3, 4], ages [1, 2, 4, 6, 9, 12] days, net feedback +3, 4 reporters, 2 verified.
- Severity: mean of (s−1)/3 = 0.722, max = 1.0, so 0.6×0.722 + 0.4×1.0 = **0.833**
- Frequency: ln(7)/ln(11) = **0.812** (all 6 reports are within 30 days)
- Recency: average of the six decay values = **0.611**
- Feedback: 3/5 = **0.600**
- Score = 100 × (0.35×0.833 + 0.25×0.812 + 0.20×0.611 + 0.20×0.600) = 29.2 + 20.3 + 12.2 + 12.0 = **73.7**, so **High** (Critical starts at 75), confidence High.

**Sensitivity analysis** (Admin page): each weight is shifted ±10 points (others rescaled); Spearman rank correlation and top-5 overlap measure ranking stability.
The weights are expert judgement, not learned. That is stated openly.

### 7.4 Trend analysis
Weekly counts, rolling mean, linear slope with p-value (only with ≥ 4 weeks), projection (only with ≥ 8 weeks). On the reference world the weekly trend
is flat (slope -0.06 reports/week, p = 0.63, 36 weeks), which is the correct reading: the generator has no overall growth.
The page warns that a rising count can mean more users, not more litter.

### 7.5 Recurrence-risk model (the supervised-learning part)
**Question:** will a new report appear within 7 days near an established hotspot?
**Why it is useful:** it separates "needs attention now" (priority score) from "will keep coming back" (recurrence), which affects whether a one-off clean-up is enough.

**Pipeline** (`analytics/recurrence.py`)
1. *Snapshots* every 3 days. At each snapshot date `t`, DBSCAN is run only on reports created on or before `t`.
2. *Features* per hotspot from the past only (15): total reports, open reports, distinct reporters, mean/max severity, reports in last 7/14/28 days, previous-14-day count, daily rate, days since last report, days since last resolution, mean open age, net feedback, share resolved.
3. *Label* = 1 if any report created in `(t, t+7d]` lies within the hotspot radius (at least eps).
4. *Split by time* with a 7-day gap (train labels never overlap the test period). Random splitting would leak the future.
5. *Baselines* (no training): (a) the priority score alone, (b) recent activity count.
6. *Models:* regularised logistic regression, random forest, gradient boosting. **Selection uses 3-fold expanding-window cross-validation on the training period only.**
7. *Evaluation once* on the untouched test period: ROC-AUC, average precision, Brier score, calibration, permutation importance.
8. *Deployment gate:* the model's output appears in the app only if it beats chance (AUC >= 0.60) **and the better baseline by at least 0.03 AUC**, and only on the same kind of data it was trained on (a synthetic-trained model never scores real data).

**Data (reference world):** 1,443 examples (train 891, test 480) from 69 snapshots; positive rate 57% in train, 43% in test.

**Results on the test period**

| Model | CV ROC-AUC (train) | Test ROC-AUC | Test avg. precision | Brier |
|---|---|---|---|---|
| Baseline: priority score | n/a | 0.670 | 0.552 | n/a |
| Baseline: recent activity | n/a | 0.713 | 0.608 | n/a |
| Logistic regression | 0.654 ± 0.030 | 0.756 | 0.667 | 0.202 |
| Random forest | 0.655 ± 0.034 | 0.775 | 0.695 | 0.203 |
| Gradient boosting (selected by CV) | 0.665 ± 0.029 | 0.728 | 0.672 | 0.210 |

**Robustness (5 fresh synthetic worlds, same anchor; mean ± sd of test ROC-AUC):** priority score 0.687 ± 0.073 · recent activity 0.750 ± 0.038 ·
logistic regression 0.753 ± 0.062 · random forest 0.765 ± 0.069 · gradient boosting 0.755 ± 0.081.

**Interpretation (important for your viva).**
- All three models are clearly above chance (0.5) and above the priority score. The selected model (gradient boosting, chosen by cross-validation, not by test score) beats the recent-activity baseline by 0.015 AUC on the reference world.
- Across five fresh worlds the learned models average 0.75 to 0.77 against 0.750 for the baseline, and the spread between worlds is 0.04 to 0.08. **The advantage over a one-line "recent activity" rule is therefore within noise.** The deployment gate requires a margin of 0.03, so the model is **not used** in the rankings. The rule was added after seeing this variability; without it the model would have been shown, and that would have overstated the evidence.
- The **priority score is a weaker predictor of recurrence** than recent activity. That is expected: it was designed to say how much attention a place needs now (severity, evidence), not whether reports will continue.
- Calibration is reasonable in the middle of the range but the model is not perfectly calibrated (see `docs/MODEL_CARD.md`). The strongest features are the report rate (`rate_per_day`) and `n_last28`.
- Process notes: (1) after a first run the generator was scaled up and models were regularised because of class imbalance and unstable cross-validation; (2) three features were added from domain reasoning; (3) the generator was found to depend on the calendar date, so a fixed anchor date was added for reproducibility; (4) the 0.03 margin was added after observing seed-to-seed noise. Some test scores were seen before changes (1) to (4), so the original test period is not perfectly pristine; the fresh-seed check is the cleaner evidence.

### 7.6 Accounts, authentication and authorisation
Detailed design is in `docs/ACCESS_CONTROL.md`. In short:
- **Roles:** guest, citizen (optional account), analyst, government authority and administrator. Each has a separate permission set (a role-based access control matrix in `services/rbac.py`).
- **Authentication:** username and password (PBKDF2-HMAC-SHA256, 200,000 iterations, per-user salt). Failed attempts are counted per account and lock it for 15 minutes after 5. Sessions end after 30 minutes idle. Citizens have no email, so a one-time recovery code is shown at sign-up for password reset; staff passwords are reset by an administrator. Admin-created accounts get a temporary password that must be changed at first sign-in.
- **Authorisation:** enforced in the service layer (`require()`), plus hidden navigation and page guards (defence in depth).
- **Separation of duties:** staff cannot report or vote; only government accounts can record that an authority acknowledged or acted; an administrator may only record "forwarded".
- **Audit log:** sign-ins, failures, lockouts, moderation, account changes, analytics runs, exports and official responses.

## 8. Testing
Automated tests (`python -m pytest -q`, 120+):

| Area | Examples |
|---|---|
| Database | CHECK constraints, unique IDs, rollback on error, cascade deletes, radius search |
| Privacy | token hashing and salt, coordinate rounding, email/phone redaction |
| Images | EXIF removal, resize, rejection of fake/empty/oversized/GIF files, random names, path traversal |
| Rules | validation, bounding box, daily limit, same-reporter duplicate block, photo reuse, voting, community resolution without implying authority action, auth |
| Workflow | allowed and forbidden status transitions |
| Hotspots | planted-hotspot recovery, noise handling, tiny/empty inputs |
| Priority | exact component values, half-life, log damping and caps, monotonicity, threshold boundaries, single report never Critical, explanation never claims action, sensitivity stability |
| Recurrence model | features use only the past, label correctness on a hand-built case, time split has a gap, refuses tiny data, selection ignores test set, scope gate, model card |
| Authentication | register/login, generic errors, lockout (persisted), password and username policy, recovery code (one-time, rotating), forced password change, deactivation |
| Authorisation | permission matrix by role, separation of duties, admin cannot forge authority action, service-level checks, unauthorised page access blocked |
| Address search | parsing, pilot-area bounding, caching, error handling, switched-off mode (mocked service) |
| Migration | old databases (admins table) upgrade without data loss |
| UI | every page loads empty and with data for the right role; restricted pages block other roles; ML tab and risk column render |

## 9. Privacy, ethics and responsible design
No names, emails or accounts. Photos re-encoded without metadata and renamed randomly. Public views and exports round coordinates to ~11 m
and never include reporter identifiers. Emails and phone numbers in free text are masked. Synthetic data is labelled everywhere.
Rankings are described as "evidence of need", never "action taken". Bias is stated: few reports does not mean clean.

## 10. Limitations
1. All reported results are on synthetic data.
2. Priority weights are expert judgement, not learned from outcomes; there is no ground truth for "true priority".
3. Reporting bias: busy or well-connected areas report more.
4. Anonymous tokens last one browser session; they limit casual abuse but are not identity checks.
5. The recurrence label mixes real recurrence with reporting behaviour.
6. SQLite and local files suit a pilot, not a city-scale deployment.
7. "Resolved" means resolved on the platform, not confirmed by an authority.

## 11. Future work
Collect and analyse a real pilot; per-ward normalisation of reporting rates; calibrate thresholds with authority feedback; photo-based severity
sanity check; scheduled analytics runs; persistent hosting; accessibility and multilingual UI.

## 12. Conclusion
CleanSpot delivers a complete, tested reporting and prioritisation platform whose priority scores are transparent and whose learned component is
evaluated honestly. A key finding is that on this data a simple recent-activity signal matches the learned model, and the system is built to say so
instead of showing an unproven prediction.

## Appendix A: how to reproduce every number
```bash
CLEANSPOT_DATA_DIR=data_ref python scripts/seed_demo_data.py --reset --anchor-date 2026-06-30
CLEANSPOT_DATA_DIR=data_ref python scripts/train_model.py --synthetic        # writes docs/MODEL_CARD.md
CLEANSPOT_DATA_DIR=data_ref python scripts/run_analytics.py --synthetic
python -c "from analytics import recurrence as R; print(R.evaluate_across_seeds().groupby('model').test_auc.agg(['mean','std']))"
python -m pytest -q
```
Notebooks: `notebooks/01_eda.ipynb`, `02_hotspot_clustering.ipynb`, `03_recurrence_model.ipynb`.

## Appendix B: file map
| File / folder | Purpose |
|---|---|
| `app.py` | entry point and navigation |
| `config/settings.py` | every tunable number |
| `db/schema.sql`, `connection.py`, `migrations.py` | database |
| `db/repositories/` | SQL only (reports, feedback, admin, snapshots) |
| `services/` | privacy, images, report rules, geocoding (address search), authentication, authorisation (RBAC), user admin, moderation, analytics operations, export, model-card writer |
| `analytics/synthetic.py` | realistic synthetic world |
| `analytics/quality.py`, `eda.py`, `trends.py` | data quality, EDA, trends |
| `analytics/hotspots.py` | DBSCAN, tuning, validation |
| `analytics/priority.py` | explainable score, confidence, sensitivity |
| `analytics/recurrence.py` | recurrence model (features, dataset, split, training, evaluation) |
| `analytics/pipeline.py` | cluster, score, store snapshot |
| `ui/pages/` | the eleven pages (public, staff and account) |
| `scripts/` | seed, run analytics, train model, import CSV, create user / demo users, export, git helper |
| `tests/` | 120+ tests |
| `notebooks/` | EDA, clustering, model training |
| `docs/` | report, viva Q&A, user guide, demo guide, access-control design, data dictionary, model card, slide outline |
