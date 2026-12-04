"""Pure logic for the island 'glass' view: Windows blur modes and wallpaper veil."""

from __future__ import annotations

from collections.abc import Mapping

GLASS_MODES: tuple[str, ...] = ("acrylic", "mica", "gloss")
DEFAULT_GLASS_MODE = "acrylic"
GLASS_MODE_ENV = "FRIDAY_ISLAND_GLASS"

VEIL_COLORS: dict[str, str] = {
    "classic": "#0c0f1d",
    "windows": "#202020",
    "black": "#010101",
    "win11": "#202020",
}
DEFAULT_VEIL_COLOR = "#202020"

VEIL_MAX_ALPHA = 0.99
VEIL_IN_SECONDS = 0.4
VEIL_OUT_SECONDS = 1.0
VEIL_FALLBACK_SECONDS = 4.0
VEIL_RELEASE_DELAY_SECONDS = 0.5


def glass_mode_or_default(value: object) -> str:
    if isinstance(value, str) and value in GLASS_MODES:
        return value
    return DEFAULT_GLASS_MODE


def glass_mode_from_env(env: Mapping[str, str]) -> str:
    return glass_mode_or_default(env.get(GLASS_MODE_ENV, "").strip().lower())


def backdrop_brush_kind(view: str, mode: str, transparency: int) -> str | None:
    """Windows composition brush behind the island, or None when blur is inactive."""
    if view != "glass" or transparency <= 0:
        return None
    if mode in ("acrylic", "gloss"):
        return "host"
    if mode == "mica":
        return "wallpaper"
    return None


def gloss_sheen_opacity(view: str, mode: str, transparency: int) -> float:
    """Subtle top glass highlight strength (0..1) in 'glass' + 'gloss' mode."""
    if view != "glass" or mode != "gloss" or transparency <= 0:
        return 0.0
    return min(1.0, max(0.0, transparency / 30.0))


def veil_color_for(theme: str) -> str:
    return VEIL_COLORS.get(theme, DEFAULT_VEIL_COLOR)


class WallpaperVeil:
    """Fades in a cover over the blurred island when the wallpaper changes."""

    def __init__(self) -> None:
        self._alpha = 0.0
        self._active = False
        self._release_at: float | None = None

    @property
    def alpha(self) -> float:
        return self._alpha

    @property
    def active(self) -> bool:
        return self._active or self._alpha > 0.0

    def trigger(self, now: float, enabled: bool) -> None:
        if not enabled:
            self.clear()
            return
        self._active = True
        self._release_at = now + VEIL_FALLBACK_SECONDS

    def on_accent(self, now: float) -> None:
        if not self._active:
            return
        target = now + VEIL_RELEASE_DELAY_SECONDS
        self._release_at = (
            target if self._release_at is None else min(self._release_at, target)
        )

    def clear(self) -> None:
        self._active = False
        self._release_at = None
        self._alpha = 0.0

    def tick(self, dt: float, now: float, enabled: bool) -> None:
        if not enabled:
            self.clear()
            return
        if self._active and self._release_at is not None and now >= self._release_at:
            self._active = False
            self._release_at = None
        if dt <= 0:
            return
        if self._active:
            step = (VEIL_MAX_ALPHA / VEIL_IN_SECONDS) * dt
            self._alpha = min(VEIL_MAX_ALPHA, self._alpha + step)
        elif self._alpha > 0.0:
            step = (VEIL_MAX_ALPHA / VEIL_OUT_SECONDS) * dt
            self._alpha = max(0.0, self._alpha - step)
