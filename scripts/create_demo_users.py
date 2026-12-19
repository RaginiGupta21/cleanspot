"""LOCAL DEMO ONLY: create one account per role with known passwords so you can walk through the app.

    python scripts/create_demo_users.py

These credentials are public (they are printed in the docs). Never run this on a deployed or shared server that holds real data.
The script refuses to run when CLEANSPOT_ENV=production.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from db.migrations import init_db  # noqa: E402
from services.demo_data import DEMO_ACCOUNTS, create_demo_accounts  # noqa: E402


def main():
    init_db()
    try:
        results = create_demo_accounts()
    except RuntimeError as exc:
        sys.exit(str(exc))
    pw = {u: p for u, p, *_ in DEMO_ACCOUNTS}
    for username, role, created in results:
        print(f"{'created ' if created else 'exists  '} {role:10s} {username}" + (f"  /  {pw[username]}" if created else ""))
    print("\nDemo accounts only. Do not use on a shared or public server that holds real data.")


if __name__ == "__main__":
    main()
