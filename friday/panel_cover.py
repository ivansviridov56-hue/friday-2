"""The cover for the island panel: a small rounded square in a temporary PNG file.

The main program makes the file from the cover the window already gets (`CoverChanged`)
and tells the island its path. The island only opens files from the cache folder.
A copy of the last cover is kept outside the cache, to be shown after a restart.
"""

from __future__ import annotations

import base64
import binascii
import io
import logging
import threading
from collections.abc import Callable
from pathlib import Path

from PIL import Image, ImageDraw, UnidentifiedImageError

from friday.island_player import COVER_RADIUS, COVER_SIZE
from friday.track_swap import track_tag
from friday.ui_events import CoverChanged

log = logging.getLogger(__name__)

SCALE = 2  # drawn at twice the size so it stays sharp on a high-DPI screen
FILE_PREFIX = "panel_cover_"
MAX_SOURCE_BYTES = 8_000_000
MAX_SOURCE_PIXELS = 50_000_000


def cache_folder(root: Path) -> Path:
    """Where panel covers live (git-ignored): the writer and the island must agree."""
    return root / "data" / "cache"


def data_url_bytes(url: str | None) -> bytes | None:
    """Image bytes from a PNG / JPEG data URL, None for anything else."""
    if not url or not url.startswith(("data:image/png;base64,", "data:image/jpeg;base64,")):
        return None
    try:
        data = base64.b64decode(url.split(",", 1)[1], validate=True)
    except (binascii.Error, ValueError):
        return None
    return data if 0 < len(data) <= MAX_SOURCE_BYTES else None


def render_cover(data: bytes) -> bytes | None:
    """PNG bytes of a centred square crop with rounded corners; None if it is not an image."""
    try:
        with Image.open(io.BytesIO(data)) as source:
            if source.width * source.height > MAX_SOURCE_PIXELS:
                return None
            image = source.convert("RGBA")
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        return None
    side = min(image.size)
    left, top = (image.width - side) // 2, (image.height - side) // 2
    image = image.crop((left, top, left + side, top + side))
    size = COVER_SIZE * SCALE
    image = image.resize((size, size), Image.Resampling.LANCZOS)
    big = size * 4  # the mask is drawn larger and shrunk, for smooth corners
    mask = Image.new("L", (big, big), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, big - 1, big - 1), radius=COVER_RADIUS * SCALE * 4, fill=255
    )
    image.putalpha(mask.resize((size, size), Image.Resampling.LANCZOS))
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


def safe_cover_path(path: str, folder: Path) -> Path | None:
    """The file when it is one of ours: in `folder`, named like a panel cover, existing."""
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


class PanelCoverWriter:
    """Listens to CoverChanged, writes the panel cover and passes its path on."""

    def __init__(
        self, send: Callable[..., None], folder: Path, keep: Path | None = None
    ) -> None:
        self._send = send
        self._folder = folder
        self._keep = keep
        self._count = 0
        self._last: str | None = None
        self._last_tag = ""
        self._path = ""
        self._lock = threading.Lock()

    def on_event(self, event: object) -> None:
        # idle = no track at all: the panel keeps showing the last cover
        if isinstance(event, CoverChanged) and not event.idle:
            tag = track_tag(*event.track) if event.track else ""
            self.update(event.image, tag)

    def restore(self) -> None:
        """Show the cover kept from the last run, if there is one."""
        if self._keep is None:
            return
        try:
            png = self._keep.read_bytes()
        except OSError:
            return
        with self._lock:
            path = self._save(png)
            if path is not None:
                self._last = "kept"  # so that "this track has no cover" still clears it
                self._path = str(path)
                self._send(self._path)

    def update(self, image: str | None, tag: str = "") -> None:
        """`tag` says which track the cover belongs to (see track_swap.py)."""
        with self._lock:
            if image == self._last:
                if tag != self._last_tag:  # the next track has the very same cover
                    self._last_tag = tag
                    self._announce(self._path, tag)
                return
            self._last, self._last_tag = image, tag
            path = self._write(image)
            self._path = str(path) if path is not None else ""
            self._announce(self._path, tag)
            self._clean(keep=path)

    def _announce(self, path: str, tag: str) -> None:
        if tag:
            self._send(path, tag)
        else:
            self._send(path)

    def _write(self, image: str | None) -> Path | None:
        data = data_url_bytes(image)
        png = render_cover(data) if data is not None else None
        self._remember(png)
        return None if png is None else self._save(png)

    def _remember(self, png: bytes | None) -> None:
        if self._keep is None:
            return
        try:
            if png is None:
                self._keep.unlink(missing_ok=True)
            else:
                self._keep.parent.mkdir(parents=True, exist_ok=True)
                self._keep.write_bytes(png)
        except OSError:
            log.warning("the last panel cover could not be kept")

    def _save(self, png: bytes) -> Path | None:
        self._count += 1
        # a new name every time, so Qt never serves the old picture from its cache
        path = self._folder / f"{FILE_PREFIX}{self._count}.png"
        try:
            self._folder.mkdir(parents=True, exist_ok=True)
            path.write_bytes(png)
        except OSError:
            log.warning("panel cover could not be written")
            return None
        return path

    def _clean(self, keep: Path | None) -> None:
        for old in self._folder.glob(f"{FILE_PREFIX}*.png"):
            if keep is not None and old == keep:
                continue
            try:
                old.unlink()
            except OSError:
                pass

    def close(self) -> None:
        with self._lock:
            self._clean(keep=None)
