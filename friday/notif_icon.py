"""Rounded-square PNG icon cache for Windows toast notifications on the island."""

from __future__ import annotations

import hashlib
import io
import logging
import threading
from pathlib import Path

from PIL import Image, ImageDraw, UnidentifiedImageError

log = logging.getLogger(__name__)

ICON_SIZE = 32
ICON_SCALE = 2
ICON_RADIUS = 8
FILE_PREFIX = "notif_icon_"
MAX_ICON_BYTES = 2_000_000
MAX_ICON_PIXELS = 4_000_000
MAX_CACHED_FILES = 32


def render_notif_icon(data: bytes) -> bytes | None:
    """Render raw app logo bytes into a rounded-square RGBA PNG, or None on invalid input."""
    if not data or len(data) > MAX_ICON_BYTES:
        return None
    try:
        with Image.open(io.BytesIO(data)) as source:
            if source.width * source.height > MAX_ICON_PIXELS:
                return None
            image = source.convert("RGBA")
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        return None
    side = min(image.size)
    if side <= 0:
        return None
    left, top = (image.width - side) // 2, (image.height - side) // 2
    image = image.crop((left, top, left + side, top + side))
    size = ICON_SIZE * ICON_SCALE
    image = image.resize((size, size), Image.Resampling.LANCZOS)
    big = size * 4
    mask = Image.new("L", (big, big), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, big - 1, big - 1), radius=ICON_RADIUS * ICON_SCALE * 4, fill=255
    )
    alpha = image.getchannel("A")
    rounded_alpha = mask.resize((size, size), Image.Resampling.LANCZOS)
    # Intersect existing alpha with the rounded-square mask so transparent PNG logos stay clean.
    combined = Image.composite(alpha, Image.new("L", (size, size), 0), rounded_alpha)
    image.putalpha(combined)
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


def safe_notif_icon_path(path: str, folder: Path) -> Path | None:
    """Validate that `path` points to a real cached notification icon inside `folder`."""
    try:
        candidate = Path(path).resolve()
        root = folder.resolve()
    except (OSError, ValueError):
        return None
    if candidate.parent != root:
        return None
    if not (candidate.name.startswith(FILE_PREFIX) and candidate.suffix == ".png"):
        return None
    return candidate if candidate.is_file() else None


class NotifIconCache:
    """Writes and deduplicates cached notification app icon PNGs inside `folder`."""

    def __init__(self, folder: Path) -> None:
        self._folder = folder
        self._paths: dict[str, Path] = {}
        self._order: list[str] = []
        self._lock = threading.Lock()

    def put(self, key: str, raw_logo: bytes) -> str:
        """Store `raw_logo` under `key` and return its PNG path (or '' if empty/invalid)."""
        if not raw_logo:
            return ""
        digest = hashlib.sha256(f"{key}\0".encode("utf-8") + raw_logo).hexdigest()[:16]
        with self._lock:
            existing = self._paths.get(digest)
            if existing is not None and existing.is_file():
                return str(existing)
        png = render_notif_icon(raw_logo)
        if png is None:
            return ""
        target = self._folder / f"{FILE_PREFIX}{digest}.png"
        with self._lock:
            try:
                self._folder.mkdir(parents=True, exist_ok=True)
                target.write_bytes(png)
            except OSError:
                log.warning("notification icon could not be written")
                return ""
            self._paths[digest] = target
            if digest not in self._order:
                self._order.append(digest)
            while len(self._order) > MAX_CACHED_FILES:
                evict = self._order.pop(0)
                old_path = self._paths.pop(evict, None)
                if old_path is not None:
                    try:
                        old_path.unlink(missing_ok=True)
                    except OSError:
                        pass
        return str(target)

    def close(self) -> None:
        with self._lock:
            self._paths.clear()
            self._order.clear()
            for old in self._folder.glob(f"{FILE_PREFIX}*.png"):
                try:
                    old.unlink()
                except OSError:
                    pass
