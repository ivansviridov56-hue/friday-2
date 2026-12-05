"""44e-2: pressing the player buttons, from the island to the music controller."""

from __future__ import annotations

import logging
import threading

from friday.island_buttons import (
    BUTTONS,
    PRESS_SECONDS,
    ButtonState,
    button_center,
    format_button_line,
    parse_button_line,
)
from friday.island_model import CAP_H, IslandModel
from friday.island_panel import PANEL_W
from friday.island_process import IslandProcess
from friday.island_track import TrackInfo
from friday.music import NOT_FOUND, PAUSED, SKIPPED, WENT_BACK
from friday.player_control import MAX_WAITING, PlayerControl

ORIGIN = (960.0, CAP_H / 2)


class Proc:
    def __init__(self, *lines: str) -> None:
        self.stdout = [line + "\n" for line in lines]


class Music:
    def __init__(self, result: str | None = None) -> None:
        self.calls: list[str] = []
        self.result = result

    def _do(self, name: str, done: str) -> str:
        self.calls.append(name)
        return self.result or done

    def toggle(self) -> str:
        return self._do("toggle", PAUSED)

    def skip_next(self) -> str:
        return self._do("next", SKIPPED)

    def skip_previous(self) -> str:
        return self._do("previous", WENT_BACK)


def test_a_click_counts_on_release() -> None:
    state = ButtonState()
    state.point(1)
    assert state.press(True) is None
    assert state.press(True) is None
    assert state.press(False) == 1
    assert state.press(False) is None


def test_leaving_the_button_cancels_the_click_and_the_pressed_look() -> None:
    state = ButtonState()
    state.point(1)
    state.press(True)
    state.point(2)
    assert state.held is None
    assert state.press(False) is None


def test_a_press_that_started_elsewhere_clicks_nothing() -> None:
    state = ButtonState()
    state.press(True)
    state.point(0)
    assert state.press(True) is None
    assert state.press(False) is None


def test_the_pressed_look_comes_and_goes() -> None:
    state = ButtonState()
    state.point(0)
    state.press(True)
    state.tick(PRESS_SECONDS)
    assert state.press_blends == [1.0, 0.0, 0.0]
    state.press(False)
    state.tick(PRESS_SECONDS)
    assert state.press_blends == [0.0, 0.0, 0.0]


def test_the_open_panel_reports_the_clicked_button_by_name() -> None:
    model = IslandModel(lambda text: (len(text) * 7.0, 16.0), 16.0, eye_seed=1)
    model.set_track(TrackInfo("Song", "Artist", True, 1.0, 100.0), 0.0)
    model.set_panel(True)
    for step in range(50):
        model.tick(0.02, step * 0.02)
    for index, name in enumerate(BUTTONS):
        x, y = button_center(index)
        model.point_buttons(ORIGIN[0] - PANEL_W / 2 + x, y, *ORIGIN)
        assert model.press_buttons(True) is None
        assert model.press_buttons(False) == name


def test_only_known_button_lines_are_read() -> None:
    for name in BUTTONS:
        assert parse_button_line(format_button_line(name)) == name
    assert parse_button_line("panel button stop") is None
    assert parse_button_line("hotkey ok ctrl+`") is None


def test_the_main_program_hands_a_pressed_button_to_the_handler() -> None:
    island = IslandProcess()
    got: list[str] = []
    island.set_button_handler(got.append)
    island._read(Proc("ready", format_button_line("next")))
    assert got == ["next"]


def test_a_failing_handler_does_not_stop_the_reader() -> None:
    island = IslandProcess()
    got: list[str] = []

    def handler(name: str) -> None:
        got.append(name)
        raise RuntimeError("boom")

    island.set_button_handler(handler)
    island._read(Proc(format_button_line("next"), format_button_line("toggle")))
    assert got == ["next", "toggle"]


def test_each_button_calls_its_command_and_refreshes() -> None:
    music, refreshed = Music(), []
    control = PlayerControl(music, lambda: refreshed.append(True))
    for name in BUTTONS:
        control.run_one(name)
    assert music.calls == list(BUTTONS)
    assert len(refreshed) == 3


def test_a_failure_is_only_logged(caplog) -> None:
    control = PlayerControl(Music(NOT_FOUND), lambda: None)
    with caplog.at_level(logging.WARNING, logger="friday.player_control"):
        control.run_one("toggle")
    assert "toggle failed" in caplog.text


def test_presses_run_on_the_control_thread() -> None:
    done = threading.Event()
    threads: list[str] = []

    def refresh() -> None:
        threads.append(threading.current_thread().name)
        done.set()

    control = PlayerControl(Music(), refresh)
    control.start()
    control.press("next")
    assert done.wait(2.0)
    control.close()
    assert threads == ["player-control"]


def test_extra_presses_are_dropped_and_unknown_ones_ignored(caplog) -> None:
    control = PlayerControl(Music(), lambda: None)  # not started: nothing is taken
    control.press("stop")
    with caplog.at_level(logging.WARNING, logger="friday.player_control"):
        for _ in range(MAX_WAITING + 1):
            control.press("next")
    assert caplog.text.count("dropped") == 1
    control.close()
