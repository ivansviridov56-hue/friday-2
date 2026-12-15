"""Tests for WindowApi system integration (autostart + shortcuts) and UI wiring."""
from __future__ import annotations

from pathlib import Path

from friday.desktop_shortcut import ShortcutResult
from friday.text_input import TextInput
from friday.window_api import WindowApi
from friday.window_controls import WindowControls

ROOT = Path(__file__).resolve().parent.parent
UI = ROOT / "friday" / "ui"


def test_window_api_system_integration_defaults_without_callbacks() -> None:
    api = WindowApi(TextInput(), WindowControls())
    assert api.get_system_integration() == {
        "autostart": False,
        "autostart_supported": False,
        "shortcuts_supported": False,
    }
    assert api.set_autostart(True)["ok"] is False
    assert api.create_desktop_shortcuts()["ok"] is False


def test_window_api_autostart_round_trip_and_validation(tmp_path: Path) -> None:
    state = {"enabled": False}

    def writer(val: bool) -> bool:
        state["enabled"] = val
        return val

    api = WindowApi(
        TextInput(),
        WindowControls(),
        autostart_reader=lambda: state["enabled"],
        autostart_writer=writer,
        shortcut_installer=lambda: ShortcutResult(
            icon_path=tmp_path / "friday.ico",
            desktop_path=tmp_path / "Desktop" / "Пятница.lnk",
            start_menu_path=tmp_path / "Programs" / "Пятница.lnk",
        ),
    )

    assert api.get_system_integration() == {
        "autostart": False,
        "autostart_supported": True,
        "shortcuts_supported": True,
    }
    assert api.set_autostart("on") == {
        "ok": False,
        "enabled": False,
        "error": "Некорректное значение",
    }
    assert api.set_autostart(True) == {"ok": True, "enabled": True, "error": ""}
    assert api.get_system_integration()["autostart"] is True
    assert api.set_autostart(False) == {"ok": True, "enabled": False, "error": ""}

    res = api.create_desktop_shortcuts()
    assert res == {"ok": True, "desktop": True, "start_menu": True, "error": ""}


def test_window_api_handles_autostart_and_shortcut_errors(tmp_path: Path) -> None:
    def failing_writer(_: bool) -> bool:
        raise PermissionError("registry denied")

    api = WindowApi(
        TextInput(),
        WindowControls(),
        autostart_reader=lambda: True,
        autostart_writer=failing_writer,
        shortcut_installer=lambda: ShortcutResult(
            icon_path=tmp_path / "friday.ico",
            desktop_path=None,
            start_menu_path=tmp_path / "Programs" / "Пятница.lnk",
            errors=("desktop: blocked",),
        ),
    )

    res = api.set_autostart(False)
    assert res["ok"] is False
    assert res["enabled"] is True
    assert "registry denied" in res["error"]

    shortcut_res = api.create_desktop_shortcuts()
    assert shortcut_res == {
        "ok": False,
        "desktop": False,
        "start_menu": True,
        "error": "desktop: blocked",
    }


def test_voice_wires_autostart_and_shortcuts_into_window_api() -> None:
    voice_src = (ROOT / "friday" / "voice.py").read_text(encoding="utf-8")
    assert "autostart_reader=is_autostart_enabled" in voice_src
    assert "autostart_writer=lambda enabled: set_autostart(enabled, PROJECT_ROOT)" in voice_src
    assert "shortcut_installer=lambda: install_shortcuts(PROJECT_ROOT)" in voice_src


def test_ui_exposes_system_launch_controls_and_wires_js() -> None:
    html = (UI / "index.html").read_text(encoding="utf-8")
    js = (UI / "system_settings.js").read_text(encoding="utf-8")
    app = (UI / "app.js").read_text(encoding="utf-8")

    assert len(js.splitlines()) <= 200
    assert 'src="system_settings.js"' in html
    assert html.index('src="system_settings.js"') < html.index('src="app.js"')

    pane = html[html.index('id="pane-assistant"') :]
    pane = pane[: pane.index("</div>\n      </div>")]
    for elem_id in (
        "sec-system-launch",
        "opt-autostart",
        "create-shortcuts-btn",
        "system-launch-status",
    ):
        assert f'id="{elem_id}"' in pane

    for symbol in (
        "window.fridaySystemSettings",
        "get_system_integration",
        "set_autostart",
        "create_desktop_shortcuts",
        "autostart-switch",
    ):
        assert symbol in js

    assert "window.fridaySystemSettings.refresh" in app
    assert "window.fridaySystemSettings.clearFeedback" in app
