"""Make hosted 'secrets' behave like environment variables.

Streamlit Community Cloud keeps settings in a Secrets box (TOML). CleanSpot reads plain environment variables, so at start-up
this copies every CLEANSPOT_* secret into the environment (without overriding anything already set).
"""
from __future__ import annotations

from collections.abc import Mapping, MutableMapping


def export_secrets_to_environ(secrets: Mapping, environ: MutableMapping) -> list[str]:
    """Copy simple CLEANSPOT_* values. Returns the names that were set (never their values)."""
    done = []
    for key in list(secrets):
        name = str(key)
        value = secrets[key]
        if name.startswith("CLEANSPOT_") and name not in environ and isinstance(value, (str, int, float, bool)):
            environ[name] = str(value)
            done.append(name)
    return done


def apply_streamlit_secrets() -> list[str]:
    """Call once, before the settings module is imported. Silent when no secrets exist (local runs)."""
    import os

    try:
        import streamlit as st

        return export_secrets_to_environ(st.secrets, os.environ)
    except Exception:  # noqa: BLE001 - no secrets file is the normal case on a laptop
        return []
