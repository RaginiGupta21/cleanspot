"""LOCAL DEMO ONLY: create one account per role with known passwords so you can walk through the app.

    python scripts/create_demo_users.py

These credentials are public (they are printed in the docs). Never run this on a deployed or shared server.
Set CLEANSPOT_ENV=production to make this script refuse to run.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from db.connection import transaction  # noqa: E402
from db.migrations import init_db  # noqa: E402
from db.repositories import users as users_repo  # noqa: E402
from services import auth  # noqa: E402

DEMO = [
    ("demo_admin", "Demo-Admin-2026!", "admin", "Demo Administrator", ""),
    ("demo_authority", "Demo-Authority-2026", "authority", "Demo Officer", "Demo Municipal Sanitation Department"),
    ("demo_analyst", "Demo-Analyst-2026", "analyst", "Demo Analyst", ""),
    ("demo_citizen", "Demo-Citizen-2026", "citizen", "Demo Citizen", ""),
]


def main():
    if os.getenv("CLEANSPOT_ENV", "").lower() == "production":
        sys.exit("Refusing to create demo accounts when CLEANSPOT_ENV=production.")
    init_db()
    for username, pw, role, name, org in DEMO:
        with transaction() as conn:
            exists = users_repo.get_by_username(conn, username) is not None
        if exists:
            print(f"exists   {role:10s} {username}")
            continue
        auth.create_user(username, pw, role, display_name=name, organisation=org)
        print(f"created  {role:10s} {username}  /  {pw}")
    print("\nDemo accounts only. Do not use on a shared or public server.")


if __name__ == "__main__":
    main()
