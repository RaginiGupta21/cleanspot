"""First-use guided tour: dims the page, highlights the box to click, and explains it step by step.

How it works
  * Python builds a list of steps (what to highlight, what to say) for the current page and role.
  * A small trusted script (no user input is ever inserted into it) draws the spotlight in the browser.
  * The browser remembers finished tours in localStorage, so each tour appears once per browser, automatically.
  * "Take the guided tour" in the sidebar replays the current page's tour; "Don't show tours" switches them all off.

Targets are found by what the user sees (text of a sidebar link, tab or button), because Streamlit has no stable element ids.
Steps whose target is not on screen (for example a collapsed sidebar on a phone) are skipped.
"""
from __future__ import annotations

import json
import re

import streamlit as st

from services.rbac import Actor, can

# ----------------------------------------------------------------------------- the script
_JS = r"""
(function () {
  var cfg = __CONFIG__;
  var LS = null; try { LS = window.localStorage; } catch (e) {}
  function get(k) { try { return LS ? LS.getItem(k) : null; } catch (e) { return null; } }
  function set(k, v) { try { if (LS) LS.setItem(k, v); } catch (e) {} }
  if (!cfg.force && (get('cleanspot.tour.all') === 'off' || get('cleanspot.tour.' + cfg.key) === 'done')) return;
  if (window.__csTourStop) { if (!cfg.force && window.__csTourRunning) return; window.__csTourStop(); }

  var doc = document;
  function visible(el) { return el && el.getClientRects().length > 0 && el.offsetParent !== null || (el && el.getBoundingClientRect().width > 0); }
  function byText(list, text) {
    text = text.toLowerCase();
    for (var i = 0; i < list.length; i++) {
      if (visible(list[i]) && (list[i].textContent || '').toLowerCase().indexOf(text) !== -1) return list[i];
    }
    return null;
  }
  function find(step) {
    var q = function (s) { return Array.prototype.slice.call(doc.querySelectorAll(s)); };
    var el = null;
    if (step.find === 'nav') el = byText(q('[data-testid="stSidebarNav"] a'), step.text);
    else if (step.find === 'tab') el = byText(q('[role="tab"]'), step.text);
    else if (step.find === 'button') el = byText(q('button'), step.text);
    else if (step.find === 'label') {
      var l = byText(q('label, [data-testid="stWidgetLabel"]'), step.text);
      if (l) el = l.closest('[data-testid="stElementContainer"], .stElementContainer') || l;
    } else if (step.find === 'heading') el = byText(q('h1, h2, h3, h4'), step.text);
    else if (step.find === 'text') {
      var m = byText(q('p, div[data-testid="stMarkdownContainer"], span'), step.text);
      el = m && (m.closest('[data-testid="stElementContainer"], .stElementContainer') || m);
    } else if (step.find === 'css') { el = q(step.text).filter(visible)[0] || null; }
    return el;
  }

  var steps = [], idx = 0, timer = null, ui = {};

  function build() {
    var root = doc.createElement('div'); root.id = 'cs-tour-root';
    root.innerHTML =
      '<div class="cs-t-block"></div><div class="cs-t-ring"></div>' +
      '<div class="cs-t-card" role="dialog" aria-live="polite">' +
      '<div class="cs-t-count"></div><div class="cs-t-title"></div><div class="cs-t-body"></div>' +
      '<div class="cs-t-dots"></div>' +
      '<div class="cs-t-actions"><button class="cs-t-off" type="button">Don\u2019t show tours</button>' +
      '<span class="cs-t-spacer"></span><button class="cs-t-skip" type="button">Skip</button>' +
      '<button class="cs-t-back" type="button">Back</button><button class="cs-t-next" type="button">Next</button></div></div>';
    var css = doc.createElement('style'); css.id = 'cs-tour-style';
    css.textContent =
      '#cs-tour-root{position:fixed;inset:0;z-index:1000100;font-family:Inter,"Segoe UI",system-ui,sans-serif}' +
      '.cs-t-block{position:fixed;inset:0;background:transparent}' +
      '.cs-t-ring{position:fixed;border-radius:12px;pointer-events:none;box-shadow:0 0 0 9999px rgba(12,30,28,.62);' +
      'outline:3px solid #2dd4bf;outline-offset:2px;transition:all .25s ease;animation:cs-pulse 1.6s ease-in-out infinite}' +
      '@keyframes cs-pulse{0%,100%{outline-color:#2dd4bf}50%{outline-color:#ccfbf1}}' +
      '.cs-t-card{position:fixed;width:370px;max-width:calc(100vw - 24px);background:#fff;color:#1b2a33;border-radius:14px;' +
      'padding:16px 18px 14px;box-shadow:0 16px 40px rgba(0,0,0,.35);border:1px solid #d5dfdd}' +
      '.cs-t-count{font-size:.72rem;letter-spacing:.1em;text-transform:uppercase;color:#52606d;font-weight:600}' +
      '.cs-t-title{font-size:1.08rem;font-weight:700;margin:4px 0 6px;color:#0b4f4a}' +
      '.cs-t-body{font-size:.93rem;line-height:1.5;color:#33424b}' +
      '.cs-t-dots{display:flex;gap:6px;margin:12px 0 4px}.cs-t-dots i{width:8px;height:8px;border-radius:50%;background:#d5dfdd}' +
      '.cs-t-dots i.on{background:#0f766e}' +
      '.cs-t-actions{display:flex;align-items:center;gap:8px;margin-top:10px}.cs-t-spacer{flex:1}' +
      '.cs-t-card button{font:inherit;font-size:.85rem;font-weight:600;border-radius:9px;padding:7px 13px;cursor:pointer;border:1px solid #d5dfdd;background:#fff;color:#1b2a33}' +
      '.cs-t-card button{white-space:nowrap}.cs-t-card button:hover{background:#f1f5f4}' +
      '.cs-t-card .cs-t-next{background:#0f766e;border-color:#0f766e;color:#fff}.cs-t-card .cs-t-next:hover{background:#0b4f4a}' +
      '.cs-t-card .cs-t-off{border:none;background:none;color:#52606d;font-weight:500;padding:7px 0;text-decoration:underline}' +
      '.cs-t-card .cs-t-skip{border:none;background:none;color:#52606d;font-weight:500}';
    doc.head.appendChild(css); doc.body.appendChild(root);
    ui = { root: root, css: css, ring: root.querySelector('.cs-t-ring'), card: root.querySelector('.cs-t-card'),
           count: root.querySelector('.cs-t-count'), title: root.querySelector('.cs-t-title'), body: root.querySelector('.cs-t-body'),
           dots: root.querySelector('.cs-t-dots'), next: root.querySelector('.cs-t-next'), back: root.querySelector('.cs-t-back'),
           skip: root.querySelector('.cs-t-skip'), off: root.querySelector('.cs-t-off') };
    ui.next.onclick = function () { go(1); };
    ui.back.onclick = function () { go(-1); };
    ui.skip.onclick = function () { finish(false); };
    ui.off.onclick = function () { set('cleanspot.tour.all', 'off'); finish(false); };
    doc.addEventListener('keydown', onKey, true);
  }
  function onKey(e) {
    if (e.key === 'Escape') finish(false);
    else if (e.key === 'ArrowRight' || e.key === 'Enter') { e.preventDefault(); go(1); }
    else if (e.key === 'ArrowLeft') go(-1);
  }
  function finish(done) {
    set('cleanspot.tour.' + cfg.key, 'done');
    stop();
  }
  function stop() {
    if (timer) clearInterval(timer); timer = null;
    doc.removeEventListener('keydown', onKey, true);
    var r = doc.getElementById('cs-tour-root'); if (r) r.remove();
    var s = doc.getElementById('cs-tour-style'); if (s) s.remove();
    window.__csTourRunning = false;
  }
  window.__csTourStop = stop;

  function place() {
    var s = steps[idx]; if (!s) return;
    var el = find(s.def); if (!el) return;
    var r = el.getBoundingClientRect(), pad = 6;
    var vw = window.innerWidth, vh = window.innerHeight;
    ui.ring.style.left = (r.left - pad) + 'px'; ui.ring.style.top = (r.top - pad) + 'px';
    ui.ring.style.width = (r.width + 2 * pad) + 'px'; ui.ring.style.height = (r.height + 2 * pad) + 'px';
    var cw = ui.card.offsetWidth, ch = ui.card.offsetHeight, x, y;
    if (r.right + 16 + cw < vw && r.width < vw * 0.5) { x = r.right + 18; y = r.top + r.height / 2 - ch / 2; }   // right of small targets
    else { x = r.left + r.width / 2 - cw / 2; y = (r.bottom + 18 + ch < vh) ? r.bottom + 18 : Math.max(12, r.top - ch - 18); }
    x = Math.min(Math.max(12, x), vw - cw - 12); y = Math.min(Math.max(12, y), vh - ch - 12);
    ui.card.style.left = x + 'px'; ui.card.style.top = y + 'px';
  }

  function show() {
    var s = steps[idx], el = find(s.def);
    var total = steps.length;
    ui.count.textContent = 'Step ' + (idx + 1) + ' of ' + total;
    ui.title.textContent = s.def.title; ui.body.textContent = s.def.body;
    ui.dots.innerHTML = ''; for (var i = 0; i < total; i++) { var d = doc.createElement('i'); if (i === idx) d.className = 'on'; ui.dots.appendChild(d); }
    ui.back.style.display = idx === 0 ? 'none' : ''; ui.next.textContent = idx === total - 1 ? 'Done' : 'Next';
    ui.skip.style.display = idx === total - 1 ? 'none' : '';
    el.scrollIntoView({ block: 'center', inline: 'nearest' });
    place(); setTimeout(place, 120); setTimeout(place, 400);
  }
  function go(d) {
    var n = idx + d;
    if (n >= steps.length) { finish(true); return; }
    if (n < 0) return;
    // skip steps whose target is not on screen
    while (n >= 0 && n < steps.length && !find(steps[n].def)) n += d;
    if (n < 0 || n >= steps.length) { if (d > 0) finish(true); return; }
    idx = n; show();
  }

  // wait until Streamlit has finished drawing: start once the number of findable targets stops changing
  var tries = 0, lastN = -1, stable = 0, poll = setInterval(function () {
    tries++;
    var n = cfg.steps.filter(function (d) { return find(d); }).length;
    stable = (n === lastN) ? stable + 1 : 0; lastN = n;
    if ((n > 0 && stable >= 2) || tries > 40) {
      clearInterval(poll);
      var ready = cfg.steps.filter(function (d) { return find(d); });
      if (!ready.length) return;
      steps = ready.map(function (d) { return { def: d }; });
      window.__csTourRunning = true; build(); idx = 0; show();
      timer = setInterval(place, 250);
    }
  }, 250);
})();
"""


