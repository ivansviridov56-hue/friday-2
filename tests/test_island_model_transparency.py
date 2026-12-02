import pytest

from friday.island_model import IslandModel


def _measure(text: str) -> tuple[float, float]:
    return (6.0 * len(text), 14.0)


def test_default_island_is_opaque():
    m = IslandModel(_measure, 18.0)
    assert m.transparency == 0
    assert m.body_opacity == 1.0


def test_transparency_sets_body_opacity():
    m = IslandModel(_measure, 18.0)
    m.set_transparency(30)
    assert m.transparency == 30
    assert m.body_opacity == pytest.approx(0.7)
    m.set_transparency(100)
    assert m.body_opacity == pytest.approx(0.0)


def test_invalid_transparency_falls_back_to_default():
    m = IslandModel(_measure, 18.0)
    m.set_transparency(60)
    for bad in (101, -5, "abc", None):
        m.set_transparency(bad)
        assert m.transparency == 0
        assert m.body_opacity == 1.0
