import streamlit as st

from config import settings
from ui.components.layout import footer, page_header

page_header("Methodology and responsible use", "How hotspots are found, how scores are built, and what the limits are.", eyebrow="Transparency")
w = settings.WEIGHTS
st.markdown(f"""
### What a priority score means
A score (0–100) says **how strongly community-reported evidence suggests a location needs attention**.
It does **not** say that any authority has been informed, has responded or has cleaned anything. Authority
responses are shown only when a moderator logs one with a reference.

### Step 1: find hotspots
Reports are clustered with **DBSCAN** on the haversine (great-circle) distance: `eps = {settings.DBSCAN_EPS_M} m`,
`min_samples = {settings.DBSCAN_MIN_SAMPLES}`. DBSCAN needs no preset number of clusters, handles irregular shapes
and labels strays as noise. Isolated reports are still ranked individually.

### Step 2: score each location (open reports only)
| Component | Definition | Weight |
|---|---|---|
| Severity | {settings.SEVERITY_MEAN_WEIGHT:.0%} mean + {1 - settings.SEVERITY_MEAN_WEIGHT:.0%} max of normalised severity | {w['severity']:.0%} |
| Frequency | log(1 + open reports in {settings.FREQ_WINDOW_DAYS} days) / log(1 + {settings.FREQ_REF_REPORTS}), capped at 1 | {w['frequency']:.0%} |
| Recency | mean exponential decay, half-life {settings.RECENCY_HALF_LIFE_DAYS} days | {w['recency']:.0%} |
| Community feedback | net confirmations ÷ {settings.FEEDBACK_SATURATION}, clipped to 0–1 | {w['feedback']:.0%} |

`Score = 100 × (weighted sum)`. Levels: **Critical** ≥ {settings.LEVEL_THRESHOLDS[0][1]:.0f}, **High** ≥ {settings.LEVEL_THRESHOLDS[1][1]:.0f},
**Medium** ≥ {settings.LEVEL_THRESHOLDS[2][1]:.0f}, otherwise **Low**. These thresholds are initial values and
should be recalibrated on real data.

### Step 3: a learned model (recurrence risk)
A supervised model predicts whether a hotspot receives a **new report within {settings.RECURRENCE_HORIZON_DAYS} days**. Training
rows are weekly-ish snapshots built only from the past; the label is what happened next. Data are split **by time** with a gap
(never randomly), models are chosen by cross-validation on the training period, and a single final test on the later period is
reported. The model is compared with two baselines (the priority score alone and a plain recent-activity count) and is shown in the
app **only if it beats the better one by a clear margin**. Full details are in Analytics > Model training.

### Accounts and access
Citizens can report as guests or with an optional account. Government, analyst and administrator accounts are created by an administrator.
Access is role-based and enforced in the service layer, not just by hiding pages. Staff cannot report or vote; only government accounts can
record authority acknowledgements or actions; every sensitive action is written to an audit log.

### Safeguards
- **Evidence confidence** (Low / Medium / High) depends on independent reporters and moderator verification.
  Low-confidence locations cannot be Critical.
- **Log damping** stops one person spamming a spot into the top rank; one anonymous token has a daily limit.
- **Sensitivity analysis** (Admin page) shifts each weight by ±10 points and reports rank stability.
- **Snapshots** are stored for every analytics run, so results are reproducible.

### Limitations
- Reporting is uneven: busy or well-connected areas report more. *Few reports ≠ clean.*
- Weights are expert judgement, not learned from outcomes. There is no ground truth for "true priority" yet.
- Anonymous tokens are per browser session, so they limit casual abuse but are not identity checks.
- "Resolved" means resolved on this platform (community or moderator), not confirmed by an authority.

### Privacy
No names, emails or accounts. Photos are re-encoded with all metadata (EXIF/GPS) removed and renamed randomly.
Public views and exports round coordinates to about 11 m and never include reporter identifiers. Emails and phone
numbers typed into descriptions are masked automatically.
""")

footer()
