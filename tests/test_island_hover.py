"""Hover for the island panel: the zone, the delays, and the model + stdin wiring."""

from __future__ import annotations

import io

import pytest

from friday.island_bridge import IslandBridge
from friday.island_hover import (
    CLOSE_DELAY_S,
    OPEN_DELAY_S,
    HoverTracker,
    pointer_in_zone,
)
from friday.island_model import CAP_H, CAP_W, IslandModel
from friday.island_panel import PANEL_H, PANEL_W
from friday.island_process import IslandProcess
from friday.ui_events import IslandExpandChanged, UiEventBus

ORIGIN = (960.0, CAP_H / 2)  # centre of the collapsed island on a 1920 px screen


def run_tracker(tracker: HoverTracker, seconds: float, inside: bool) -> None:
    for _ in range(int(round(seconds / 0.02))):
        tracker.tick(0.02, inside)


def test_zone_is_centred_and_hangs_from_the_top_edge() -> None:
    args = (ORIGIN[0], ORIGIN[1], CAP_H, 100.0, 40.0)
    assert pointer_in_zone(960, 0, *args)
    assert pointer_in_zone(911, 39, *args)
    assert not pointer_in_zone(909, 10, *args)
    assert not pointer_in_zone(1011, 10, *args)
    assert not pointer_in_zone(960, 41, *args)
    assert not pointer_in_zone(960, -5, *args)


def test_it_opens_only_after_the_open_delay() -> None:
    tracker = HoverTracker()
    run_tracker(tracker, OPEN_DELAY_S - 0.1, inside=True)
    assert not tracker.wants_open
    run_tracker(tracker, 0.2, inside=True)
    assert tracker.wants_open


def test_leaving_before_the_delay_cancels_the_opening() -> None:
    tracker = HoverTracker()
    run_tracker(tracker, OPEN_DELAY_S - 0.1, inside=True)
    run_tracker(tracker, 0.1, inside=False)
    run_tracker(tracker, OPEN_DELAY_S - 0.1, inside=True)  # the wait starts over
    assert not tracker.wants_open


def test_it_closes_only_after_the_close_delay() -> None:
    tracker = HoverTracker()
    run_tracker(tracker, 1.0, inside=True)
    assert tracker.wants_open
    run_tracker(tracker, CLOSE_DELAY_S - 0.1, inside=False)
    assert tracker.wants_open
    run_tracker(tracker, 0.2, inside=False)
    assert not tracker.wants_open


def test_coming_back_keeps_the_panel_open() -> None:
    tracker = HoverTracker()
    run_tracker(tracker, 1.0, inside=True)
    run_tracker(tracker, CLOSE_DELAY_S - 0.1, inside=False)
    run_tracker(tracker, 0.1, inside=True)
    run_tracker(tracker, CLOSE_DELAY_S - 0.1, inside=False)  # the wait starts over
    assert tracker.wants_open


def test_reset_closes() -> None:
    tracker = HoverTracker()
    run_tracker(tracker, 1.0, inside=True)
    tracker.reset()
    assert not tracker.wants_open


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


@pytest.mark.parametrize("mode", ["hover", "both"])
def test_hover_opens_and_closes_the_panel(mode: str) -> None:
    model = make(mode)
    now = run(model, 1.5, 960, 5)
    assert (model.body_w, model.body_h) == (PANEL_W, PANEL_H)
    run(model, 2.5, 100, 500, now)
    assert (model.body_w, model.body_h) == (CAP_W, CAP_H)


@pytest.mark.parametrize("mode", ["off", "keys", "nonsense"])
def test_other_modes_never_open_on_hover(mode: str) -> None:
    model = make(mode)
    run(model, 2.0, 960, 5)
    assert not model.panel.wanted_open


def test_the_open_panel_keeps_the_zone_of_its_own_size() -> None:
    model = make("hover")
    now = run(model, 1.5, 960, 5)
    # inside the panel but far below the collapsed island: still open
    now = run(model, 2.0, 960, PANEL_H - 10, now)
    assert model.panel.wanted_open
    # just outside the panel: closes
    run(model, 2.0, 960, PANEL_H + 30, now)
    assert not model.panel.wanted_open


def test_turning_hover_off_closes_an_open_panel() -> None:
    model = make("hover")
    run(model, 1.5, 960, 5)
    model.set_expand_mode("off")
    assert not model.panel.wanted_open


def test_stdin_command_and_bridge() -> None:
    class Proc:
        stdin = io.StringIO()
        stdout = io.StringIO("ready\n")

        def poll(self) -> None:
            return None

        def wait(self, timeout: float | None = None) -> int:
            return 0

        def kill(self) -> None:
            pass

    proc = Proc()
    island = IslandProcess(lambda: proc)
    assert island.start()
    bus = UiEventBus()
    bridge = IslandBridge(bus, island)
    bridge.start()
    bus.publish(IslandExpandChanged("hover", "ctrl+alt+f"))
    assert "expand hover ctrl+`\n" in proc.stdin.getvalue()  # fixed hotkey
    bridge.close()
