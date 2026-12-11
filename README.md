# CleanSpot: Community Cleanliness Intelligence Platform

Residents report garbage build-up, overflowing bins and improper dumping. CleanSpot turns those reports into an
**evidence-based, explainable ranking** of where attention is needed most, with separate, secure access for citizens,
government staff, analysts and administrators, and without ever implying that an authority has acted.

> BSc Data Science portfolio project. Python, Streamlit, SQLite, Pandas, NumPy, scikit-learn, Plotly, Folium.

<!-- Add screenshots to docs/img/ and link them here -->

## Features
| Area | What it does |
|---|---|
| Report an issue | Find the place by **typed address**, by pin on the map, or by coordinates. Category, severity guide, photo (GPS stripped), duplicate warning |
| Issue tracker | Search and filter, status timeline, community confirmation, clear "No authority response recorded" |
| Cleanliness map | Severity-coloured markers, heatmap, priority hotspot circles |
| Priority rankings | Critical / High / Medium / Low with score breakdown, confidence and plain-language explanation |
| Analytics (staff) | EDA, trends, DBSCAN tuning, **model training results**, data quality, operations (recompute, train, export) |
| Authority portal (government) | Priority queue; record official responses with a mandatory reference |
| Administration (admin) | Moderation, forwarding record, user management, audit log |
| How it works | In-app guide for first-time users, with a section per role |
| Guided tour | On first use of each page the screen is dimmed and the box to click is highlighted, step by step; replay any time from the sidebar |

## Who can do what
Guests and citizens report and confirm. **Analysts** analyse and export. **Government accounts** record official responses.
**Administrators** moderate and manage accounts. Staff accounts cannot report or vote (separation of duties), only government accounts
can record acknowledged or action taken, and an administrator can only record "forwarded". Authentication, authorisation, lockout,
recovery and the audit log are described in `docs/ACCESS_CONTROL.md`.

## Quick start
```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python scripts/create_user.py <username> --role admin   # first administrator (password is prompted, 12+ characters)
streamlit run app.py
```
For a ready-made demo with fake data and one account per role, follow `docs/DEMO_GUIDE.md`:
```bash
python scripts/seed_demo_data.py --reset && python scripts/create_demo_users.py
python scripts/train_model.py --synthetic && python scripts/run_analytics.py --synthetic
```
Set your pilot area with env vars `CLEANSPOT_LAT`, `CLEANSPOT_LON`, `CLEANSPOT_ZOOM`, `CLEANSPOT_UTC_OFFSET_MIN`.

### Address search
Uses OpenStreetMap Nominatim (free, needs internet). Please set `CLEANSPOT_CONTACT` to your email or repo URL (required by the usage
policy) and optionally `CLEANSPOT_COUNTRY` (for example `in`). Requests are limited to one per second, cached and restricted to the pilot area.
Switch it off with `CLEANSPOT_GEOCODER=off`; the map and coordinate options keep working.

## Architecture
```
Streamlit pages (ui/) -> services/ (rules, privacy, images, auth, RBAC, geocoding) -> db/repositories (SQL only) -> SQLite
                     \-> analytics/ (EDA, DBSCAN, priority, trends, recurrence model, pipeline) -> stored snapshots
```
Pages contain no SQL and no ML code. Permission checks live in the service layer, so hiding a button is never the only protection.

## Data science
- **Hotspots:** DBSCAN with the haversine metric (eps 75 m, min_samples 3), tuned with a k-distance plot and eps grid, validated on synthetic data with planted hotspots.
- **Priority score:** `100 x (0.35 Severity + 0.25 Frequency + 0.20 Recency + 0.20 Feedback)`, each part 0 to 1, open reports only; confidence rating caps thin evidence below Critical; weight-sensitivity analysis.
- **Learned model (recurrence risk):** will a hotspot get a new report within 7 days? Leak-free snapshots, time-based split with a gap, model chosen by cross-validation on train, one final test, compared with two baselines, and shown in the app only if it beats the better baseline by a clear margin. On the reference data it does not (the advantage is within noise); see `docs/MODEL_CARD.md`.
- **Trends:** weekly counts, rolling mean, slope with p-value, day-by-hour pattern; projections only with enough data.

## Honest by design
Platform status is separate from official action. Synthetic data is flagged `is_synthetic=1`, hidden by default and never gets authority
responses. Bias is stated openly: few reports does not mean clean. Results in `docs/` come from synthetic data and are labelled so.

## Privacy
No names or emails. Guests are identified only by a salted hash of a session token; citizen accounts need just a username and password.
Photos are re-encoded without metadata and renamed. Public views and exports round coordinates (about 11 m) and never include reporter identifiers.
Emails and phone numbers in free text are masked. Runtime data (`data/`) is git-ignored.

## Documentation (for your report and viva)
| File | Content |
|---|---|
| `docs/HANDS_ON_WALKTHROUGH.md` | **start here to test it yourself**: 60-minute from-scratch exercise that creates every kind of record, with expected results and screenshots |
| `docs/GITHUB_GUIDE.md` | what to push and what never to push, pre-push checks, what to do after a mistake |
| `docs/USER_GUIDE.md` | step-by-step guide for every kind of user |
| `docs/DEMO_GUIDE.md` | 10-minute scripted demo with demo accounts |
| `docs/ACCESS_CONTROL.md` | authentication, authorisation, permission matrix, threats |
| `docs/PROJECT_REPORT.md` | full report with methods, worked example, results, testing, limitations |
| `docs/VIVA_QA.md` | 50+ likely questions with answers |
| `docs/DATA_DICTIONARY.md` | tables, columns, ML features |
| `docs/MODEL_CARD.md` | auto-generated ML results |
| `docs/PRESENTATION_OUTLINE.md` | slide outline and demo script |

## Tests
```bash
python -m pytest -q      # 120+ tests: database, privacy, images, rules, DBSCAN, scoring, ML leakage, authentication, authorisation, geocoding, migration, UI
```

## Real data
1. Run a 2-week pilot (10-20 classmates, 150-300 reports; photograph issues, not people), moderate in Administration, recalibrate thresholds.
2. Or import a city's public complaints CSV into a separate folder with `scripts/import_csv.py`, then train with `CLEANSPOT_DATA_DIR=data_public python scripts/train_model.py`.

## Deployment note
Streamlit Community Cloud has an ephemeral disk, so SQLite and uploads are wiped on restart. Use a persistent host or run locally and back up `data/`.
Sessions are per browser tab (a refresh signs you out). For production put the app behind HTTPS and single sign-on.

## Limitations
Weights are expert judgement. Reporting is uneven across areas. Anonymous guest tokens are per session. No multi-factor authentication or email verification.
The map and address search load from the internet. Address search depends on a third-party service. SQLite suits a pilot, not a city.

## What must never be pushed to GitHub
Data and secrets stay local: any `data/` or `data_*/` folder, `*.db` files, `.salt`, `uploads/`, `exports/`, `.env` and key files,
`.streamlit/secrets.toml`, virtual environments, caches, editor settings, logs and `.zip` copies. The `.gitignore` covers all of these,
`scripts/check_before_push.py` verifies it, and `scripts/git_phase.sh` runs that check before every commit. Full list and reasons: `docs/GITHUB_GUIDE.md`.

## Git workflow
`./scripts/git_phase.sh init`, then run phases `0` to `12` on separate days, pushing after each.
