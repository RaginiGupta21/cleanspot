# 🌿 CleanSpot: Community Cleanliness Intelligence Platform

Residents report garbage build-up, overflowing bins and improper dumping. CleanSpot turns those reports into an
**evidence-based, explainable ranking** of where attention is needed most, without ever implying that an authority
has acted.

> BSc Data Science portfolio project · Python · Streamlit · SQLite · Pandas · NumPy · scikit-learn · Plotly · Folium

<!-- Add screenshots to docs/ and link them here: ![Priority page](docs/priority.png) -->

## Features
| Page | What it does |
|---|---|
| Report an issue | Click-on-map location, category, severity guide, photo upload (EXIF/GPS stripped), duplicate warning |
| Issue tracker | Filter and search, status timeline, community feedback, explicit "No authority response recorded" |
| Cleanliness map | Severity-coloured markers, heatmap, priority hotspot circles |
| Priority rankings | Critical / High / Medium / Low ranking with score breakdown, confidence and plain-language explanation |
| Analytics | EDA, weekly trends with significance caveats, DBSCAN tuning (k-distance, eps grid), **model training results (ROC, calibration, importance)**, resolution times, data quality |
| Admin | Login, moderation queue, authority-response log (reference required), analytics re-run, weight sensitivity, **model training button**, CSV export |
| Methodology | Transparent scoring, limitations, privacy |

## Quick start
```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python scripts/create_admin.py <username>               # prompts for a password (min 10 chars)
streamlit run app.py
```
Try it with fake data (clearly flagged, hidden by default, toggle in the sidebar):
```bash
python scripts/seed_demo_data.py --reset
python scripts/run_analytics.py --synthetic
```
Set your pilot area in `config/settings.py` or with env vars `CLEANSPOT_LAT`, `CLEANSPOT_LON`, `CLEANSPOT_ZOOM`,
`CLEANSPOT_UTC_OFFSET_MIN`.

## Architecture
```
Streamlit pages (ui/)  ->  services/ (rules, privacy, images, workflow)  ->  db/repositories (SQL only)  ->  SQLite
                       \->  analytics/ (EDA, DBSCAN, priority, trends, pipeline)  reads data, writes snapshots
```
UI pages contain no SQL and no ML logic, so each layer is testable.

## Data science
- **Hotspots:** DBSCAN with the haversine metric (`eps` 75 m, `min_samples` 3), tuned with a k-distance plot and an
  eps grid, and **validated on synthetic data with planted hotspots** (recovery rate). Strays are kept as isolated reports.
- **Priority score:** `100 × (0.35·Severity + 0.25·Frequency + 0.20·Recency + 0.20·Feedback)`, each component 0..1,
  from open reports only. Log-damped frequency resists spam; recency uses a 7-day half-life.
- **Safeguards:** evidence-confidence rating (low confidence can't be Critical), weight-sensitivity analysis
  (Spearman rank stability), stored snapshots, explanation text per location.
- **Learned model (recurrence risk):** supervised model predicting whether a hotspot gets a new report within 7 days.
  Leak-free snapshots, **time-based split with a gap**, model chosen by cross-validation on train, one final test,
  compared with two baselines, shown in the app **only if it beats them**. On the demo data it does *not*, and the app says so
  (see `docs/MODEL_CARD.md`). Train it with `python scripts/train_model.py --synthetic`.
- **Trends:** weekly counts, rolling mean, linear slope with p-value, day/hour heatmap. The projection is shown only with 8+ weeks of data.

## Honest by design
- Platform status (`new / verified / resolved / rejected`) is separate from **authority responses**, which exist
  only when an admin logs one with a reference. Community "resolved" is labelled as such.
- Synthetic data is flagged `is_synthetic=1`, excluded from analytics by default and never gets authority responses.
- Bias is stated openly: few reports does not mean clean.

## Privacy
No accounts or names. Anonymous session token stored only as a salted HMAC. Photos re-encoded with metadata removed
and random file names. Public views and exports round coordinates (~11 m) and exclude reporter hashes. Emails and phone
numbers in descriptions are masked. Runtime data (`data/`) is git-ignored.

## Tests
```bash
python -m pytest -q        # 90 tests: DB constraints, privacy, images, workflow, rules, DBSCAN recovery, scoring, ML leakage checks, importer, UI smoke
```

## Documentation for your report and viva
| File | What it is |
|---|---|
| `docs/PROJECT_REPORT.md` | full report: problem, methods, worked examples, results, testing, limitations |
| `docs/VIVA_QA.md` | 40+ likely viva questions with model answers |
| `docs/DATA_DICTIONARY.md` | every table, column and ML feature |
| `docs/MODEL_CARD.md` | auto-generated results of the ML model |
| `docs/PRESENTATION_OUTLINE.md` | 12-slide outline and demo script |

## Data: synthetic vs real
The repo ships with a **realistic synthetic generator** (dynamic hotspots, clean-ups, reporting bias) so everything can be tested and
validated. All results in `docs/` come from it and are labelled as such. For genuine data:
1. Run a pilot collection (below), and/or
2. Import a city's public complaints CSV into a **separate** folder with `scripts/import_csv.py` (see its docstring), then
   `CLEANSPOT_DATA_DIR=data_public python scripts/train_model.py`.

## Collecting genuine data (recommended for a credible project)
1. Pick a small pilot area (campus, hostel zone, a few neighbourhoods).
2. Run a 2-week collection drive with 10-20 classmates. Aim for 150-300 real reports. Photograph issues, not people.
3. Moderate reports in Admin, re-run analytics, then recalibrate the level thresholds in `config/settings.py` on the real score distribution.
4. Run both notebooks and commit them with outputs; write up findings and limitations.

## Deployment note
Streamlit Community Cloud has an ephemeral disk, so SQLite and uploads are wiped on restart. For a real pilot use a
persistent host (Hugging Face Spaces with persistent storage, a small VM) or run locally and back up `data/`.

## Limitations
Weights are expert judgement, not learned from outcomes. Anonymous tokens are per browser session (limits casual abuse,
isn't identity). Reporting is uneven across areas. Optional future work: photo-based severity sanity check, per-ward normalisation.

## Git workflow
`./scripts/git_phase.sh init`, then run phases `0` to `12` on separate days, pushing after each.
