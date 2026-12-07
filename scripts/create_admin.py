"""Create an admin account:  python scripts/create_admin.py <username>   (password is prompted)"""
from __future__ import annotations

import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from db.migrations import init_db  # noqa: E402
from services import auth  # noqa: E402


def main():
    if len(sys.argv) < 2:
        sys.exit("Usage: python scripts/create_admin.py <username>")
    init_db()
    pw = getpass.getpass("Password (min 10 chars): ")
    if pw != getpass.getpass("Repeat password: "):
        sys.exit("Passwords do not match.")
    try:
        auth.create_admin(sys.argv[1], pw)
    except Exception as exc:
        sys.exit(f"Could not create admin: {exc}")
    print(f"Admin '{sys.argv[1]}' created.")


if __name__ == "__main__":
    main()
