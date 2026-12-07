import io

import pytest
from PIL import Image

from services import image_service
from tests.conftest import make_png


def test_exif_stripped_and_jpeg_output(tmp_db):
    im = Image.new("RGB", (80, 60), (200, 10, 10))
    exif = Image.Exif()
    exif[0x010F] = "SecretCam"          # camera make
    buf = io.BytesIO()
    im.save(buf, "JPEG", exif=exif.tobytes())
    assert Image.open(io.BytesIO(buf.getvalue())).getexif().get(0x010F) == "SecretCam"
    clean, sha = image_service.process_image(buf.getvalue())
    out = Image.open(io.BytesIO(clean))
    assert out.format == "JPEG" and len(out.getexif()) == 0 and len(sha) == 64


def test_resize_large(tmp_db):
    clean, _ = image_service.process_image(make_png((3000, 2000)))
    assert max(Image.open(io.BytesIO(clean)).size) <= 1280


def test_rejects_non_image_empty_and_oversize(tmp_db):
    for bad in (b"", b"not an image at all", b"\x00" * (6 * 1024 * 1024)):
        with pytest.raises(image_service.ImageError):
            image_service.process_image(bad)


def test_rejects_gif(tmp_db):
    buf = io.BytesIO()
    Image.new("P", (10, 10)).save(buf, "GIF")
    with pytest.raises(image_service.ImageError):
        image_service.process_image(buf.getvalue())


def test_save_uses_random_name_and_blocks_traversal(tmp_db):
    name, _ = image_service.save_image(make_png())
    assert name.endswith(".jpg") and len(name) > 20
    assert image_service.image_path("../../etc/passwd").parent == tmp_db / "uploads"
