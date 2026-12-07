import pytest

from config import settings
from db.migrations import init_db


@pytest.fixture()
def tmp_db(tmp_path, monkeypatch):
    """Point every path at a throw-away folder and create a fresh database."""
    monkeypatch.setattr(settings, "DATA_DIR", tmp_path)
    monkeypatch.setattr(settings, "DB_PATH", tmp_path / "t.db")
    monkeypatch.setattr(settings, "UPLOAD_DIR", tmp_path / "uploads")
    monkeypatch.setattr(settings, "EXPORT_DIR", tmp_path / "exports")
    monkeypatch.setattr(settings, "SALT_FILE", tmp_path / ".salt")
    monkeypatch.setattr(settings, "MODEL_DIR", tmp_path / "models")
    init_db()
    return tmp_path


def make_png(size=(64, 48), color=(10, 120, 40)):
    import io
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, "PNG")
    return buf.getvalue()