def _step(find: str, text: str, title: str, body: str) -> dict:
    return {"find": find, "text": text, "title": title, "body": body}


# ------------------------------------------------------------------------------ step lists
def home_steps(actor: Actor) -> list[dict]:
    steps = [_step("nav", "How it works", "Start here", "A short guide with a section for each kind of user. Open it any time you are unsure.")]
    if can(actor, "report.create"):
        steps.append(_step("nav", "Report an issue", "Report a problem",
                           "Click here to report garbage, an overflowing bin or illegal dumping. You do not need an account."))
    steps += [
        _step("nav", "Issue tracker", "Follow a report", "Search a reference number such as CS-7K3Q9A to see its status, photos and any official response."),
        _step("nav", "Cleanliness map", "See everything on a map", "Dots are reports coloured by severity. Circles are hotspots coloured by priority."),
        _step("nav", "Priority rankings", "See what needs attention first", "Locations ranked Critical, High, Medium or Low. Every score shows how it was built."),
    ]
    if can(actor, "analytics.view"):
        steps.append(_step("nav", "Analytics", "Explore the data", "Trends, hotspot detection, model results and data quality checks."))
    if can(actor, "authority.respond"):
        steps.append(_step("nav", "Authority portal", "Record official responses",
                           "Select a location in the queue and record what your department did, with a reference. It then appears publicly."))
    if can(actor, "report.moderate"):
        steps.append(_step("nav", "Administration", "Moderate and manage",
                           "Verify or reject new reports, create staff accounts and read the audit log."))
    steps.append(_step("nav", "Account" if not actor.is_guest else "Sign in", "Sign in or create an account" if actor.is_guest else "Your account",
                       "Citizens can create an optional account to see their own reports. Staff accounts are created by an administrator."
                       if actor.is_guest else "Change your password or sign out."))
    return steps


