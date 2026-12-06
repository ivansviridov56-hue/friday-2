"""Tests for rounded Windows notification app icon caching."""

from __future__ import annotations

import io
from pathlib import Path

from PIL import Image

from friday.notif_icon import (
    FILE_PREFIX,
    ICON_SCALE,
    ICON_SIZE,
    NotifIconCache,
    render_notif_icon,
    safe_notif_icon_path,
)


def _png_bytes(size: tuple[int, int] = (64, 64), color: tuple[int, int, int, int] = (50, 140, 240, 255)) -> bytes:
    out = io.BytesIO()
    Image.new("RGBA", size, color).save(out, format="PNG")
    return out.getvalue()


def test_render_notif_icon_rounds_corners_and_rejects_bad_bytes() -> None:
    png = render_notif_icon(_png_bytes((96, 64)))
    assert png is not None
    img = Image.open(io.BytesIO(png))
    expected = ICON_SIZE * ICON_SCALE
    assert img.size == (expected, expected)
    assert img.mode == "RGBA"
    assert img.getpixel((0, 0))[3] == 0
    assert img.getpixel((expected // 2, expected // 2))[3] == 255

    assert render_notif_icon(b"") is None
    assert render_notif_icon(b"not an image") is None


def test_icon_cache_deduplicates_validates_and_cleans_up(tmp_path: Path) -> None:
    cache = NotifIconCache(tmp_path)
    raw = _png_bytes()
    path1 = cache.put("Unigram", raw)
    path2 = cache.put("Unigram", raw)
    assert path1 == path2
    assert Path(path1).name.startswith(FILE_PREFIX)
    assert safe_notif_icon_path(path1, tmp_path) == Path(path1).resolve()
    assert safe_notif_icon_path(str(tmp_path.parent / "evil.png"), tmp_path) is None
    assert cache.put("Empty", b"") == ""

    cache.close()
    assert list(tmp_path.glob(f"{FILE_PREFIX}*.png")) == []
