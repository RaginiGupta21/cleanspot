"""Export an anonymised CSV (no reporter hashes, rounded coordinates).

    python scripts/export_dataset.py [--synthetic] [--descriptions]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from db.migrations import init_db  # noqa: E402
from services import export_service  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--descriptions", action="store_true", help="include PII-redacted descriptions")
    a = ap.parse_args()
    init_db()
    print("Wrote", export_service.write_csv(a.synthetic, a.descriptions))


if __name__ == "__main__":
    main()
