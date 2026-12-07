"""Photo handling: validate, strip EXIF/GPS, resize, re-encode, random file name, SHA-256."""
from __future__ import annotations

import hashlib
import io
import uuid
from pathlib import Path

from PIL import Image, ImageOps

from config import settings

Image.MAX_IMAGE_PIXELS = 40_000_000  # guard against decompression bombs


class ImageError(ValueError):
    """Raised with a user-friendly message when an upload is rejected."""


def process_image(data: bytes) -> tuple[bytes, str]:
    """Return (clean_jpeg_bytes, sha256_of_original). Raises ImageError if invalid."""
    if not data:
        raise ImageError("The photo is empty.")
    if len(data) > settings.MAX_PHOTO_MB * 1024 * 1024:
        raise ImageError(f"Photo is larger than {settings.MAX_PHOTO_MB} MB.")
    try:
        with Image.open(io.BytesIO(data)) as probe:
            probe.verify()
        im = Image.open(io.BytesIO(data))
        if im.format not in settings.ALLOWED_IMAGE_FORMATS:
            raise ImageError("Only JPG or PNG photos are accepted.")
        im = ImageOps.exif_transpose(im)  # respect camera rotation before metadata is dropped
        im = im.convert("RGB")
    except ImageError:
        raise
    except Exception as exc:  # corrupt, truncated, or not an image
        raise ImageError("That file is not a valid image.") from exc
    im.thumbnail((settings.MAX_IMAGE_DIM, settings.MAX_IMAGE_DIM))
    out = io.BytesIO()
    im.save(out, format="JPEG", quality=85, optimize=True)  # no exif= argument -> metadata stripped
    return out.getvalue(), hashlib.sha256(data).hexdigest()


def save_image(data: bytes) -> tuple[str, str]:
    """Process and store a photo. Returns (random_file_name, sha256)."""
    clean, sha = process_image(data)
    settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4().hex}.jpg"
    (settings.UPLOAD_DIR / name).write_bytes(clean)
    return name, sha


def image_path(name: str) -> Path:
    return settings.UPLOAD_DIR / Path(name).name  # .name blocks path traversal


def delete_image(name: str) -> None:
    image_path(name).unlink(missing_ok=True)
