"""Visual theme: one stylesheet for the whole app (light, calm, high-contrast, no decorative emoji)."""
from __future__ import annotations

import streamlit as st

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
:root{
  --cs-primary:#0f766e; --cs-primary-dark:#0b4f4a; --cs-primary-soft:#e3f1ee;
  --cs-ink:#1b2a33; --cs-muted:#52606d; --cs-line:#d5dfdd; --cs-surface:#ffffff;
  --cs-bg1:#f5f8f7; --cs-bg2:#e8f0ee; --cs-warn:#a15c07; --cs-danger:#b42318; --cs-ok:#1a7f4b;
}
html, body, .stApp, [class*="css"]{ font-family:'Inter','Segoe UI',system-ui,-apple-system,Roboto,Arial,sans-serif; }
.stApp{ background:linear-gradient(180deg,var(--cs-bg1) 0%,var(--cs-bg2) 100%); color:var(--cs-ink); }
[data-testid="stHeader"]{ background:rgba(245,248,247,.85); backdrop-filter:blur(6px); }
.block-container{ padding-top:4.2rem; padding-bottom:3rem; max-width:1180px; }

/* headings */
h1,h2,h3,h4{ color:var(--cs-ink); letter-spacing:-.01em; }
h2{ font-weight:650; } h3{ font-weight:620; }