REPORT_STEPS = [
    _step("tab", "Search by address", "Option 1: type an address", "Type a street, landmark and area, then press Find location. Pick the best match."),
    _step("tab", "Place on map", "Option 2: click the map", "Click the exact spot on the map. Zoom in first for accuracy."),
    _step("tab", "Enter coordinates", "Option 3: paste coordinates", "Paste latitude and longitude copied from your phone's map app."),
    _step("button", "Find location", "Search for the place", "After typing an address, press this button to see matching places."),
    _step("label", "Severity", "Rate how bad it is", "Move the slider. Open 'What do the severity levels mean?' if you are not sure."),
    _step("button", "Submit report", "Send your report", "Tick the consent box, then press this button. You will get a reference number to keep."),
]
TRACKER_STEPS = [
    _step("label", "Search ID or landmark", "Find a report", "Type a reference number such as CS-7K3Q9A, or part of a landmark name."),
    _step("label", "Status", "Filter by status", "Show new, verified or resolved reports. Open reports are shown by default."),
    _step("text", "Select a row", "Open a report", "Click a row in the table. Its photos, timeline, official responses and confirm buttons appear below."),
]
MAP_STEPS = [
    _step("label", "Minimum severity", "Filter the map", "Use the filters in the sidebar to show only serious reports, a category or recent reports."),
    _step("label", "Heatmap", "Switch layers", "Turn the heatmap, report markers and hotspot circles on or off."),
]
PRIORITY_STEPS = [
    _step("label", "Show levels", "Choose levels", "Keep all four, or show only Critical and High."),
    _step("heading", "Why is each location ranked this way", "Open any row for the reasons",
          "Click a location below to see how its score was built and how confident the evidence is."),
]
ACCOUNT_GUEST_STEPS = [
    _step("tab", "Sign in", "Sign in", "Citizens, government staff, analysts and administrators all sign in here and see only what their role allows."),
    _step("tab", "Create citizen account", "Optional citizen account", "Only a username and password. Lets you see your own reports. Save the recovery code it shows."),
    _step("tab", "Forgot password", "Forgot your password?", "Citizens can reset it with the recovery code. Staff ask an administrator."),
]
AUTHORITY_STEPS = [
    _step("heading", "Priority queue", "Your queue", "Locations are ranked by priority. Click a row to select it."),
    _step("heading", "Responses I have recorded", "Your history", "Everything you have recorded appears here. Only record what has actually happened."),
]
ADMIN_STEPS = [
    _step("tab", "Moderation", "Review new reports", "Verify or reject new reports. Verified reports carry more confidence."),
    _step("tab", "Users", "Create staff accounts", "Add analyst, government or administrator accounts. Each gets a temporary password to be changed at first sign-in."),
    _step("tab", "Audit log", "See who did what", "Sign-ins, moderation, account changes and official responses are all recorded."),
]
ANALYTICS_STEPS = [
    _step("tab", "Hotspot detection", "Tune the clustering", "Change eps and min_samples and watch clusters, noise and silhouette update."),
    _step("tab", "Model training", "See the model's results", "Task, time-based split, baselines, ROC and calibration, and whether the model is used."),
    _step("tab", "Operations", "Recompute, train, export", "Re-run hotspots and priorities, train the model, or export anonymised data."),
]


def build_script(cfg: dict) -> str:
    """The final script text. Literal '<' before a letter or '/' is written as \\x3c because Streamlit's HTML sanitiser
    breaks scripts that contain tag-like text. (Verified in a real browser; see tests/test_tour.py.)"""
    payload = json.dumps(cfg)
    js = _JS.replace("__CONFIG__", payload)
    return re.sub(r"<(?=[A-Za-z/!])", r"\\x3c", js)


def render(page_key: str, steps: list[dict]) -> None:
    """Inject the tour for this page. Safe to call on every run: the browser decides whether to show it."""
    force = bool(st.session_state.pop("tour_force", False))
    cfg = {"key": page_key, "steps": steps, "force": force, "nonce": st.session_state.get("tour_nonce", 0)}
    st.html(f"<script>{build_script(cfg)}</script>", unsafe_allow_javascript=True)


def request_replay() -> None:
    """Called by the sidebar button: replay the tour for whichever page is shown next."""
    st.session_state["tour_force"] = True
    st.session_state["tour_nonce"] = st.session_state.get("tour_nonce", 0) + 1
