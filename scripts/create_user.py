"""Create an account from the command line (the only way to create the FIRST administrator).

    python scripts/create_user.py <username> --role admin
    python scripts/create_user.py ward5_officer --role authority --org "Ward 5 Sanitation Department"
    python scripts/create_user.py analyst1 --role analyst

The password is prompted (admin: 12+ characters, authority/analyst: 10+). Later, administrators create staff accounts
inside the app (Administration > Users).
"""
from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from db.migrations import init_db  # noqa: E402
from services import auth  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("username")
    ap.add_argument("--role", choices=["admin", "authority", "analyst", "citizen"], default="admin")
    ap.add_argument("--org", default="", help="organisation / department (required for authority)")
    ap.add_argument("--name", default="", help="display name")
    a = ap.parse_args()
    if a.role == "authority" and not a.org.strip():
        sys.exit("Authority accounts need --org (shown beside their official responses).")
    init_db()
    pw = getpass.getpass("Password: ")
    if pw != getpass.getpass("Repeat password: "):
        sys.exit("Passwords do not match.")
    try:
        auth.create_user(a.username, pw, a.role, display_name=a.name or a.username, organisation=a.org)
    except Exception as exc:
        sys.exit(f"Could not create account: {exc}")
    print(f"Created {a.role} account '{a.username}'.")


if __name__ == "__main__":
    main()
