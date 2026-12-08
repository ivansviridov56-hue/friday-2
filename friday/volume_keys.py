"""Global Windows volume key hook (pynput) to suppress system OSD."""

from __future__ import annotations

import logging
import threading
from typing import Any, Callable

from friday.ui_events import (
    IslandVolumeChanged,
    IslandVolumeOsdChanged,
    UiEvent,
)

log = logging.getLogger(__name__)

WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_SYSKEYDOWN = 0x0104
WM_SYSKEYUP = 0x0105

VK_VOLUME_MUTE = 0xAD
VK_VOLUME_DOWN = 0xAE
VK_VOLUME_UP = 0xAF

_VK_ACTIONS = {
    VK_VOLUME_MUTE: "mute",
    VK_VOLUME_DOWN: "down",
    VK_VOLUME_UP: "up",
}
_DOWN_MSGS = frozenset({WM_KEYDOWN, WM_SYSKEYDOWN})
_UP_MSGS = frozenset({WM_KEYUP, WM_SYSKEYUP})

ListenerFactory = Callable[[Callable[[int, int], bool]], Any]


def decode_volume_key(msg: int, vk_code: int) -> tuple[str, str] | None:
    """Return (action, phase) for Windows volume key events, else None."""
    action = _VK_ACTIONS.get(vk_code)
    if action is None:
        return None
    if msg in _DOWN_MSGS:
        return action, "down"
    if msg in _UP_MSGS:
        return action, "up"
    return None


def _default_listener_factory(on_event: Callable[[int, int], bool]) -> Any:
    from pynput import keyboard

    def event_filter(msg: int, data: Any) -> bool:
        if on_event(msg, data.vkCode):
            listener.suppress_event()  # type: ignore[attr-defined]
        return False

    listener = keyboard.Listener(win32_event_filter=event_filter)
    return listener


class VolumeKeyHook:
    """Swallows VK_VOLUME_UP/DOWN/MUTE and forwards actions when suppression is on."""

    def __init__(
        self,
        on_action: Callable[[str], None],
        *,
        suppress: bool = False,
        listener_factory: ListenerFactory | None = None,
        can_handle: Callable[[], bool] | None = None,
    ) -> None:
        self._on_action = on_action
        # False -> the keys are left to Windows (for example while the volume cannot be read).
        self._can_handle = can_handle
        self._suppress = bool(suppress)
        self._lock = threading.Lock()
        self._listener_factory = listener_factory or _default_listener_factory
        self._listener: Any = None

    @property
    def suppress(self) -> bool:
        with self._lock:
            return self._suppress

    def set_suppress(self, enabled: bool) -> None:
        with self._lock:
            self._suppress = bool(enabled)

    def handle(self, msg: int, vk_code: int) -> bool:
        """Process one raw keyboard event. Return True to suppress system handling."""
        decoded = decode_volume_key(msg, vk_code)
        if decoded is None:
            return False
        if not self.suppress:
            return False
        if self._can_handle is not None and not self._can_handle():
            return False
        action, phase = decoded
        if phase == "down":
            try:
                self._on_action(action)
            except Exception:
                log.exception("volume key callback failed")
        return True

    def start(self) -> None:
        if self._listener is not None:
            return
        try:
            self._listener = self._listener_factory(self.handle)
            self._listener.start()
        except Exception:
            log.exception("volume key hook failed to start")
            self._listener = None

    def stop(self) -> None:
        if self._listener is None:
            return
        try:
            self._listener.stop()
        except Exception:
            log.exception("volume key hook failed to stop")
        finally:
            self._listener = None



class VolumeOsdSync:
    """Syncs VolumeKeyHook suppression and lifecycle with settings events."""

    def __init__(self, hook: VolumeKeyHook) -> None:
        self._hook = hook
        self._volume_on = False
        self._osd_on = True
        self._lock = threading.Lock()

    def on_event(self, event: UiEvent) -> None:
        with self._lock:
            if isinstance(event, IslandVolumeChanged):
                self._volume_on = event.enabled
            elif isinstance(event, IslandVolumeOsdChanged):
                self._osd_on = event.enabled
            else:
                return
            suppress = self._volume_on and self._osd_on
        self._hook.set_suppress(suppress)
        if suppress:
            self._hook.start()
        else:
            self._hook.stop()
