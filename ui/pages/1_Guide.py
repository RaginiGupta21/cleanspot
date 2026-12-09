import pandas as pd
import streamlit as st

from config import settings
from services import rbac
from ui.components.layout import callout, cards, footer, page_header

page_header("How to use CleanSpot", "A short guide for first-time visitors, with a section for each type of user.",
            eyebrow="Getting started")

callout("CleanSpot is a community evidence tool. It is not an official complaint channel, and submitting a report does not "
        "notify any authority. What it does: collect reports, find hotspots and rank where attention is needed.", "neutral")

callout("Prefer to be shown? Press \"Take the guided tour\" in the sidebar. It highlights the boxes to click, one step at a time, and appears automatically the first time you open each page. It stores only a small \"seen\" flag in your browser.", "ok")

st.markdown("### Quick start: report a problem in three steps")
cards([("Find the place", "Type an address or landmark, or click the map, or paste coordinates."),
       ("Describe it", "Choose a category and severity. Add a photo if you can. Tick the consent box."),
       ("Track it", "Keep your reference number (like CS-7K3Q9A) and search it in the Issue tracker.")], numbered=True)

tab_cit, tab_rank, tab_gov, tab_an, tab_adm, tab_acc, tab_faq, tab_gl = st.tabs(
    ["Citizens", "Reading the map and ranking", "Government staff", "Analysts", "Administrators",
     "Accounts and access", "FAQ", "Glossary"])

with tab_cit:
    st.markdown("""
**You do not need an account.** Open *Report an issue* and:

1. **Choose the location.** Three ways, use whichever is easiest:
   - *Search by address*: type a street, landmark and area, press *Find location*, then pick the best match.
   - *Place on map*: click the exact spot. Zoom in first.
   - *Enter coordinates*: paste latitude and longitude from your phone's map app.
2. **Describe the problem.** Pick a category and a severity (the guide explains each level). A photo helps moderators verify.
3. **Submit.** You get a reference number. Photo metadata, including GPS, is removed automatically.

**After reporting**
- Search your reference in *Issue tracker* to see its status and timeline.
- If you see an existing report of the same problem, press *Still there* or *I also saw this* instead of reporting again.
- If it has been cleaned, press *Looks cleaned*. Enough independent confirmations mark it resolved by the community.

**Optional account.** Creating a citizen account (username and password only, no email) lets you see *your own reports* in one place
and keeps your daily limit consistent across visits. You must save the **recovery code** shown at sign-up. It is the only way to reset a forgotten password.
""")

with tab_rank:
    st.markdown("""
- **Cleanliness map:** each dot is a report, coloured by severity. Circles are hotspots, coloured by priority level.
- **Priority levels:** Critical, High, Medium and Low come from a score out of 100 built from four visible parts:
  severity (how bad), frequency (how many recent reports), recency (how fresh) and community feedback (confirmations).
- **Confidence:** shows how much independent evidence backs a score. A place with little evidence cannot be Critical.
- **What a high score does not mean:** it does not mean anyone has been notified or has acted.
  Look for **Official response** on a report. If none is shown, none has been recorded.
- **Few reports does not mean clean.** Busy or well-connected areas report more.
""")

with tab_gov:
    st.markdown("""
Government accounts are created by an administrator (they cannot be self-registered).

1. Sign in. You will be asked to change your temporary password.
2. Open **Authority portal**. The queue lists hotspots by priority.
3. Select a hotspot, choose the open reports it covers, and record a response: *acknowledged*, *action reported*,
   *clearance confirmed* or *forwarded*. A **reference is mandatory** (ticket number, letter number, email date).
4. The response then appears publicly on those reports under your organisation's name.

Only record what has actually happened. Your account type is the only one allowed to record authority action, which keeps the
public record trustworthy.
""")

with tab_an:
    st.markdown("""
Analyst accounts are created by an administrator.

- **Analytics** has overview charts, weekly trends with significance warnings, hotspot-detection tuning, the **Model training**
  results (ROC, calibration, importance) and data-quality checks.
- **Operations** (inside Analytics): recompute hotspots and priorities, run the weight-sensitivity check, train the model, and export
  anonymised data (no reporter identifiers, rounded coordinates).
- Analysts cannot moderate reports or record authority responses.
""")

with tab_adm:
    st.markdown("""
- **Moderation queue:** verify or reject new reports. Verified reports carry more confidence.
- **Users:** create analyst, government and administrator accounts (each gets a temporary password that must be changed at first sign-in),
  deactivate accounts, reset passwords.
- **Audit log:** a record of sign-ins, moderation, account changes, analytics runs and official responses.
- The very first administrator is created from the command line: `python scripts/create_user.py <username> --role admin`.
""")

with tab_acc:
    st.markdown("**Authentication** is how the system knows who you are (username and password). **Authorisation** is what you are then allowed to do.")
    labels = rbac.PERMISSION_LABELS
    rows = [{"What you can do": labels[r["permission"]], "Guest": r["guest"], "Citizen": r["citizen"], "Analyst": r["analyst"],
             "Government": r["authority"], "Admin": r["admin"]} for r in rbac.permission_matrix()]
    df = pd.DataFrame(rows).replace({True: "Yes", False: ""})
    st.dataframe(df, hide_index=True, width="stretch")
    st.markdown(f"""
Rules that protect trust:
- Staff accounts cannot report or confirm problems, which keeps community evidence separate from institutional action. To report, use a guest session or a citizen account.
- Only government accounts can record that an authority acknowledged or acted. An administrator may only record that a report was *forwarded*.
- Accounts lock for {settings.LOCKOUT_MINUTES} minutes after {settings.MAX_FAILED_LOGINS} wrong passwords. Sessions end after {settings.SESSION_IDLE_MINUTES} minutes of inactivity.
- Passwords are stored only as salted PBKDF2 hashes. Every sensitive action is written to the audit log.
""")

with tab_faq:
    for q, a in [
        ("Do I need an account to report?", "No. Guests can report and confirm. An account only adds a personal 'my reports' view."),
        ("Will my report be sent to the municipality?", "No. CleanSpot does not forward reports by itself. Government staff can record responses if they act."),
        ("Is my location private?", "Public pages show coordinates rounded to about 11 m. Photo GPS data is removed. Reporters are never named."),
        ("Why was my report not shown?", "A moderator may have rejected it (for example a duplicate or an unclear photo). New reports are marked unverified until reviewed."),
        ("Address search finds nothing.", "Add the locality to your search, or use the map or coordinates tab. Address search covers the pilot area only."),
        ("I forgot my password.", "Citizens can reset it with the recovery code shown at sign-up. Staff ask an administrator for a reset."),
        ("What does 'Resolved by community' mean?", "Several independent people said it looks cleaned. It is not confirmation from an authority."),
    ]:
        with st.expander(q):
            st.write(a)

with tab_gl:
    st.markdown("""
- **Hotspot:** a group of nearby reports found automatically (DBSCAN clustering).
- **Priority score:** 0 to 100 built from severity, frequency, recency and feedback.
- **Confidence:** how much independent evidence backs a score.
- **Isolated report:** a report with no close neighbours. It is still ranked on its own.
- **Recurrence risk:** an experimental estimate that new reports will appear nearby soon (shown only if it beats simple baselines).
- **Audit log:** an append-only record of sensitive actions.
""")
footer()
