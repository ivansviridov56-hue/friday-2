import pytest

from friday.island_model import IslandModel


def make_model() -> IslandModel:
    return IslandModel(lambda text: (len(text) * 7.0, 16.0), 16.0)


def test_glass_mode_and_brush_kind():
    m = make_model()
    assert m.glass_mode == "acrylic"
    assert m.backdrop_brush_kind is None

    m.set_view("glass")
    m.set_transparency(40)
    assert m.backdrop_brush_kind == "host"
    assert m.gloss_opacity == 0.0

    m.set_glass_mode("mica")
    assert m.backdrop_brush_kind == "wallpaper"

    m.set_glass_mode("gloss")
    assert m.backdrop_brush_kind == "host"
    assert m.gloss_opacity == 1.0

    m.set_view("matte", "both")
    assert m.backdrop_brush_kind is None
    assert m.gloss_opacity == 0.0


def test_veil_only_runs_for_transparent_glass():
    m = make_model()
    m.tick(0.01, 1.0)
    m.set_view("tint")
    m.set_transparency(60)
    m.wallpaper_changing()
    m.tick(0.4, 1.4)
    assert m.veil_alpha == 0.0

    m.set_view("glass")
    m.wallpaper_changing()
    for step in range(4):
        m.tick(0.1, 1.5 + step * 0.1)
    assert m.veil_alpha == pytest.approx(0.99)

    m.set_accent("#4cc2ff")
    now = 1.8
    for _ in range(18):
        now += 0.1
        m.tick(0.1, now)
    assert m.veil_alpha == 0.0


def test_switching_away_from_glass_clears_active_veil():
    m = make_model()
    m.tick(0.01, 1.0)
    m.set_view("glass")
    m.set_transparency(50)
    m.wallpaper_changing()
    m.tick(0.1, 1.1)
    assert m.veil_alpha > 0.0

    m.set_view("tint")
    assert m.veil_alpha == 0.0
