"""Window centering math and startup wiring."""

from __future__ import annotations

from pathlib import Path

from friday.win_center import center_window, centered_origin

WINDOW = (Path(__file__).resolve().parent.parent / "friday" / "window.py").read_text(
    encoding="utf-8"
)


def test_centered_origin_places_window_in_middle_of_work_area() -> None:
    assert centered_origin((1000, 640), (0, 0, 1920, 1032)) == (460, 196)


def test_centered_origin_respects_secondary_monitor_offset() -> None:
    assert centered_origin((1000, 640), (1920, 40, 3840, 1080)) == (2380, 240)


def test_centered_origin_keeps_top_bar_reachable_when_taller_than_work_area() -> None:
    assert centered_origin((1000, 900), (0, 32, 1280, 720)) == (140, 32)


def test_center_window_returns_false_without_native_handle() -> None:
    assert center_window(object()) is False


def test_window_centers_once_on_first_before_show() -> None:
    assert "from friday.win_center import center_window" in WINDOW
    block = WINDOW.split("def on_before_show()", 1)[1].split("def show_window()", 1)[0]
    assert "if not centered:" in block
    assert "center_window(window)" in block
