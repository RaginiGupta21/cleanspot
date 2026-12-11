# Demo guide (for your viva or presentation)

Want to **create your own records and test everything yourself** instead? Follow `docs/HANDS_ON_WALKTHROUGH.md` (from scratch, with expected results).

A 10-minute walkthrough that shows every role, with what to say and what you should see.

## 0. Setup (once, about 3 minutes)
```bash
pip install -r requirements.txt
python scripts/seed_demo_data.py --reset          # about 900 synthetic reports (flagged as demo data)
python scripts/create_demo_users.py               # one account per role (local demo only)
python scripts/train_model.py --synthetic         # makes the Model training tab show real results
python scripts/run_analytics.py --synthetic       # computes hotspots and rankings
streamlit run app.py
```
Because the database contains only synthetic data, the app opens in **demo mode** (a yellow banner says so). Add real reports later and
the toggle in the sidebar controls whether demo data is included.

**Demo accounts (local only, never on a public server)**

| Role | Username | Password |
|---|---|---|
| Administrator | demo_admin | Demo-Admin-2026! |
| Government authority | demo_authority | Demo-Authority-2026 |
| Analyst | demo_analyst | Demo-Analyst-2026 |
| Citizen | demo_citizen | Demo-Citizen-2026 |

**Before presenting:** check the laptop has internet if you want live address search (it uses OpenStreetMap). If not, say "address
search needs internet" and use the map tab; or start the app with `CLEANSPOT_GEOCODER=off`. Do not refresh the browser while signed in
(it signs you out); use the sidebar links.

## 1. The problem and the home page (1 minute)
**First-use tour:** in a fresh browser the spotlight tour starts by itself on Home. Let it run for two or three steps to show examiners the
onboarding, then press *Skip*. To show it again: press **Take the guided tour** in the sidebar, or clear the site's data in the browser.

Open **Home**. Say: "Complaints are scattered, nobody sees which places matter most, and silence is often mistaken for action."
Point to the four counters and the note about official responses: "No record means none is known, not that none happened."

## 2. First-time user experience (1 minute)
Open **How it works**. Show the three-step quick start and the role tabs, then **Accounts and access** (the permission table).
Say: "A first-time visitor can understand the app without help."

## 3. Citizen: report with an address (2 minutes)
Open **Report an issue** as a guest.
1. In *Search by address* type a real landmark in your pilot area, press *Find location*, choose a match, press *Use this location*.
   (You should see "Selected location" with coordinates, and the landmark field prefilled.)
2. Show the other two options: *Place on map* and *Enter coordinates*.
3. Choose category and severity, add a photo, tick consent, submit. Note the reference number.
4. Open **Issue tracker**, search the reference, select the row: status, timeline and **"No authority response recorded"**.
Say: "No account, no name. Photo GPS is stripped and phone numbers typed in the description are masked."

## 4. Rankings and map (1 minute)
Open **Priority rankings**: expand the top location. Say: "Every score shows its four components, a confidence rating and a sentence
explaining it. A location with thin evidence cannot be Critical." Open **Cleanliness map** to show dots and hotspot circles.

## 5. Government: record an official response (2 minutes)
Sign in as `demo_authority` (Account page). Notice the sidebar now has **Authority portal** and the user box shows the organisation.
Open the portal, select the top location, record *Acknowledged* with a reference such as `TKT-2026-0412`.
Open **Issue tracker** and find one of those reports: the response now appears with the organisation and reference.
Say: "Only government accounts can record this. That is why a high priority score never implies action by itself."

## 6. Separation of duties (1 minute)
While signed in as the authority, point out there is no **Report an issue** page. Say: "Staff cannot report or vote, so community
evidence stays separate from institutional action." Sign out, sign in as `demo_admin`: show **Administration** and the **Forward to
authority** tab: "An administrator can record only 'forwarded'; they cannot fabricate an acknowledgement."

## 7. Administrator: users and audit (1 minute)
In **Administration > Users** create a staff account (it shows a temporary password once; the person must change it). Open
**Audit log**: the sign-ins and the official response you just recorded are listed with who, role and time.

## 8. Analyst: the data science (2 minutes)
Sign in as `demo_analyst`. Open **Analytics**:
- *Hotspot detection*: sliders for eps and min_samples, k-distance plot, the eps table. "24 clusters is stable from 50 to 100 m."
- *Model training*: task, time-based split, baselines, ROC and calibration. Say: "All models beat chance. The advantage over a simple
  recent-activity rule is within noise, so the app does not use the model. A negative result reported honestly."
- *Operations*: recompute and sensitivity check; export anonymised CSV.

## 9. Close (30 seconds)
Limitations: synthetic data only so far, expert weights, reporting bias, session-based sign-in. Next: real pilot, per-area normalisation.

## If something goes wrong
| Symptom | Fix |
|---|---|
| Everything shows 0 | Turn on "Include demo data" in the sidebar, or seed demo data |
| "Address search could not be reached" | No internet. Use the map tab or `CLEANSPOT_GEOCODER=off` |
| Signed out suddenly | You refreshed or used the address bar. Sign in again and use sidebar links |
| Admin page not visible | You are not signed in as an administrator |
| Model training tab empty | Run `python scripts/train_model.py --synthetic` |
| Locked out | Wait 15 minutes, or ask an administrator to reset the password |
| Tour does not appear | It was already shown in this browser. Press "Take the guided tour" in the sidebar |
| Tour keeps appearing | Press "Don't show tours" on the tour card |
