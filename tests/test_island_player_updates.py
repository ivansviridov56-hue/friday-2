"""Player bindings should be quiet while hidden and current on first reveal."""
from pathlib import Path
from unittest.mock import Mock

import pytest

from friday.island_model import IslandModel
from friday.island_player_updates import PlayerUpdates
from friday.island_track import TrackInfo

TRACK = TrackInfo("Song", "Artist", True, 5, 120)


def model_with_track():
    model = IslandModel(lambda _: (10, 15), 15, eye_seed=1)
    model.set_track(TRACK, 0)
    return model


def test_hidden_player_skips_progress_and_icons(monkeypatch):
    model = model_with_track()
    updates = PlayerUpdates()
    monkeypatch.setattr(model, "track_position", Mock(side_effect=AssertionError))
    monkeypatch.setattr("friday.island_player_updates.button_icons", Mock(side_effect=AssertionError))
    for i in range(120):
        model.tick(1 / 60, i / 60)
        assert not updates.refresh(model, i / 60)


def test_progress_is_current_on_first_visible_frame_and_reopening():
    model = model_with_track()
    updates = PlayerUpdates()
    for start in (0, 60):
        model.set_panel(True)
        for i in range(1, 61):
            now = start + i / 60
            model.tick(1 / 60, now)
            changes = updates.refresh(model, now)
            if model.cover_alpha > 0:
                assert changes.controls and changes.clock and changes.progress
                assert updates.view[0] == pytest.approx((now + 5) / 120)
                assert updates.icons == model.button_icons
                break
        else:
            pytest.fail("Panel never appeared")
        model.set_panel(False)
        for i in range(60):
            model.tick(1 / 60, now + i / 60)
            updates.refresh(model, now + i / 60)
        assert not updates.refresh(model, now + 1)


def test_playback_does_not_refresh_unchanged_controls_or_clock():
    model = model_with_track()
    updates = PlayerUpdates()
    model.set_panel(True)
    for i in range(60):
        model.tick(1 / 60, i / 60)
    updates.refresh(model, 1)
    changes = updates.refresh(model, 1.1)
    assert changes.progress and not changes.clock and not changes.controls
    assert updates.refresh(model, 2).clock
    model.set_track(TrackInfo("Song", "Artist", False, 32, 120), 2)
    model.tick(0.05, 2.05)
    assert updates.refresh(model, 2.05).controls
    assert updates.icons == model.button_icons
    assert updates.view[1] == "0:32"
    assert not updates.refresh(model, 2.2)


def test_qt_player_properties_are_not_bound_to_the_frame_signal():
    source = (Path(__file__).parents[1] / "friday/island_quick.py").read_text(encoding="utf-8")
    for signal, names in [
        ("controlsChanged", ("buttonIcons", "buttonPress", "buttonHover", "buttonOpacity", "seekBar")),
        ("progressChanged", ("trackProgress",)),
        ("clockChanged", ("trackElapsed", "trackTotal")),
    ]:
        for name in names:
            decorator = source.split(f"def {name}(", 1)[0].splitlines()[-2]
            assert f"notify={signal}" in decorator
        assert f"self.{signal}.emit()" in source
