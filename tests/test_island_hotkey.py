"""The island hotkey: text -> Windows key codes, the stdin lines, and the panel toggle."""

from __future__ import annotations

import io
import logging
import time
from pathlib import Path

import pytest

from friday.hotkey_spec import MAIN_KEYS, hotkey_to_win
from friday.island_expand import (
    ISLAND_HOTKEY,
    describe_hotkey_error,
    format_expand_arg,
    format_hotkey_result,
    parse_expand_arg,
    parse_hotkey_result,
)
from friday.island_hotkey import HotkeyListener
from friday.island_model import CAP_H, CAP_W, IslandModel
from friday.island_panel import PANEL_H, PANEL_W
from friday.island_process import IslandProcess

ORIGIN = (960.0, CAP_H / 2)


# ---------------------------------------------------------------- key codes
@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("ctrl+alt+f", (0x2 | 0x1, 0x46)),
        ("ctrl+shift+f12", (0x2 | 0x4, 0x7B)),
        ("win+`", (0x8, 0xC0)),
        ("alt+space", (0x1, 0x20)),
        ("ctrl+1", (0x2, 0x31)),
        ("CTRL + Alt + F1", (0x2 | 0x1, 0x70)),
        ("ctrl+alt+shift+win+/", (0x1 | 0x2 | 0x4 | 0x8, 0xBF)),
    ],
)
def test_hotkey_to_win(text: str, expected: tuple[int, int]) -> None:
    assert hotkey_to_win(text) == expected


@pytest.mark.parametrize("text", ["", "f", "ctrl+", "ctrl+alt", "ctrl+a+b", "ctrl+ф", None, 5])
def test_bad_hotkeys_have_no_key_code(text: object) -> None:
    assert hotkey_to_win(text) is None


def test_every_main_key_has_a_virtual_key_code() -> None:
    codes = set()
    for key in MAIN_KEYS:
        spec = hotkey_to_win(f"ctrl+{key}")
        assert spec is not None, key
        assert spec[0] == 0x2
        assert 1 <= spec[1] <= 254, key
        codes.add(spec[1])
    assert len(codes) == len(MAIN_KEYS)  # no two keys share a code


# ------------------------------------------------------------ stdin lines
def test_expand_argument_round_trip() -> None:
    assert format_expand_arg("both", "Ctrl+Alt+F") == "both ctrl+alt+f"
    assert format_expand_arg("hover", "") == "hover -"
    assert parse_expand_arg("both ctrl+alt+f") == ("both", "ctrl+alt+f")
    assert parse_expand_arg("hover -") == ("hover", "")


def test_expand_argument_with_punctuation_keys() -> None:
    for text in ("ctrl+`", "ctrl+;", "ctrl+'", "alt+\\"):
        assert parse_expand_arg(format_expand_arg("keys", text)) == ("keys", text)


@pytest.mark.parametrize("arg", ["", "nonsense", "nonsense x", "keys f", "keys ctrl+"])
def test_bad_expand_arguments_fall_back_safely(arg: str) -> None:
    mode, hotkey = parse_expand_arg(arg)
    assert hotkey == ""
    assert mode in ("off", "keys")


def test_hotkey_result_lines() -> None:
    assert parse_hotkey_result(format_hotkey_result(True, 0, "ctrl+alt+f")) == (
        True,
        0,
        "ctrl+alt+f",
    )
    assert parse_hotkey_result(format_hotkey_result(False, 1409, "ctrl+alt+f")) == (
        False,
        1409,
        "ctrl+alt+f",
    )
    for line in ("ready", "", "hotkey", "hotkey fail x ctrl+f", "hotkey ok"):
        assert parse_hotkey_result(line) is None


def test_error_1409_is_explained() -> None:
    assert "another program" in describe_hotkey_error(1409)
    assert "5" in describe_hotkey_error(5)


# -------------------------------------------------------------- the model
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


@pytest.mark.parametrize("mode", ["keys", "both"])
def test_the_hotkey_opens_and_closes_the_panel(mode: str) -> None:
    model = make(mode)
    model.toggle_panel()
    now = run(model, 1.0, 100, 500)
    assert (model.body_w, model.body_h) == (PANEL_W, PANEL_H)
    model.toggle_panel()
    run(model, 1.0, 100, 500, now)
    assert (model.body_w, model.body_h) == (CAP_W, CAP_H)


@pytest.mark.parametrize("mode", ["off", "hover", "nonsense"])
def test_the_hotkey_does_nothing_in_other_modes(mode: str) -> None:
    model = make(mode)
    model.toggle_panel()
    run(model, 1.0, 100, 500)
    assert not model.panel.wanted_open


