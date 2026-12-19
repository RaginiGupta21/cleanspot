"""Central configuration. Every tunable number in CleanSpot lives here.

Other modules do `from config import settings` and read `settings.X` at call time,
which lets tests redirect paths to a temporary folder.
"""
from __future__ import annotations

import os
from pathlib import Path

# --------------------------------------------------------------------- paths
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("CLEANSPOT_DATA_DIR", BASE_DIR / "data"))
DB_PATH = DATA_DIR / "cleanspot.db"
UPLOAD_DIR = DATA_DIR / "uploads"
EXPORT_DIR = DATA_DIR / "exports"
SALT_FILE = DATA_DIR / ".salt"
MODEL_DIR = DATA_DIR / "models"
SCHEMA_PATH = BASE_DIR / "db" / "schema.sql"

# ------------------------------------------------------------ pilot location
# Change these (or set env vars) to your campus / neighbourhood.
APP_NAME = "CleanSpot"
MAP_CENTER = (float(os.getenv("CLEANSPOT_LAT", "28.6139")), float(os.getenv("CLEANSPOT_LON", "77.2090")))
MAP_ZOOM = int(os.getenv("CLEANSPOT_ZOOM", "13"))
_PAD = float(os.getenv("CLEANSPOT_BBOX_PAD_DEG", "0.25"))  # ~27 km each way
BBOX = (MAP_CENTER[0] - _PAD, MAP_CENTER[0] + _PAD, MAP_CENTER[1] - _PAD, MAP_CENTER[1] + _PAD)
# Offset used only to show hour-of-day charts in local time (IST = +330 min).
LOCAL_UTC_OFFSET_MIN = int(os.getenv("CLEANSPOT_UTC_OFFSET_MIN", "330"))

# ----------------------------------------------------------------- vocabulary
CATEGORIES = {
    "garbage_accumulation": "Garbage accumulation",
    "overflowing_bin": "Overflowing dustbin",
    "illegal_dumping": "Improper / illegal dumping",
    "other": "Other",
}
SEVERITY_LABELS = {1: "Minor", 2: "Moderate", 3: "Serious", 4: "Severe"}
SEVERITY_GUIDE = {
    1: "A little litter; tidy-up needed but no real nuisance.",
    2: "Noticeable pile or full bin; unpleasant but passable.",
    3: "Large pile or spilling bin; smell, pests or partly blocking a path.",
    4: "Hazard: blocks road/drain, medical or hazardous waste, strong health risk.",
}
STATUS_LABELS = {"new": "New (unverified)", "verified": "Verified", "resolved": "Resolved", "rejected": "Rejected"}
OPEN_STATUSES = ("new", "verified")
FEEDBACK_LABELS = {
    "still_there": "Still there",
    "also_seen": "I also saw this",
    "looks_cleaned": "Looks cleaned",
    "not_an_issue": "Not an issue",
}
FEEDBACK_VALUE = {"still_there": 1, "also_seen": 1, "looks_cleaned": -1, "not_an_issue": -1}
AUTHORITY_RESPONSE_LABELS = {
    "forwarded": "Forwarded to authority",
    "acknowledged": "Acknowledged by authority",
    "action_reported": "Action reported by authority",
    "cleared_confirmed": "Clearance confirmed",
}

# ----------------------------------------------------------- data-quality rules
MAX_REPORTS_PER_DAY_PER_TOKEN = 10
MAX_REPORTS_PER_HOUR_GLOBAL = 60
DUP_RADIUS_M = 30            # same reporter + same category within this radius ...
DUP_WINDOW_HOURS = 48        # ... and this time window is blocked as a duplicate
NEARBY_WARN_RADIUS_M = 50    # show "open reports nearby" warning
COMMUNITY_RESOLVE_VOTES = 3  # distinct "looks cleaned" votes needed to mark resolved
MAX_DESCRIPTION_CHARS = 500

# -------------------------------------------------------------------- images
MAX_PHOTO_MB = 5
MAX_IMAGE_DIM = 1280
ALLOWED_IMAGE_FORMATS = ("JPEG", "PNG")

# ------------------------------------------------------------------- privacy
PUBLIC_COORD_DECIMALS = 4    # ~11 m precision on public views / exports

