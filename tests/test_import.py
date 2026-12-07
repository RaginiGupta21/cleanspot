import sys

import pandas as pd

from config import settings
from db.connection import transaction
from db.repositories import reports as repo


def test_import_csv_roundtrip(tmp_db, tmp_path, monkeypatch):
    lat, lon = settings.MAP_CENTER
    csv = tmp_path / "c.csv"
    pd.DataFrame({"Created Date": ["2026-01-01 10:00", "2026-01-02 11:00", "bad", "2026-01-03 09:00"],
                  "Closed Date": ["2026-01-05 10:00", None, None, "2025-01-01"],
                  "Latitude": [lat, lat + 0.001, lat, 0.0], "Longitude": [lon, lon, lon, 0.0]}).to_csv(csv, index=False)
    from scripts import import_csv
    monkeypatch.setattr(sys, "argv", ["import", str(csv), "--since-days", "0"])
    import_csv.main()
    with transaction() as conn:
        df = repo.fetch_reports_df(conn, include_synthetic=False)
    assert len(df) == 2                                  # bad date and out-of-area row skipped
    assert set(df["status"]) == {"resolved", "verified"} and (df["is_synthetic"] == 0).all()
