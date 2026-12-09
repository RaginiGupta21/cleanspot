"""SQL for reports, photos and status history. All queries are parameterised."""
from __future__ import annotations

import pandas as pd

from services import geo

OPEN_STATUSES = ("new", "verified")
_DATE_COLS = ("created_at", "updated_at", "resolved_at")


def insert_report(conn, *, public_id, category, description, severity, latitude, longitude,
                  location_label, reporter_hash, status="new", is_synthetic=0,
                  created_at=None, resolved_at=None, resolution_source=None) -> int:
    cols = {
        "public_id": public_id, "category": category, "description": description,
        "severity": severity, "latitude": latitude, "longitude": longitude,
        "location_label": location_label, "reporter_hash": reporter_hash,
        "status": status, "is_synthetic": int(is_synthetic),
        "resolution_source": resolution_source,
    }
    if created_at:
        cols["created_at"] = created_at
        cols["updated_at"] = resolved_at or created_at
    if resolved_at:
        cols["resolved_at"] = resolved_at
    names = ", ".join(cols)  # static column names, never user input
    marks = ", ".join("?" for _ in cols)
    return conn.execute(f"INSERT INTO reports ({names}) VALUES ({marks})", list(cols.values())).lastrowid


def add_status_history(conn, report_id, old, new, actor, note=None, created_at=None):
    if created_at:
        conn.execute("INSERT INTO status_history (report_id, old_status, new_status, actor, note, created_at)"
                     " VALUES (?,?,?,?,?,?)", (report_id, old, new, actor, note, created_at))
    else:
        conn.execute("INSERT INTO status_history (report_id, old_status, new_status, actor, note)"
                     " VALUES (?,?,?,?,?)", (report_id, old, new, actor, note))


def add_photo(conn, report_id, file_name, sha256, kind="before"):
    conn.execute("INSERT INTO report_photos (report_id, file_name, sha256, kind) VALUES (?,?,?,?)",
                 (report_id, file_name, sha256, kind))


def photo_hash_exists(conn, sha256: str) -> bool:
    return conn.execute("SELECT 1 FROM report_photos WHERE sha256=? LIMIT 1", (sha256,)).fetchone() is not None


def get_by_public_id(conn, public_id: str):
    return conn.execute("SELECT * FROM reports WHERE public_id=?", (public_id,)).fetchone()


def get_by_id(conn, report_id: int):
    return conn.execute("SELECT * FROM reports WHERE id=?", (report_id,)).fetchone()


def public_id_exists(conn, public_id: str) -> bool:
    return conn.execute("SELECT 1 FROM reports WHERE public_id=?", (public_id,)).fetchone() is not None


def get_photos(conn, report_id: int):
    return conn.execute("SELECT * FROM report_photos WHERE report_id=? ORDER BY id", (report_id,)).fetchall()


def get_history(conn, report_id: int):
    return conn.execute("SELECT * FROM status_history WHERE report_id=? ORDER BY id", (report_id,)).fetchall()


def update_status(conn, report_id: int, new_status: str, resolution_source: str | None = None):
    if new_status == "resolved":
        conn.execute("UPDATE reports SET status=?, resolution_source=?, resolved_at=datetime('now'),"
                     " updated_at=datetime('now') WHERE id=?", (new_status, resolution_source, report_id))
    else:
        conn.execute("UPDATE reports SET status=?, resolution_source=NULL, resolved_at=NULL,"
                     " updated_at=datetime('now') WHERE id=?", (new_status, report_id))


def count_by_reporter_since(conn, reporter_hash: str, since: str) -> int:
    return conn.execute("SELECT COUNT(*) FROM reports WHERE reporter_hash=? AND created_at>=?",
                        (reporter_hash, since)).fetchone()[0]


def count_since(conn, since: str) -> int:
    return conn.execute("SELECT COUNT(*) FROM reports WHERE created_at>=? AND is_synthetic=0", (since,)).fetchone()[0]


def count_synthetic(conn) -> int:
    return conn.execute("SELECT COUNT(*) FROM reports WHERE is_synthetic=1").fetchone()[0]


def count_all(conn, include_synthetic: bool) -> int:
    return conn.execute("SELECT COUNT(*) FROM reports WHERE (?=1 OR is_synthetic=0)",
                        (int(include_synthetic),)).fetchone()[0]


def count_active(conn, include_synthetic: bool) -> int:
    """Reports that take part in analytics (everything except rejected)."""
    return conn.execute("SELECT COUNT(*) FROM reports WHERE status != 'rejected' AND (?=1 OR is_synthetic=0)",
                        (int(include_synthetic),)).fetchone()[0]


def delete_synthetic(conn):
    conn.execute("DELETE FROM reports WHERE is_synthetic=1")  # cascades to photos/feedback/history
    conn.execute("DELETE FROM analytics_runs WHERE include_synthetic=1")


def find_nearby(conn, lat, lon, radius_m, *, statuses=OPEN_STATUSES, category=None, since=None,
                reporter_hash=None, include_synthetic=False, limit=20) -> list[dict]:
    """Reports within radius_m. SQL bounding-box prefilter, then exact haversine in Python."""
    dlat, dlon = geo.bbox_deltas(lat, radius_m)
    sql = ("SELECT id, public_id, category, severity, latitude, longitude, status, created_at "
           "FROM reports WHERE latitude BETWEEN ? AND ? AND longitude BETWEEN ? AND ?")
    params: list = [lat - dlat, lat + dlat, lon - dlon, lon + dlon]
    if statuses:
        sql += f" AND status IN ({','.join('?' for _ in statuses)})"
        params += list(statuses)
    if category:
        sql += " AND category=?"
        params.append(category)
    if since:
        sql += " AND created_at>=?"
        params.append(since)
    if reporter_hash:
        sql += " AND reporter_hash=?"
        params.append(reporter_hash)
    if not include_synthetic:
        sql += " AND is_synthetic=0"
    out = []
    for r in conn.execute(sql, params).fetchall():
        d = float(geo.haversine_m(lat, lon, r["latitude"], r["longitude"]))
        if d <= radius_m:
            out.append({**dict(r), "distance_m": round(d)})
    out.sort(key=lambda x: x["distance_m"])
    return out[:limit]


def fetch_reports_df(conn, include_synthetic: bool = False) -> pd.DataFrame:
    """All reports as a DataFrame (internal use: includes reporter_hash and exact coordinates)."""
    sql = """
      SELECT r.id, r.public_id, r.category, r.description, r.severity, r.latitude, r.longitude,
             r.location_label, r.status, r.resolution_source, r.reporter_hash, r.is_synthetic,
             r.created_at, r.updated_at, r.resolved_at,
             (SELECT COUNT(*) FROM report_photos p WHERE p.report_id = r.id) AS n_photos
      FROM reports r WHERE (:syn = 1 OR r.is_synthetic = 0) ORDER BY r.created_at DESC
    """
    df = pd.read_sql_query(sql, conn, params={"syn": int(include_synthetic)})
    for c in _DATE_COLS:
        df[c] = pd.to_datetime(df[c])
    return df
