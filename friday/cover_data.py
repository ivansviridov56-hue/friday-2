"""Turns raw cover bytes into a data URL the page can show."""

from __future__ import annotations

import base64
import io
import logging

logger = logging.getLogger(__name__)

# The music circle is 44 px; 256 px keeps it sharp on high-DPI screens while the
# page decodes a tiny image instead of the full system thumbnail.
MAX_COVER_SIDE = 256


def _shrink(data: bytes, mime: str) -> bytes:
    """Return the cover scaled to MAX_COVER_SIDE; the original bytes if it is small or unreadable."""
    try:
        from PIL import Image

        with Image.open(io.BytesIO(data)) as img:
            if max(img.size) <= MAX_COVER_SIDE:
                return data
            img.load()
            small = img.copy()
        small.thumbnail((MAX_COVER_SIDE, MAX_COVER_SIDE), Image.Resampling.LANCZOS)
        out = io.BytesIO()
        if mime == "image/jpeg":
            small.convert("RGB").save(out, "JPEG", quality=90, optimize=True)
        else:
            small.save(out, "PNG", optimize=True)
        return out.getvalue()
    except Exception:
        logger.warning("Cover downscale failed, sending the original", exc_info=True)
        return data


def to_data_url(data: bytes | None) -> str | None:
    """PNG or JPEG bytes -> data URL (shrunk); None for empty or unknown data."""
    if not data:
        return None
    if data.startswith(b"\x89PNG"):
        mime = "image/png"
    elif data.startswith(b"\xff\xd8"):
        mime = "image/jpeg"
    else:
        return None
    data = _shrink(data, mime)
    return f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"
