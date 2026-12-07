"""Live transparency changes must only update the acrylic tint (no WinForms/DWM flash)."""

from __future__ import annotations

import sys
import threading
import time
from types import SimpleNamespace

import friday.win_backdrop as wb


def _wait_until(predicate, timeout: float = 1.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.005)
    raise AssertionError("timed out waiting for backdrop worker")


def test_tint_change_updates_acrylic_without_repainting_form_or_dwm(monkeypatch) -> None:
    full_calls: list[tuple[str, bool, str, float]] = []
    tint_calls: list[tuple[str, str, float]] = []
    paint_calls: list[object] = []
    ready = threading.Event()

    monkeypatch.setattr(wb, "TINT_PACE_SECONDS", 0.0)
    monkeypatch.setattr(wb, "enable_backdrop", lambda apply, _build: apply(True))
    monkeypatch.setattr(
        wb,
        "_apply_once",
        lambda title, extend, color, opacity: full_calls.append((title, extend, color, opacity)) or True,
    )
    monkeypatch.setattr(
        wb,
        "_apply_tint",
        lambda title, color, opacity: tint_calls.append((title, color, opacity)) or True,
    )
    monkeypatch.setattr(wb, "_paint_form_black", lambda window: paint_calls.append(window))
    monkeypatch.setattr(sys, "getwindowsversion", lambda: SimpleNamespace(build=22631), raising=False)

    backdrop = wb.Backdrop(object(), "Пятница", on_ready=ready.set)
    backdrop.start()
    assert ready.wait(timeout=1.0)
    _wait_until(lambda: backdrop._worker is None)

    assert len(full_calls) == 1
    assert len(paint_calls) == 1
    assert tint_calls == []

    backdrop.set_tint("#202020", 0.35)
    _wait_until(lambda: backdrop._worker is None)

    assert tint_calls == [("Пятница", "#202020", 0.35)]
    # Full DWM setup and WinForms black repaint must NOT run during live tint changes.
    assert len(full_calls) == 1
    assert len(paint_calls) == 1
