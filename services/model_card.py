"""Turn the stored model card (JSON) into a readable Markdown document."""
from __future__ import annotations

from pathlib import Path

from analytics.recurrence import FEATURE_HELP


def _f(x, nd=3):
    return "n/a" if x is None else f"{x:.{nd}f}"


def to_markdown(c: dict) -> str:
    synth = c.get("trained_on_synthetic")
    L = ["# Model card: hotspot recurrence-risk model", ""]
    if synth:
        L += ["> **Trained on SYNTHETIC data.** These numbers show that the pipeline works. They are not evidence of real-world accuracy.", ""]
    L += [f"- **Task:** predict whether a new report appears near an established hotspot within {c['horizon_days']} days (binary).",
          f"- **Trained at:** {c['trained_at']} UTC · **data window:** {c.get('date_from','?')[:10]} to {c.get('date_to','?')[:10]}",
          f"- **Examples:** {c['n_rows']} (train {c['n_train']}, test {c['n_test']}) from {c['n_snapshots']} snapshots (one every few days)",
          f"- **Positive rate:** train {c['positive_rate_train']:.0%}, test {c['positive_rate_test']:.0%}",
          f"- **Time split:** test snapshots after {c['split_cut'][:10]}; train snapshots end {c['horizon_days']} days earlier (gap prevents leakage)",
          f"- **Selected model (by cross-validation on train):** `{c['best_model']}` · shown in the app: **{'yes' if c['useful'] else 'no (does not beat the best simple baseline by the required margin)'}**", "",
          "## Results on the untouched test period", "",
          "| Model | CV ROC-AUC (train) | Test ROC-AUC | Test avg. precision | Brier |", "|---|---|---|---|---|"]
    for name, r in c["results"].items():
        cv = _f(r["cv_auc"]) + (f" ± {_f(r['cv_std'])}" if r["cv_std"] is not None else "")
        L.append(f"| {name} | {cv} | {_f(r['test_auc'])} | {_f(r['test_ap'])} | {_f(r['brier'])} |")
    L += ["", f"Random guessing gives ROC-AUC 0.5 and average precision ≈ {c['positive_rate_test']:.2f} (the positive rate).", "",
          "## Calibration (test)", "", "| Predicted | Observed | n |", "|---|---|---|"]
    L += [f"| {r['mean_predicted']:.2f} | {r['observed_rate']:.2f} | {r['n']} |" for r in c["calibration"]]
    L += ["", "## Permutation importance (drop in test ROC-AUC when a feature is shuffled)", "", "| Feature | Meaning | Importance |", "|---|---|---|"]
    L += [f"| {d['feature']} | {FEATURE_HELP[d['feature']]} | {d['importance']:.3f} ± {d['std']:.3f} |" for d in c["importance"]]
    L += ["", "## Limitations", "",
          "- Predicts *recurrence of reports*, which mixes real recurrence with reporting behaviour. It is a risk signal, not a measurement of waste.",
          "- Only established hotspots (DBSCAN clusters) are modelled; isolated reports are not.",
          "- Reporting bias (some areas report more) is learned too. Do not use as the only basis for decisions.",
          "- It does not replace the explainable priority score; it is shown beside it, labelled experimental."]
    return "\n".join(L) + "\n"


def write_markdown(card: dict, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(to_markdown(card), encoding="utf-8")
    return path
