import re

import pytest

from friday.island_glass import (
    DEFAULT_GLASS_MODE,
    GLASS_MODES,
    VEIL_COLORS,
    VEIL_MAX_ALPHA,
    WallpaperVeil,
    backdrop_brush_kind,
    glass_mode_from_env,
    glass_mode_or_default,
    gloss_sheen_opacity,
    veil_color_for,
)
from friday.theme import THEMES


def test_glass_mode_defaults_and_env():
    for mode in GLASS_MODES:
        assert glass_mode_or_default(mode) == mode
    for bad in ("", "other", None, 5):
        assert glass_mode_or_default(bad) == DEFAULT_GLASS_MODE
    assert glass_mode_from_env({"FRIDAY_ISLAND_GLASS": "MICA"}) == "mica"
    assert glass_mode_from_env({}) == DEFAULT_GLASS_MODE


@pytest.mark.parametrize(
    ("view", "mode", "percent", "expected"),
    [
        ("tint", "acrylic", 50, None),
        ("matte", "acrylic", 50, None),
        ("glass", "acrylic", 0, None),
        ("glass", "acrylic", 40, "host"),
        ("glass", "gloss", 40, "host"),
        ("glass", "mica", 40, "wallpaper"),
    ],
)
def test_backdrop_brush_kind(view, mode, percent, expected):
    assert backdrop_brush_kind(view, mode, percent) == expected


def test_gloss_sheen_opacity():
    assert gloss_sheen_opacity("tint", "gloss", 50) == 0.0
    assert gloss_sheen_opacity("glass", "acrylic", 50) == 0.0
    assert gloss_sheen_opacity("glass", "gloss", 0) == 0.0
    assert 0.0 < gloss_sheen_opacity("glass", "gloss", 15) < 1.0
    assert gloss_sheen_opacity("glass", "gloss", 30) == 1.0


@pytest.mark.parametrize("theme", THEMES)
def test_veil_colors_cover_all_themes(theme):
    assert re.fullmatch(r"#[0-9a-f]{6}", VEIL_COLORS[theme])
    assert veil_color_for(theme) == VEIL_COLORS[theme]


def test_veil_lifecycle_and_disable():
    veil = WallpaperVeil()
    veil.trigger(0.0, enabled=False)
    assert veil.alpha == 0.0

    veil.trigger(10.0, enabled=True)
    veil.tick(0.4, 10.4, enabled=True)
    assert veil.alpha == pytest.approx(VEIL_MAX_ALPHA)

    veil.on_accent(11.0)
    veil.tick(0.4, 11.4, enabled=True)
    assert veil.alpha == pytest.approx(VEIL_MAX_ALPHA)
    veil.tick(0.2, 11.6, enabled=True)
    veil.tick(1.0, 12.6, enabled=True)
    assert veil.alpha == 0.0
    assert veil.active is False

    veil.trigger(20.0, enabled=True)
    veil.tick(0.2, 20.2, enabled=True)
    veil.tick(0.1, 20.3, enabled=False)
    assert veil.alpha == 0.0
