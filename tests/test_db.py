import sqlite3

import pytest

from db.connection import get_conn, transaction
from db.repositories import reports as repo


def _insert(conn, **kw):
    base = dict(public_id="CS-AAAAAA", category="other", description=None, severity=2, latitude=28.6,
                longitude=77.2, location_label=None, reporter_hash="h")
    base.update(kw)
    return repo.insert_report(conn, **base)


def test_foreign_keys_on(tmp_db):
    conn = get_conn()
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    conn.close()


def test_check_constraints(tmp_db):
    with pytest.raises(sqlite3.IntegrityError):
        with transaction() as conn:
            _insert(conn, severity=9)
    with pytest.raises(sqlite3.IntegrityError):
        with transaction() as conn:
            _insert(conn, category="nonsense")
    with pytest.raises(sqlite3.IntegrityError):
        with transaction() as conn:
            _insert(conn, latitude=123)


def test_unique_public_id_and_rollback(tmp_db):
    with transaction() as conn:
        _insert(conn)
    with pytest.raises(sqlite3.IntegrityError):
        with transaction() as conn:
            _insert(conn)
    with transaction() as conn:
        assert conn.execute("SELECT COUNT(*) FROM reports").fetchone()[0] == 1


def test_cascade_delete(tmp_db):
    with transaction() as conn:
        rid = _insert(conn)
        repo.add_status_history(conn, rid, None, "new", "system")
        repo.add_photo(conn, rid, "x.jpg", "abc")
    with transaction() as conn:
        conn.execute("DELETE FROM reports WHERE id=?", (rid,))
    with transaction() as conn:
        assert conn.execute("SELECT COUNT(*) FROM status_history").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM report_photos").fetchone()[0] == 0


def test_find_nearby_radius(tmp_db):
    with transaction() as conn:
        _insert(conn, public_id="CS-NEAR11", latitude=28.6000, longitude=77.2000)
        _insert(conn, public_id="CS-FAR111", latitude=28.6100, longitude=77.2000)  # ~1.1 km away
        hits = repo.find_nearby(conn, 28.6001, 77.2000, 50)
    assert [h["public_id"] for h in hits] == ["CS-NEAR11"]
