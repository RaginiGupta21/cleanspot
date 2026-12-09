"""Backward-compatible shortcut:  python scripts/create_admin.py <username>   (same as create_user.py --role admin)"""
import subprocess
import sys
from pathlib import Path

if len(sys.argv) < 2:
    sys.exit("Usage: python scripts/create_admin.py <username>")
sys.exit(subprocess.call([sys.executable, str(Path(__file__).with_name("create_user.py")), sys.argv[1], "--role", "admin"]))
