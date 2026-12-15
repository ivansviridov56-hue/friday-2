"""Tests for desktop launcher, tray loading status, and voice wiring."""
from __future__ import annotations

import sys
import types
from pathlib import Path

from friday.launch import ensure_project_on_path
from friday.tray import LOADING_TITLE, TITLE, Tray

ROOT = Path(__file__).resolve().parents[1]


def test_ensure_project_on_path_inserts_resolved_root(
    tmp_path: Path, monkeypatch
) -> None:
    target = (tmp_path / "app").resolve()
    target.mkdir()
    monkeypatch.setattr(sys, "path", list(sys.path))

    returned = ensure_project_on_path(target)
    assert returned == target
    assert sys.path[0] == str(target)

    # Calling again does not duplicate the entry.
    ensure_project_on_path(target)
    assert sys.path.count(str(target)) == 1


def test_tray_loading_title_transitions(monkeypatch) -> None:
    class _FakeIcon:
        def __init__(self, name: str, image, title: str, menu) -> None:
            self.name = name
            self.image = image
            self.title = title
            self.menu = menu
            self.stopped = False

        def run_detached(self) -> None:
            pass

        def stop(self) -> None:
            self.stopped = True

    fake_pystray = types.ModuleType("pystray")
    fake_pystray.Menu = lambda *items: items  # type: ignore[attr-defined]
    fake_pystray.MenuItem = lambda label, action, default=False: (label, default)  # type: ignore[attr-defined]
    fake_pystray.Icon = _FakeIcon  # type: ignore[attr-defined]

    monkeypatch.setitem(sys.modules, "pystray", fake_pystray)
    monkeypatch.setattr("friday.tray._make_image", lambda: object())

    tray = Tray(lambda: None, lambda: None, title=LOADING_TITLE)
    tray.start()
    assert tray._icon is not None
    assert tray._icon.title == LOADING_TITLE

    tray.set_loading(False)
    assert tray._icon.title == TITLE

    tray.set_loading(True)
    assert tray._icon.title == LOADING_TITLE

    tray.close()
    assert tray._icon is None


def test_voice_wires_runtime_single_instance_and_tray_loading() -> None:
    voice_src = (ROOT / "friday" / "voice.py").read_text(encoding="utf-8")
    assert "prepare_runtime(PROJECT_ROOT)" in voice_src
    assert "SingleInstanceGuard()" in voice_src
    assert "guard.acquire()" in voice_src
    assert "guard.notify_existing()" in voice_src
    assert "guard.start_listener(lifecycle.show)" in voice_src
    assert "guard.close()" in voice_src
    assert "LOADING_TITLE" in voice_src
    assert "tray.set_loading(False)" in voice_src