# ----------------------------------------------------------- hotspot detection
DBSCAN_EPS_M = 75
DBSCAN_MIN_SAMPLES = 3

# ----------------------------------------------------------- priority scoring
WEIGHTS = {"severity": 0.35, "frequency": 0.25, "recency": 0.20, "feedback": 0.20}
SEVERITY_MEAN_WEIGHT = 0.6   # severity = 0.6*mean + 0.4*max
FREQ_WINDOW_DAYS = 30
FREQ_REF_REPORTS = 10        # N_ref: this many recent open reports -> frequency 1.0
RECENCY_HALF_LIFE_DAYS = 7
FEEDBACK_SATURATION = 5      # net confirmations that give feedback component 1.0
# Initial thresholds: recalibrate on real data (see Methodology page).
LEVEL_THRESHOLDS = (("Critical", 75.0), ("High", 55.0), ("Medium", 35.0), ("Low", 0.0))
KEEP_RUNS = 20

# --------------------------------------------------------- recurrence model (ML)
RECURRENCE_HORIZON_DAYS = 7       # predict: new report near this hotspot within N days?
RECURRENCE_SNAPSHOT_EVERY_DAYS = 3
RECURRENCE_MIN_HISTORY_DAYS = 28
RECURRENCE_MIN_ROWS = 150         # refuse to train on less than this many examples
RECURRENCE_MIN_PER_CLASS = 20
RECURRENCE_MIN_USEFUL_AUC = 0.60  # below this the model is not shown in the UI
RECURRENCE_MIN_MARGIN = 0.03      # must also beat the best baseline by this much (seed-to-seed AUC noise is ~0.04-0.08)

# ------------------------------------------------------------ accounts & access control
ROLES = ("citizen", "analyst", "authority", "admin")
ROLE_LABELS = {"guest": "Guest", "citizen": "Citizen", "analyst": "Analyst",
               "authority": "Government authority", "admin": "Administrator"}
MIN_PASSWORD_LEN = {"citizen": 8, "analyst": 10, "authority": 10, "admin": 12}
USERNAME_PATTERN = r"^[A-Za-z0-9_.-]{3,30}$"
RESERVED_USERNAMES = {"admin", "administrator", "root", "system", "government", "authority", "analyst", "moderator", "cleanspot"}
MAX_FAILED_LOGINS = 5
LOCKOUT_MINUTES = 15
SESSION_IDLE_MINUTES = 30

# -------------------------------------------------------------- address search (geocoding)
# "nominatim" = OpenStreetMap's free search service (needs internet). "off" disables address search.
GEOCODER = os.getenv("CLEANSPOT_GEOCODER", "nominatim")
GEOCODER_URL = os.getenv("CLEANSPOT_GEOCODER_URL", "https://nominatim.openstreetmap.org")
GEOCODER_CONTACT = os.getenv("CLEANSPOT_CONTACT", "student-project")   # put your email or repo URL here
GEOCODER_COUNTRY = os.getenv("CLEANSPOT_COUNTRY", "")                  # e.g. "in" to restrict to India
GEOCODER_TIMEOUT_S = 6
GEOCODER_MIN_INTERVAL_S = 1.1                                          # OSM usage policy: max 1 request/second
GEOCODER_CACHE_MINUTES = 10

# ------------------------------------------------------------------ deployment
def _flag(name: str) -> bool:
    return os.getenv(name, "").strip().lower() in ("1", "true", "yes", "on")


# Public demo mode (for Streamlit Community Cloud): seeds clearly-labelled synthetic data and public demo accounts on first start,
# switches photo upload off, and shows a notice. Never combine with CLEANSPOT_ENV=production.
DEMO_MODE = _flag("CLEANSPOT_DEMO")
ENVIRONMENT = os.getenv("CLEANSPOT_ENV", "development").strip().lower()
DEMO_DAYS = int(os.getenv("CLEANSPOT_DEMO_DAYS", "180"))
DEMO_SITES = int(os.getenv("CLEANSPOT_DEMO_SITES", "18"))

# First administrator for hosts without a terminal (set in the host's secrets, never in the repository).
BOOTSTRAP_ADMIN_USER = os.getenv("CLEANSPOT_ADMIN_USER", "").strip()
BOOTSTRAP_ADMIN_PASSWORD = os.getenv("CLEANSPOT_ADMIN_PASSWORD", "")