/* sidebar */
[data-testid="stSidebar"]{ background:#ffffff; border-right:1px solid var(--cs-line); }
[data-testid="stSidebarNav"] a{ border-radius:8px; }
[data-testid="stSidebarNav"] a[aria-current="page"]{ background:var(--cs-primary-soft); color:var(--cs-primary-dark); font-weight:600; }

/* hero header */
.cs-hero{ background:linear-gradient(120deg,#0b4f4a 0%,#0f766e 60%,#14917f 100%); color:#fff; border-radius:16px;
  padding:28px 32px; margin:0 0 22px 0; box-shadow:0 8px 24px rgba(11,79,74,.18); position:relative; overflow:hidden; }
.cs-hero:after{ content:""; position:absolute; right:-60px; top:-60px; width:240px; height:240px; border-radius:50%;
  background:rgba(255,255,255,.07); }
.cs-hero .eyebrow{ text-transform:uppercase; letter-spacing:.12em; font-size:.72rem; font-weight:600; opacity:.8; margin-bottom:6px; }
.cs-hero h1{ color:#fff; font-size:2rem; margin:0 0 6px 0; padding:0; font-weight:700; }
.cs-hero p{ color:rgba(255,255,255,.92); margin:0; font-size:1.02rem; max-width:760px; line-height:1.5; }

/* cards */
[data-testid="stVerticalBlockBorderWrapper"]:has(> div > [data-testid="stVerticalBlock"] .cs-card-marker){ }
.cs-card{ background:var(--cs-surface); border:1px solid var(--cs-line); border-radius:14px; padding:18px 20px;
  box-shadow:0 1px 2px rgba(16,24,40,.04); height:100%; }
.cs-card h4{ margin:0 0 6px 0; font-size:1.02rem; }
.cs-card p{ margin:0; color:var(--cs-muted); font-size:.93rem; line-height:1.5; }
.cs-step{ display:inline-flex; width:28px; height:28px; border-radius:50%; background:var(--cs-primary); color:#fff;
  align-items:center; justify-content:center; font-weight:700; font-size:.85rem; margin-bottom:8px; }
.cs-grid{ display:grid; grid-template-columns:repeat(auto-fit,minmax(220px,1fr)); gap:14px; margin:6px 0 18px 0; }

/* navigation links as quiet buttons */
[data-testid="stPageLink"] a{ background:#fff; border:1px solid var(--cs-line); border-radius:10px; padding:.4rem .9rem; font-weight:600;
  color:var(--cs-primary-dark); text-decoration:none; }
[data-testid="stPageLink"] a:hover{ border-color:var(--cs-primary); background:var(--cs-primary-soft); }

/* callouts */
.cs-callout{ border-left:4px solid var(--cs-primary); background:#fff; border-radius:8px; padding:12px 16px; margin:8px 0 14px 0;
  border:1px solid var(--cs-line); border-left-width:4px; color:var(--cs-ink); font-size:.95rem; line-height:1.5; }
.cs-callout.warn{ border-left-color:var(--cs-warn); background:#fff9f0; }
.cs-callout.danger{ border-left-color:var(--cs-danger); background:#fff5f4; }
.cs-callout.ok{ border-left-color:var(--cs-ok); background:#f3fbf6; }
.cs-callout.neutral{ border-left-color:#8794a1; background:#f6f8f9; }
.cs-callout b{ color:var(--cs-ink); }

/* badges and text */
.cs-badge{ display:inline-block; padding:2px 10px; border-radius:999px; color:#fff; font-size:.78rem; font-weight:600; letter-spacing:.2px; }
.cs-chip{ display:inline-block; padding:2px 10px; border-radius:999px; background:var(--cs-primary-soft); color:var(--cs-primary-dark);
  font-size:.78rem; font-weight:600; border:1px solid #c5e0da; }
.cs-muted{ color:var(--cs-muted); font-size:.9rem; }
.cs-brand{ display:flex; align-items:center; gap:10px; padding:4px 2px 12px 2px; }
.cs-brand .name{ font-weight:700; font-size:1.15rem; color:var(--cs-primary-dark); letter-spacing:-.01em; }
.cs-brand .tag{ font-size:.72rem; color:var(--cs-muted); margin-top:-2px; }
.cs-user{ background:var(--cs-primary-soft); border:1px solid #c5e0da; border-radius:10px; padding:10px 12px; margin:6px 0 10px 0; }
.cs-user .n{ font-weight:650; color:var(--cs-primary-dark); } .cs-user .r{ font-size:.8rem; color:var(--cs-muted); }

/* metrics as cards */
[data-testid="stMetric"]{ background:var(--cs-surface); border:1px solid var(--cs-line); border-radius:14px; padding:14px 16px;
  box-shadow:0 1px 2px rgba(16,24,40,.04); }
[data-testid="stMetricLabel"]{ color:var(--cs-muted); }
[data-testid="stMetricValue"]{ color:var(--cs-primary-dark); font-weight:700; }

/* inputs and buttons */
.stButton > button, .stFormSubmitButton > button, .stDownloadButton > button{ border-radius:10px; font-weight:600; padding:.45rem 1rem; }
.stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"]{ background:var(--cs-primary); border-color:var(--cs-primary); }
.stButton > button[kind="primary"]:hover, .stFormSubmitButton > button[kind="primary"]:hover{ background:var(--cs-primary-dark); border-color:var(--cs-primary-dark); }
[data-baseweb="input"], [data-baseweb="select"] > div, textarea{ border-radius:10px !important; }
.stTabs [data-baseweb="tab-list"]{ gap:4px; border-bottom:1px solid var(--cs-line); }
.stTabs [data-baseweb="tab"]{ padding:10px 16px; font-weight:600; color:var(--cs-muted); }
.stTabs [aria-selected="true"]{ color:var(--cs-primary-dark); }
[data-testid="stExpander"]{ background:#fff; border:1px solid var(--cs-line); border-radius:12px; }
[data-testid="stDataFrame"]{ border:1px solid var(--cs-line); border-radius:12px; overflow:hidden; }
[data-testid="stForm"]{ background:#fff; border:1px solid var(--cs-line); border-radius:14px; padding:18px; }
hr{ border-color:var(--cs-line); }
footer{ visibility:hidden; } #MainMenu{ visibility:hidden; }
.cs-footer{ margin-top:36px; padding-top:14px; border-top:1px solid var(--cs-line); color:var(--cs-muted); font-size:.82rem; }
</style>
"""


def apply_theme() -> None:
    st.markdown(CSS, unsafe_allow_html=True)