def test_a_key_opened_panel_ignores_the_cursor_leaving() -> None:
    model = make("both")
    model.toggle_panel()
    now = run(model, 1.0, 960, 5)  # the cursor is on the island
    now = run(model, 5.0, 100, 500, now)  # and far away for much longer than 1.2 s
    assert model.panel.wanted_open
    model.toggle_panel()
    assert not model.panel.wanted_open


def test_the_hotkey_closes_a_hover_opened_panel_and_hover_waits_for_the_cursor_to_leave() -> None:
    model = make("both")
    now = run(model, 1.5, 960, 5)
    assert model.panel.wanted_open
    model.toggle_panel()
    assert not model.panel.wanted_open
    now = run(model, 3.0, 960, 5, now)  # the cursor stays: no reopening
    assert not model.panel.wanted_open
    now = run(model, 0.5, 100, 500, now)  # leaves
    run(model, 1.5, 960, 5, now)  # comes back: hover works again
    assert model.panel.wanted_open


def test_switching_the_mode_closes_a_key_opened_panel() -> None:
    model = make("keys")
    model.toggle_panel()
    assert model.panel.wanted_open
    model.set_expand_mode("hover")
    assert not model.panel.wanted_open


def test_a_panel_set_directly_is_not_overridden_every_frame() -> None:
    model = make("off")
    model.set_panel(True)
    run(model, 0.5, 100, 500)
    assert model.panel.wanted_open


# ------------------------------------------------------ process and listener
class _Proc:
    def __init__(self, output: str) -> None:
        self.stdin = io.StringIO()
        self.stdout = io.StringIO(output)

    def poll(self) -> None:
        return None

    def wait(self, timeout: float | None = None) -> int:
        return 0

    def kill(self) -> None:
        pass


def test_the_process_sends_the_mode_with_the_hotkey() -> None:
    proc = _Proc("ready\n")
    island = IslandProcess(lambda: proc)
    assert island.start()
    island.set_island_expand("both", "Ctrl+Alt+F")
    island.set_island_expand("hover", "")
    island.set_island_expand("keys", "not a hotkey")
    assert proc.stdin.getvalue() == (
        "expand both ctrl+alt+f\nexpand hover -\nexpand keys -\n"
    )


def test_a_failed_registration_is_logged(caplog: pytest.LogCaptureFixture) -> None:
    proc = _Proc("ready\nhotkey fail 1409 ctrl+alt+f\n")
    island = IslandProcess(lambda: proc)
    with caplog.at_level(logging.INFO, logger="friday.island_process"):
        assert island.start()
        island._reader_done.wait(1.0)
        for _ in range(100):  # the reader thread may still be on the second line
            if "was not registered" in caplog.text:
                break
            time.sleep(0.01)
    assert "ctrl+alt+f was not registered" in caplog.text
    assert "another program" in caplog.text


def test_the_listener_does_nothing_off_windows(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("friday.island_hotkey.sys.platform", "linux")
    presses: list[int] = []
    results: list[tuple[str, bool, int]] = []
    listener = HotkeyListener(lambda: presses.append(1), lambda *r: results.append(r))
    listener.set_hotkey("ctrl+alt+f")
    listener.set_hotkey("")
    listener.close()
    assert presses == [] and results == []


# ------------------------------------------------------- the fixed hotkey
def test_the_fixed_hotkey_is_valid_and_matches_the_page() -> None:
    assert hotkey_to_win(ISLAND_HOTKEY) == (0x2, 0xC0)  # Ctrl + the key left of 1 (ё)
    js = (Path(__file__).resolve().parent.parent / "friday" / "ui" / "app.js").read_text(
        encoding="utf-8"
    )
    assert f'const ISLAND_HOTKEY = "{ISLAND_HOTKEY}";' in js


def test_the_bridge_sends_the_fixed_hotkey_whatever_the_event_says() -> None:
    from friday.island_bridge import IslandBridge
    from friday.ui_events import IslandExpandChanged, UiEventBus

    proc = _Proc("ready\n")
    island = IslandProcess(lambda: proc)
    assert island.start()
    bus = UiEventBus()
    bridge = IslandBridge(bus, island)
    bridge.start()
    bus.publish(IslandExpandChanged("both", "ctrl+alt+f"))
    bus.publish(IslandExpandChanged("keys", ""))
    bridge.close()
    assert proc.stdin.getvalue() == f"expand both {ISLAND_HOTKEY}\nexpand keys {ISLAND_HOTKEY}\n"
