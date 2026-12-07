"""44b: the island window catches the mouse only over the shown panel."""

from __future__ import annotations

from friday.island_input import InputGate, set_click_through
from friday.island_model import CAP_H, IslandModel
from friday.island_panel import PANEL_H, PANEL_W

ORIGIN = (960.0, CAP_H / 2)  # centre of the collapsed island at the top of the screen
INSIDE = (960.0, PANEL_H / 2)
SIDE = (960.0 + PANEL_W / 2 + 5.0, PANEL_H / 2)  # just right of the panel
BELOW = (960.0, PANEL_H + 5.0)


def make() -> IslandModel:
    return IslandModel(lambda text: (len(text) * 7.0, 16.0), 16.0, eye_seed=1)


def run(model: IslandModel, seconds: float = 2.0, start: float = 0.0) -> float:
    now = start
    for _ in range(int(seconds / 0.02)):
        now += 0.02
        model.tick(0.02, now)
    return now


def test_a_closed_island_never_catches_the_mouse() -> None:
    model = make()
    run(model)
    assert not model.solid_at(*INSIDE, *ORIGIN)
    assert not model.solid_at(*ORIGIN, *ORIGIN)


def test_the_open_panel_catches_the_mouse_only_over_itself() -> None:
    model = make()
    model.set_panel(True)
    run(model)
    assert model.solid_at(*INSIDE, *ORIGIN)
    assert not model.solid_at(*SIDE, *ORIGIN)
    assert not model.solid_at(*BELOW, *ORIGIN)


def test_the_zone_follows_the_size_drawn_right_now() -> None:
    model = make()
    model.set_panel(True)
    model.tick(0.02, 0.02)  # just started to open: still small
    assert not model.solid_at(*INSIDE, *ORIGIN)
    run(model, start=0.02)
    assert model.solid_at(*INSIDE, *ORIGIN)


def test_it_lets_the_mouse_through_again_when_the_panel_closes() -> None:
    model = make()
    model.set_panel(True)
    now = run(model)
    model.set_panel(False)
    run(model, start=now)
    assert not model.solid_at(*INSIDE, *ORIGIN)


def test_it_lets_the_mouse_through_while_an_answer_replaces_the_panel() -> None:
    model = make()
    model.set_panel(True)
    now = run(model)
    model.show_text("hello there, this is an answer")
    run(model, start=now)
    assert not model.panel_shown
    assert not model.solid_at(*INSIDE, *ORIGIN)


def test_the_gate_starts_click_through_and_reports_only_changes() -> None:
    calls: list[bool] = []
    gate = InputGate(calls.append)
    assert not gate.update(False)
    assert calls == []
    assert gate.update(True)
    assert not gate.update(True)
    assert gate.update(False)
    assert calls == [False, True]  # click_through: off while solid, on again after


def test_setting_click_through_does_nothing_off_windows_or_without_a_window() -> None:
    set_click_through(0, True)
    set_click_through(12345, False)  # must not raise anywhere


def test_both_island_windows_have_an_explicit_arrow_cursor() -> None:
    # a window that catches the mouse must not be left without a cursor of its own
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent / "friday"
    quick = (root / "island_quick.py").read_text(encoding="utf-8")
    backdrop = (root / "island_backdrop.py").read_text(encoding="utf-8")
    assert "view.setCursor(QCursor(Qt.CursorShape.ArrowCursor))" in quick
    assert "hCursor=arrow" in backdrop and "_IDC_ARROW = 32512" in backdrop


def test_a_solid_window_gets_the_arrow_after_the_style_change() -> None:
    from friday.island_input import apply_input_mode

    calls: list[object] = []
    apply_input_mode(
        7, False, set_through=lambda hwnd, through: calls.append(("style", hwnd, through)),
        refresh=lambda: calls.append("arrow"),
    )
    assert calls == [("style", 7, False), "arrow"]


def test_a_click_through_window_does_not_touch_the_cursor() -> None:
    from friday.island_input import apply_input_mode

    calls: list[object] = []
    apply_input_mode(
        7, True, set_through=lambda hwnd, through: calls.append(("style", hwnd, through)),
        refresh=lambda: calls.append("arrow"),
    )
    assert calls == [("style", 7, True)]


def test_refresh_cursor_is_a_no_op_off_windows() -> None:
    import sys

    from friday.island_input import refresh_cursor

    if sys.platform != "win32":
        refresh_cursor()  # must not raise
