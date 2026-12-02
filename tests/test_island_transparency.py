import json

import pytest

from friday.island_transparency import default_percent, opacity_for, percent_for
from friday.settings_store import SettingsStore
from friday.theme import THEMES


def test_every_theme_starts_opaque():
    for theme in THEMES:
        assert default_percent(theme) == 0


def test_percent_for_uses_the_saved_value():
    assert percent_for("black", {"black": 35}) == 35


def test_percent_for_falls_back_to_the_default():
    assert percent_for("black", {}) == 0
    assert percent_for("black", {"classic": 50}) == 0
    assert percent_for("black", {"black": 500}) == 0


def test_opacity_for_the_ends_and_the_middle():
    assert opacity_for(0) == 1.0
    assert opacity_for(100) == 0.0
    assert opacity_for(40) == pytest.approx(0.6)


@pytest.mark.parametrize("bad", [-1, 101, None, "50", True, float("nan")])
def test_opacity_for_rejects_bad_values(bad):
    with pytest.raises(ValueError):
        opacity_for(bad)


def test_store_keeps_island_percents(tmp_path):
    store = SettingsStore(tmp_path / "settings.json")
    store.save({"island_transparency": {"black": 30, "win11": 70}})
    assert store.load() == {"island_transparency": {"black": 30, "win11": 70}}


def test_island_and_window_percents_are_independent(tmp_path):
    store = SettingsStore(tmp_path / "settings.json")
    store.save({"transparency": {"black": 10}, "island_transparency": {"black": 80}})
    loaded = store.load()
    assert loaded["transparency"] == {"black": 10}
    assert loaded["island_transparency"] == {"black": 80}


def test_store_drops_bad_island_values(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(
        json.dumps(
            {
                "island_transparency": {
                    "black": 300,
                    "nope": 10,
                    "win11": "x",
                    "classic": 20,
                }
            }
        ),
        encoding="utf-8",
    )
    assert SettingsStore(path).load() == {"island_transparency": {"classic": 20}}


def test_store_without_island_percents_has_no_key(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"theme": "black"}), encoding="utf-8")
    assert "island_transparency" not in SettingsStore(path).load()
