import pandas as pd
import streamlit as st

from config import settings
from services import image_service, report_service
from services.rbac import can
from ui.components import common, tour
from ui.components.auth_ui import current_actor
from ui.components.layout import callout, flash, footer, page_header

actor = current_actor()
page_header("Issue tracker", "Search reports, follow their status and confirm problems you have seen.", eyebrow="Community")
common.synthetic_banner()
tour.render("tracker", tour.TRACKER_STEPS)
token = common.identity_key()
df = report_service.public_reports(common.include_synthetic())

if df.empty:
    st.info("No reports yet. Be the first to report an issue.")
    st.stop()

f1, f2, f3, f4 = st.columns(4)
statuses = f1.multiselect("Status", list(settings.STATUS_LABELS)[:3], default=list(settings.OPEN_STATUSES),
                          format_func=settings.STATUS_LABELS.get)
cats = f2.multiselect("Category", list(settings.CATEGORIES), format_func=settings.CATEGORIES.get)
sevs = f3.multiselect("Severity", list(settings.SEVERITY_LABELS), format_func=lambda s: settings.SEVERITY_LABELS[s])
text = f4.text_input("Search ID or landmark")

v = df.copy()
searching = bool(text.strip())
if statuses and not searching:                       # a search looks across ALL statuses so a resolved report can still be found
    v = v[v["status"].isin(statuses)]
if cats:
    v = v[v["category"].isin(cats)]
if sevs:
    v = v[v["severity"].isin(sevs)]
if text.strip():
    t = text.strip().lower()
    v = v[v["public_id"].str.lower().str.contains(t, regex=False) |
          v["location_label"].fillna("").str.lower().str.contains(t, regex=False)]
v = v.sort_values("created_at", ascending=False).reset_index(drop=True)

st.caption(f"{len(v)} report(s). Select a row to see details." + (" Searching shows reports of any status." if searching else ""))
table = pd.DataFrame({
    "ID": v["public_id"], "Category": v["category"].map(settings.CATEGORIES),
    "Severity": v["severity"].map(settings.SEVERITY_LABELS), "Status": v["status"].map(settings.STATUS_LABELS),
    "Landmark": v["location_label"].fillna(""), "Reported": v["created_at"].dt.strftime("%d %b %Y"),
    "Photos": v["n_photos"]})
sel = st.dataframe(table, hide_index=True, width="stretch", on_select="rerun", selection_mode="single-row", height=280)
rows = sel.selection.rows if sel else []
chosen = v.loc[rows[0], "public_id"] if rows else None

if chosen:
    d = report_service.report_detail(chosen, token)
    if d is None:
        st.error("Report not found.")
        st.stop()
    r = d["report"]
    st.divider()
    st.markdown(f"### {r['public_id']} &nbsp; {common.status_badge(r['status'])}", unsafe_allow_html=True)
    left, right = st.columns([3, 2])
    with left:
        st.markdown(f"**{settings.CATEGORIES[r['category']]}** · severity {r['severity']} "
                    f"({settings.SEVERITY_LABELS[r['severity']]})")
        if r["location_label"]:
            st.write(f"Location: {r['location_label']}")
        st.caption(f"Coordinates (approx.): {r['latitude']}, {r['longitude']}")
        if r["description"]:
            st.text(r["description"])  # st.text never renders HTML/markdown
        for p in d["photos"]:
            path = image_service.image_path(p["file_name"])
            if path.exists():
                st.image(str(path), width=420)
    with right:
        st.markdown("**Authority response**")
        if d["authority"]:
            for a in d["authority"]:
                who = a["actor_org"] or ("CleanSpot moderator" if a["actor_role"] == "admin" else "Government account")
                st.success(f"{settings.AUTHORITY_RESPONSE_LABELS[a['response_type']]}\n\nRecorded by: {who}  \nReference: {a['reference']}  \n{a['created_at']} UTC")
        else:
            callout("No authority response recorded.", "neutral")
        if r["status"] == "resolved" and r["resolution_source"] == "community":
            st.caption("Marked resolved by community feedback. Not confirmed by an authority.")
        elif r["status"] == "resolved":
            st.caption("Marked resolved by a moderator on this platform.")

        st.markdown("**Community feedback**")
        votes = d["votes"]
        st.caption(" · ".join(f"{settings.FEEDBACK_LABELS[k]}: {votes.get(k, 0)}" for k in settings.FEEDBACK_LABELS))
        if r["status"] in settings.OPEN_STATUSES and not can(actor, "feedback.vote"):
            st.caption("Staff accounts cannot give community feedback.")
        elif r["status"] in settings.OPEN_STATUSES:
            if d["is_own"]:
                st.caption("You submitted this report, so you can't vote on it.")
            else:
                if d["my_vote"]:
                    st.caption(f"Your vote: {settings.FEEDBACK_LABELS[d['my_vote']]} (you can change it)")
                cols = st.columns(2)
                for i, (k, lab) in enumerate(settings.FEEDBACK_LABELS.items()):
                    if cols[i % 2].button(lab, key=f"vote_{k}_{chosen}", width="stretch"):
                        try:
                            flash(report_service.cast_vote(token, chosen, k))
                            st.rerun()
                        except report_service.ReportError as exc:
                            st.error(str(exc))
    st.markdown("**Timeline**")
    for h in d["history"]:
        who = {"system": "System", "community": "Community", "admin": "Moderator"}[h["actor"]]
        arrow = f"{h["old_status"]} to {h["new_status"]}" if h["old_status"] else h["new_status"]
        st.markdown(f"- `{h['created_at']} UTC` **{who}**: {arrow}" + (f" — {h['note']}" if h["note"] else ""))

footer()
