# CleanSpot user guide

For first-time visitors. The same content is inside the app under **How it works**.

## Guided tour (shown automatically on first use)
The first time you open each page, CleanSpot dims the screen and **highlights the box to click**, with a short explanation and
*Next / Back / Skip* buttons. Each page has its own short tour (Home 6 to 9 steps depending on your role, Report 6, others 2 to 3).
- Press **Take the guided tour** in the sidebar to replay the tour for the page you are on.
- Press **Don't show tours** in the tour card to switch them all off.
- Keyboard: Enter or right arrow = next, left arrow = back, Escape = skip.
- The browser remembers which tours you finished (a small flag in local storage; no personal data). Clearing site data shows them again.

## What CleanSpot is
A community tool for reporting garbage problems and seeing where attention is needed most. Residents report; the system groups nearby
reports into hotspots and ranks them with a transparent score.

**What it is not:** an official complaint channel. Submitting a report does not notify any authority. If government staff respond, a
response appears on the report with a reference and the organisation's name. If nothing is shown, nothing has been recorded.

## For citizens

### Report a problem (about one minute, no account needed)
1. Open **Report an issue**.
2. **Step 1, choose the location.** Use whichever option is easiest:
   - **Search by address:** type a street, landmark and area (for example "Gate 2, Central Market, Karol Bagh"), press *Find location*,
     choose the best match, press *Use this location*.
   - **Place on map:** click the exact spot. Zoom in first.
   - **Enter coordinates:** paste latitude and longitude from your phone's map app.
3. **Step 2, describe it.** Choose a category and severity (open "What do the severity levels mean?" if unsure). Add a photo if you can.
   Tick the consent box and press *Submit report*.
4. You get a **reference number** such as CS-7K3Q9A. Keep it.

### Follow a report
Open **Issue tracker**, search your reference, and select the row. You see the status, timeline, photos and any official response.

### Confirm instead of duplicating
If the problem is already reported, press *Still there* or *I also saw this*. If it has been cleaned, press *Looks cleaned*. Several
independent "looks cleaned" votes mark it resolved by the community (this is not confirmation from an authority).

### Optional account
**Account > Create citizen account** needs only a username and password. Benefits: a "My reports" list and a limit that follows you.
**Save the recovery code** shown after sign-up. It is the only way to reset a forgotten password (there is no email).

## Reading the map and rankings
- **Cleanliness map:** dots are reports (colour = severity). Circles are hotspots (colour = priority).
- **Priority rankings:** Critical, High, Medium or Low from a score out of 100 made of severity, frequency, recency and community
  feedback. Open any row to see exactly how its score was built.
- **Confidence:** how much independent evidence backs the score. A location with little evidence cannot be Critical.
- **Few reports does not mean clean.** Some areas simply report more.

## For government staff
Your account is created by an administrator (it cannot be self-registered). On first sign-in you must change the temporary password.
1. Open **Authority portal**: a queue of locations ranked by priority.
2. Select a location. Its open reports are listed.
3. Choose the reports, pick what happened (*acknowledged*, *action reported*, *clearance confirmed* or *forwarded*), enter a **reference**, press *Record response*.
4. The response is now public on those reports under your organisation's name.

Record only what has really happened. Staff accounts cannot report or confirm problems; that keeps community evidence separate from official action.

## For analysts
Your account is created by an administrator. **Analytics** has overview charts, trends, hotspot tuning, model training results and data quality.
The **Operations** tab recomputes hotspots and priorities, trains the model and exports anonymised data.

## For administrators
**Administration** has: Moderation (verify or reject new reports), Forward to authority (record that you forwarded a report),
Users (create staff accounts, deactivate, reset passwords) and Audit log. The first administrator is created from the command line:
`python scripts/create_user.py <username> --role admin`.

## Frequently asked questions
**Do I need an account to report?** No.
**Will the municipality get my report automatically?** No. Staff may record responses if they act.
**Is my location private?** Public pages show coordinates rounded to about 11 m, photo GPS data is removed and reporters are never named.
**Address search finds nothing.** Add the locality, or use the map or coordinates tab. Address search covers the pilot area only.
**I was signed out when I refreshed the page.** Sessions live in the browser tab. Use the sidebar links rather than the browser address bar.
**Why was my report not shown?** A moderator may have rejected it (for example a duplicate or unclear photo).
