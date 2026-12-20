# CleanSpot

**Report garbage problems in your neighbourhood. See which places need attention first, and why.**

![Python](https://img.shields.io/badge/python-3.11%2B-3776AB)
![Built with Streamlit](https://img.shields.io/badge/built%20with-Streamlit-FF4B4B)
![scikit-learn](https://img.shields.io/badge/ML-scikit--learn-F7931E)
![Tests](https://img.shields.io/badge/tests-200%2B%20passing-2EA44F)

**[Open the live demo](https://cleanspot-target.streamlit.app/)** (uses synthetic demo data, resets when the app restarts)

<p align="center"><img src="docs/screenshots/home.jpg" alt="CleanSpot home page" width="92%"></p>

CleanSpot is a community cleanliness platform. Residents report overflowing bins, garbage build-up and illegal dumping from their phone.
The platform groups nearby reports into **hotspots**, gives each one a **transparent priority score**, and ranks them Critical, High,
Medium or Low, so limited clean-up effort goes where the evidence is strongest.

It was built as a Data Science portfolio project, with three promises:

- **Explainable.** Every score shows exactly how it was built. There are no black boxes.
- **Honest.** A high priority never implies that anyone has acted. Official action appears only when a government account records it, with a reference.
- **Private.** No names or emails. Photo location data is removed. Citizens can report without an account.

---

## See it in action

<p align="center"><img src="docs/screenshots/tour.gif" alt="Guided tour of CleanSpot" width="80%"></p>
<p align="center"><em>New visitors get a guided tour that highlights the boxes to click, one step at a time.</em></p>

<table>
<tr>
<td width="50%" valign="top"><img src="docs/screenshots/report.jpg" alt="Report an issue"><br><b>1. Report in about a minute</b><br>Find the place by typing an address, clicking the map, or pasting coordinates. No account needed.</td>
<td width="50%" valign="top"><img src="docs/screenshots/priority.jpg" alt="Priority rankings"><br><b>2. See what needs attention first</b><br>Locations ranked Critical to Low. Open any row to see how its score was built and how confident the evidence is.</td>
</tr>
<tr>
<td width="50%" valign="top"><img src="docs/screenshots/authority.jpg" alt="Authority portal"><br><b>3. Government staff respond on the record</b><br>A priority queue for officers. Every response needs a reference and is shown under the department's name.</td>
<td width="50%" valign="top"><img src="docs/screenshots/tracker.jpg" alt="Issue tracker with official response"><br><b>4. Everyone can follow a report</b><br>Status, timeline, community confirmations, and a plain "No authority response recorded" when nothing has happened.</td>
</tr>
<tr>
<td width="50%" valign="top"><img src="docs/screenshots/hotspots.jpg" alt="Hotspot detection"><br><b>5. Analysts tune the hotspot detection</b><br>DBSCAN clustering with a k-distance plot and a parameter table, so the settings are justified, not guessed.</td>
<td width="50%" valign="top"><img src="docs/screenshots/model.jpg" alt="Model training"><br><b>6. A learned model, honestly evaluated</b><br>Time-based split, baselines, ROC and calibration. The model is only used if it clearly beats simple rules.</td>
</tr>
<tr>
<td width="50%" valign="top"><img src="docs/screenshots/audit.jpg" alt="Audit log"><br><b>7. Administrators see who did what</b><br>Sign-ins, moderation, account changes and official responses are all written to an audit log.</td>
<td width="50%" valign="top"><img src="docs/screenshots/demo-accounts.jpg" alt="Demo accounts"><br><b>8. Try every role in the demo</b><br>The public demo lists one login per role, so you can see exactly what each kind of user can and cannot do.</td>
</tr>
</table>

<sub>Screenshots use the built-in synthetic demo data, which the app labels clearly with a yellow banner. The map page needs an internet connection to load its map tiles.</sub>

---

## How it works

| Step | What happens |
|---|---|
| **Report** | A resident marks the location, picks a category and severity, and optionally adds a photo. Photo metadata (including GPS) is stripped. |
| **Confirm** | Other people press *Still there* or *Looks cleaned*. Several independent "looks cleaned" votes mark a report resolved by the community. |
| **Cluster** | DBSCAN groups nearby reports into hotspots using real distances (haversine), without needing to know how many hotspots exist. |
| **Prioritise** | Each hotspot gets a score from 0 to 100 and a level. A moderator verifies reports, and government staff can record official responses. |

### The priority score

`Score = 100 x (0.35 Severity + 0.25 Frequency + 0.20 Recency + 0.20 Community feedback)`, using open reports only.

| Part | Idea | Weight |
|---|---|---|
| Severity | how bad the reports say it is (mean and worst case) | 35% |
| Frequency | how many recent reports, with diminishing returns so spam does not dominate | 25% |
| Recency | fresher reports count more (7-day half-life) | 20% |
| Community feedback | confirmations minus denials | 20% |

Levels: **Critical** 75 and above, **High** 55 and above, **Medium** 35 and above, otherwise **Low**. A **confidence** rating shows how much
independent evidence stands behind the score, and a location with thin evidence cannot be Critical. A weight-sensitivity check shows whether
the ranking would change if the weights were different.

---

## Who can do what

| Role | How they get an account | What they can do |
|---|---|---|
| **Guest or citizen** | none needed; citizen accounts are optional | report problems, confirm or dispute reports, follow reports |
| **Analyst** | created by an administrator | analytics, recompute hotspots, train the model, export anonymised data |
| **Government authority** | created by an administrator, with a department name | record acknowledgements and actions, always with a reference |
| **Administrator** | first one from the command line or host secrets | moderate reports, manage accounts, read the audit log |

Staff accounts cannot report or vote, only government accounts can record official action, and an administrator can only record that a report
was forwarded. Details of the authentication and authorisation design are in [docs/ACCESS_CONTROL.md](docs/ACCESS_CONTROL.md).

---

## Try it

### Option 1: the live demo
Open the demo link above. It is pre-filled with synthetic reports, and the sign-in page lists a demo login for every role.

| Role | Username | Password |
|---|---|---|
| Administrator | `demo_admin` | `Demo-Admin-2026!` |
| Government authority | `demo_authority` | `Demo-Authority-2026` |
| Analyst | `demo_analyst` | `Demo-Analyst-2026` |
| Citizen | `demo_citizen` | `Demo-Citizen-2026` |

These logins are public and exist only in the demo. It is shared, so other visitors may change things, and everything resets when the app restarts.
Please do not enter personal information.

### Option 2: run it on your computer
You need Python 3.11 or newer.
```bash
git clone https://github.com/YOUR-USERNAME/cleanspot.git
cd cleanspot
python -m venv .venv
.venv\Scripts\activate            # macOS / Linux:  source .venv/bin/activate
pip install -r requirements.txt
```
Start with demo data and one account per role:
```bash
# macOS / Linux
CLEANSPOT_DEMO=1 streamlit run app.py
# Windows PowerShell
$env:CLEANSPOT_DEMO="1"; streamlit run app.py
```

### Option 3: use it for real reports
Create the first administrator, then start the app with no demo data. Point it at your own area first (see the settings below).
```bash
python scripts/create_user.py owner_admin --role admin     # prompts for a password (12+ characters)
streamlit run app.py
```
Staff accounts are then created inside the app (Administration, then Users). Citizens can sign up on their own or simply report as guests.

---

## Deploy your own copy on Streamlit Community Cloud

1. Push this repository to GitHub.
2. Go to [share.streamlit.io](https://share.streamlit.io), sign in with GitHub, and choose **Create app**.
3. Pick your repository and the `main` branch, and set the main file to `app.py`.
4. Open **Advanced settings**, choose Python **3.11** (or newer), and paste your settings into **Secrets**:
   ```toml
   CLEANSPOT_DEMO = "1"
   CLEANSPOT_LAT = "19.0760"
   CLEANSPOT_LON = "72.8777"
   CLEANSPOT_ZOOM = "11"
   CLEANSPOT_CONTACT = "you@example.com"
   CLEANSPOT_COUNTRY = "in"
   ```
5. Press **Deploy**. The first start takes a few minutes while packages install, then the app seeds its demo data by itself.
6. Replace `YOUR-APP-NAME` in this README with your app's address.

**Important:** Streamlit Community Cloud keeps files on a temporary disk. Reports, accounts and photos are wiped whenever the app restarts or
goes to sleep, which is why the hosted version runs as a demo (synthetic data, photo upload switched off, public demo logins). For real community
reports, run it on a host with a persistent disk. On such a host, leave `CLEANSPOT_DEMO` unset and create the first administrator by setting
`CLEANSPOT_ADMIN_USER` and `CLEANSPOT_ADMIN_PASSWORD` as secrets (12+ characters; they are used only while no administrator exists).

---

<details>
<summary><b>Settings (environment variables or Streamlit secrets)</b></summary>

| Name | Purpose | Default |
|---|---|---|
| `CLEANSPOT_DATA_DIR` | folder for the database, photos, privacy salt and models | `data` |
| `CLEANSPOT_LAT`, `CLEANSPOT_LON` | centre of your pilot area (reports must be within about 27 km) | Delhi |
| `CLEANSPOT_ZOOM` | map zoom | `13` |
| `CLEANSPOT_UTC_OFFSET_MIN` | local time offset for time-of-day charts | `330` |
| `CLEANSPOT_GEOCODER` | `nominatim` for address search, or `off` | `nominatim` |
| `CLEANSPOT_CONTACT` | your email or repository URL, required by the free address service | none |
| `CLEANSPOT_COUNTRY` | restrict address search to a country code such as `in` | none |
| `CLEANSPOT_DEMO` | `1` turns on public demo mode | off |
| `CLEANSPOT_ADMIN_USER`, `CLEANSPOT_ADMIN_PASSWORD` | first administrator for hosts without a terminal | none |
| `CLEANSPOT_ENV` | `production` makes demo accounts and demo mode impossible | `development` |

Never commit real secrets. A template is in `.env.example`.
</details>

<details>
<summary><b>Project structure</b></summary>

```
app.py                  entry point and role-based navigation
config/                 settings, hosted-secrets bridge
db/                     SQLite schema, migrations, repositories (SQL only)
services/               rules: reporting, privacy, images, authentication, access control, address search, moderation
analytics/              EDA, DBSCAN hotspots, priority score, trends, recurrence model, pipeline, synthetic data
ui/                     pages and reusable components (theme, tour, maps, location picker)
scripts/                create users, seed demo data, train model, run analytics, import public records, export
tests/                  automated tests
notebooks/              EDA, clustering experiments, model training
docs/                   report, access-control design, data dictionary, model card, screenshots
```
Pages contain no SQL and no machine-learning code, and permission checks live in the service layer, so hiding a button is never the only protection.
</details>

<details>
<summary><b>Tech stack</b></summary>

| Area | Tools |
|---|---|
| App | Python, Streamlit |
| Data | SQLite, Pandas, NumPy |
| Machine learning | scikit-learn (DBSCAN, logistic regression, random forest, gradient boosting), SciPy |
| Charts and maps | Plotly, Folium, streamlit-folium |
| Images | Pillow (validation, EXIF removal, resizing) |
| Tests | pytest, Streamlit AppTest |
</details>

---

## Run the tests
```bash
pip install -r requirements-dev.txt
python -m pytest -q
```
Over 200 tests cover the database, privacy, image handling, reporting rules, clustering, scoring, the machine-learning pipeline (including
checks that features use only past data), authentication, access control, address search and every page of the interface. They pass on Python 3.11 and 3.13.

## More documentation
| File | Content |
|---|---|
| [docs/PROJECT_REPORT.md](docs/PROJECT_REPORT.md) | methods, a worked scoring example, results, testing, limitations |
| [docs/ACCESS_CONTROL.md](docs/ACCESS_CONTROL.md) | authentication, authorisation, permission matrix, threats |
| [docs/DATA_DICTIONARY.md](docs/DATA_DICTIONARY.md) | tables, columns and machine-learning features |
| [docs/MODEL_CARD.md](docs/MODEL_CARD.md) | results of the recurrence model (trained on synthetic data) |

## Privacy and limits
- No names, emails or phone numbers are collected. Guests are identified only by a salted hash of a session token.
- Public pages show coordinates rounded to about 11 m. Exports never include reporter identifiers.
- The priority weights are expert judgement, not learned from outcomes. Areas that report more are not necessarily dirtier.
- Results in `docs/` come from synthetic data and show that the methods work, not how accurate they are on real communities.
- Sign-in lasts for one browser tab. For a real deployment, add HTTPS, single sign-on and multi-factor authentication.

## Author
Built by **YOUR NAME** as a BSc Data Science project. Feedback and questions are welcome through GitHub issues.
