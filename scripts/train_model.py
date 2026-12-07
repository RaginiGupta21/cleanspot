"""Train and evaluate the recurrence-risk model, then write the model card.

    python scripts/train_model.py --synthetic     # demo/validation on synthetic data
    python scripts/train_model.py                 # real community data (needs enough weeks of reports)
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402

from analytics import recurrence  # noqa: E402
from db.migrations import init_db  # noqa: E402
from services import model_card  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--synthetic", action="store_true", help="train on synthetic demo data")
    a = ap.parse_args()
    init_db()
    try:
        _, card = recurrence.train_from_db(a.synthetic)
    except ValueError as exc:
        sys.exit(f"Cannot train yet: {exc}")
    rows = [{"model": k, **{m: (None if v is None else round(v, 3)) for m, v in r.items()}} for k, r in card["results"].items()]
    print(pd.DataFrame(rows).to_string(index=False))
    print(f"\nBest by cross-validation: {card['best_model']}  |  useful for UI: {card['useful']}")
    out = model_card.write_markdown(card, Path("docs/MODEL_CARD.md"))
    print("Model card written to", out)


if __name__ == "__main__":
    main()
