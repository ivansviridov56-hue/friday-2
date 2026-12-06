"""Watches Windows keyboard layout and Caps Lock state for the island."""

from __future__ import annotations

import ctypes
import locale
import logging
import sys
import threading
from ctypes import wintypes
from typing import Protocol

from friday.island_indicator import KIND_CAPS, KIND_LANGUAGE
from friday.ui_events import (
    InputIndicatorTriggered,
    IslandCapsChanged,
    IslandLanguageChanged,
    UiEvent,
    UiEventBus,
)

log = logging.getLogger(__name__)
POLL_SECONDS = 0.08
VK_CAPITAL = 0x14

PRIMARY_LANG_CODES: dict[int, str] = {
    0x01: "AR",
    0x04: "ZH",
    0x05: "CS",
    0x07: "DE",
    0x09: "EN",
    0x0A: "ES",
    0x0C: "FR",
    0x0D: "HE",
    0x10: "IT",
    0x11: "JA",
    0x12: "KO",
    0x15: "PL",
    0x16: "PT",
    0x19: "RU",
    0x1F: "TR",
    0x22: "UK",
    0x23: "BE",
    0x3F: "KK",
}


def lang_code_from_hkl(hkl: int) -> str:
    """Turn a Windows HKL handle into a short uppercase layout code (e.g. 'RU', 'EN')."""
    lang_id = int(hkl) & 0xFFFF
    if lang_id == 0:
        return ""
    primary = lang_id & 0x3FF
    if primary in PRIMARY_LANG_CODES:
        return PRIMARY_LANG_CODES[primary]
    win_loc = locale.windows_locale.get(lang_id, "")
    if win_loc:
        return win_loc.split("_", 1)[0].upper()[:3]
    return ""


class InputStateSource(Protocol):
    def read(self) -> tuple[str, bool] | None:
        """Return (layout_code, caps_on), or None on failure."""


class _GuiThreadInfo(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("hwndActive", wintypes.HWND),
        ("hwndFocus", wintypes.HWND),
        ("hwndCapture", wintypes.HWND),
        ("hwndMenuOwner", wintypes.HWND),
        ("hwndMoveSize", wintypes.HWND),
        ("hwndCaret", wintypes.HWND),
        ("rcCaret", wintypes.RECT),
    ]


class Win32InputStateSource:
    """Reads focused-window keyboard layout and Caps Lock state via Win32 user32."""

    def __init__(self) -> None:
        self._user32 = ctypes.WinDLL("user32") if sys.platform == "win32" else None

    def read(self) -> tuple[str, bool] | None:
        if self._user32 is None:
            return None
        info = _GuiThreadInfo()
        info.cbSize = ctypes.sizeof(_GuiThreadInfo)
        hwnd = None
        if self._user32.GetGUIThreadInfo(0, ctypes.byref(info)):
            hwnd = info.hwndFocus or info.hwndActive
        if not hwnd:
            hwnd = self._user32.GetForegroundWindow()
        lang = ""
        if hwnd:
            tid = self._user32.GetWindowThreadProcessId(hwnd, None)
            if tid:
                hkl = self._user32.GetKeyboardLayout(tid)
                lang = lang_code_from_hkl(int(hkl))
        caps = bool(self._user32.GetKeyState(VK_CAPITAL) & 1)
        return lang, caps


class InputStatePublisher:
    """Publishes InputIndicatorTriggered when keyboard layout or Caps Lock changes."""

    def __init__(
        self,
        bus: UiEventBus,
        source: InputStateSource,
        interval: float = POLL_SECONDS,
        *,
        language_enabled: bool = True,
        caps_enabled: bool = True,
    ) -> None:
        self._bus = bus
        self._source = source
        self._interval = interval
        self._language_enabled = language_enabled
        self._caps_enabled = caps_enabled
        self._last_lang: str | None = None
        self._last_caps: bool | None = None
        self._initialized = False
        self._failing = False
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def set_enabled(
        self, *, language: bool | None = None, caps: bool | None = None
    ) -> None:
        with self._lock:
            if language is not None:
                self._language_enabled = bool(language)
            if caps is not None:
                self._caps_enabled = bool(caps)

    def on_event(self, event: UiEvent) -> None:
        if isinstance(event, IslandLanguageChanged):
            self.set_enabled(language=event.enabled)
        elif isinstance(event, IslandCapsChanged):
            self.set_enabled(caps=event.enabled)

    def poll_once(self) -> None:
        try:
            self._poll()
            self._failing = False
        except Exception:
            if not self._failing:
                log.exception("input state polling failed")
            self._failing = True

    def _poll(self) -> None:
        reading = self._source.read()
        if reading is None:
            return
        lang, caps = reading
        events: list[InputIndicatorTriggered] = []
        with self._lock:
            if not self._initialized:
                self._initialized = True
                if lang:
                    self._last_lang = lang
                self._last_caps = caps
                return
            if lang:
                if self._last_lang is None:
                    self._last_lang = lang
                elif lang != self._last_lang:
                    self._last_lang = lang
                    if self._language_enabled:
                        events.append(
                            InputIndicatorTriggered(KIND_LANGUAGE, lang, True)
                        )
            if caps != self._last_caps:
                self._last_caps = caps
                if self._caps_enabled:
                    label = "CAPS ВКЛ" if caps else "CAPS ВЫКЛ"
                    events.append(InputIndicatorTriggered(KIND_CAPS, label, caps))
        for event in events:
            self._bus.publish(event)

    def start(self) -> None:
        self._thread = threading.Thread(
            target=self._run, name="input-state-publisher", daemon=True
        )
        self._thread.start()

    def close(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)

    def _run(self) -> None:
        self.poll_once()
        while not self._stop.wait(self._interval):
            self.poll_once()
