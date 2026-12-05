"""A click outside the island closes a hotkey-opened panel."""

from __future__ import annotations

import pytest

from friday.island_model import CAP_H, IslandModel
from friday.island_mouse import ClickWatcher, buttons_down
from friday.island_panel import PANEL_H, PANEL_W

ORIGIN = (960.0, CAP_H / 2)


def make(mode: str) -> IslandModel:
    model = IslandModel(lambda text: (len(text) * 7.0, 16.0), 16.0, eye_seed=1)
    model.set_expand_mode(mode)
    return model


def run(model: IslandModel, seconds: float, x: float, y: float, now: float = 0.0) -> float:
    for _ in range(int(round(seconds / 0.02))):
        now += 0.02
        model.set_pointer(x, y, *ORIGIN)
        model.tick(0.02, now)
    return now


def click(model: IslandModel, x: float, y: float) -> None:
    model.click_at(x, y, *ORIGIN)


# ------------------------------------------------------------- the watcher
def test_a_click_is_reported_once_per_press() -> None:
    watcher = ClickWatcher()
    samples = [False, True, True, True, False, False, True, False]
    assert [watcher.update(s) for s in samples] == [
        False, True, False, False, False, False, True, False,
    ]


def test_buttons_are_never_down_off_windows(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("friday.island_mouse.sys.platform", "linux")
    assert buttons_down() is False


# --------------------------------------------------------------- the model
def test_a_click_outside_closes_a_key_opened_panel() -> None:
    model = make("keys")
    model.toggle_panel()
    now = run(model, 1.0, 960, 5)
    assert model.key_panel_open
    click(model, 100, 500)
    assert not model.panel.wanted_open
    assert not model.key_panel_open
    run(model, 1.0, 100, 500, now)
    assert (model.body_w, model.body_h) != (PANEL_W, PANEL_H)


def test_a_click_inside_the_panel_keeps_it_open() -> None:
    model = make("keys")
    model.toggle_panel()
    run(model, 1.0, 960, 5)
    click(model, 960, 5)  # on the island
    click(model, 960 + PANEL_W / 2 - 5, PANEL_H - 5)  # near the bottom-right corner
    assert model.panel.wanted_open


def test_a_click_just_outside_the_panel_closes_it() -> None:
    model = make("keys")
    model.toggle_panel()
    run(model, 1.0, 960, 5)
    click(model, 960, PANEL_H + 2)
    assert not model.panel.wanted_open


def test_a_click_outside_does_not_close_a_hover_opened_panel() -> None:
    model = make("both")
    run(model, 1.5, 960, 5)
    assert model.panel.wanted_open
    assert not model.key_panel_open
    click(model, 100, 500)
    assert model.panel.wanted_open


def test_after_a_click_close_the_hotkey_opens_the_panel_again() -> None:
    model = make("keys")
    model.toggle_panel()
    run(model, 0.5, 960, 5)
    click(model, 100, 500)
    model.toggle_panel()
    assert model.panel.wanted_open


def test_keys_enabled_follows_the_mode() -> None:
    assert make("keys").keys_enabled and make("both").keys_enabled
    assert not make("off").keys_enabled and not make("hover").keys_enabled
