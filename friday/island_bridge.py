"""Forwards the assistant state, theme and answer text from the UI event bus to the island."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from typing import Any, Protocol

from friday.island_expand import ISLAND_HOTKEY
from friday.island_logic import clip_text
from friday.island_track import TrackInfo
from friday.text_reveal import locate_chunk
from friday.ui_events import (
    AccentChanged,
    IslandLookChanged,
    IslandEdgeChanged,
    IslandExpandChanged,
    EyeMusicChanged,
    EyeBassChanged,
    EyeSensitivityChanged,
    EdgeSensitivityChanged,
    IslandTransparencyChanged,
    IslandViewChanged,
    InputIndicatorTriggered,
    SystemAudioSilentChanged,
    VolumeIndicatorTriggered,
    WinNotificationArrived,
    IslandGlassChanged,
    IslandNotifStyleChanged,
    WallpaperChanging,
    LevelChanged,
    LyricsFrameChanged,
    LyricsModeChanged,
    AssistantReplyChunk,
    MessageAdded,
    SpeechChunkStarted,
    State,
    StateChanged,
    ThemeChanged,
    TrackChanged,
    UiEvent,
    UiEventBus,
)

log = logging.getLogger(__name__)

HIDE_DELAY = 1.5  # seconds between the end of her speech and hiding the text
MAX_REVEAL_CHARS = (
    2500  # a longer answer is shown at once (the island takes about 3000)
)


def _squash(text: str) -> str:
    """Collapse all whitespace, the same way for the answer and for its spoken pieces."""
    return " ".join(text.split())


class StateShower(Protocol):
    def set_state(self, state: str) -> None: ...
    def set_theme(self, theme: str) -> None: ...
    def set_accent(self, accent: str) -> None: ...
    def set_look(self, look: str) -> None: ...
    def set_edge(self, edge: str) -> None: ...
    def set_eye_music(self, mode: str) -> None: ...
    def set_eye_bass(self, mode: str) -> None: ...
    def set_eye_sensitivity(self, percent: int) -> None: ...
    def set_edge_sensitivity(self, percent: int) -> None: ...
    def set_island_transparency(self, percent: int) -> None: ...
    def set_island_view(self, view: str, edge_look: str, noise: str) -> None: ...
    def set_glass_mode(self, mode: str) -> None: ...
    def wallpaper_changing(self) -> None: ...
    def set_lyrics(self, index: int, current: str, next_line: str) -> None: ...
    def set_lyric_mode(self, mode: str) -> None: ...
    def set_island_expand(self, mode: str, hotkey: str) -> None: ...
    def set_mic_level(self, level: float) -> None: ...
    def show_text(self, text: str) -> None: ...
    def clear_text(self) -> None: ...
    def start_reveal(self, text: str) -> None: ...
    def reveal_chunk(self, start: int, end: int, seconds: float) -> None: ...
    def finish_reveal(self) -> None: ...
    def show_indicator(self, kind: str, label: str, active: bool) -> None: ...
    def show_volume(self, percent: int, muted: bool) -> None: ...
    def show_notification(
        self, notif_id: int, app_name: str, title: str, body: str, icon_path: str = ""
    ) -> None: ...
    def set_notif_style(self, style: str) -> None: ...


class IslandBridge:
    def __init__(
        self,
        bus: UiEventBus,
        island: StateShower,
        hide_delay: float = HIDE_DELAY,
        timer_factory: Callable[..., Any] = threading.Timer,
    ) -> None:
        self._bus = bus
        self._island = island
        self._hide_delay = hide_delay
        self._timer_factory = timer_factory
        self._subscribed = False
        self._text_shown = False
        self._timer: Any = None
        self._reveal_text: str | None = (
            None  # the answer being revealed in step with her voice
        )
        self._reveal_pos = 0  # where the next spoken piece may start
        self._streaming_reveal = False
        self._lock = threading.Lock()

    def start(self) -> None:
        """Subscribe to the bus; the last known theme and state are delivered at once."""
        if self._subscribed:
            return
        self._subscribed = True
        self._bus.subscribe(self._on_event)

    def close(self) -> None:
        if not self._subscribed:
            return
        self._subscribed = False
        self._bus.unsubscribe(self._on_event)
        with self._lock:
            self._cancel_timer()

    def _on_event(self, event: UiEvent) -> None:
        if isinstance(event, StateChanged):
            self._island.set_state(event.state.value)
            finish = False
            with self._lock:
                if event.state is State.SPEAKING:
                    self._cancel_timer()
                else:
                    finish = self._reveal_text is not None
                    self._reveal_text = None
                    if self._text_shown:
                        self._schedule_hide()
            if finish:
                self._island.finish_reveal()
        elif isinstance(event, ThemeChanged):
            self._island.set_theme(event.name)
        elif isinstance(event, AccentChanged):
            self._island.set_accent(event.accent)
        elif isinstance(event, IslandLookChanged):
            self._island.set_look(event.name)
        elif isinstance(event, IslandEdgeChanged):
            self._island.set_edge(event.name)
        elif isinstance(event, EyeMusicChanged):
            self._island.set_eye_music(event.name)
        elif isinstance(event, EyeBassChanged):
            self._island.set_eye_bass(event.name)
        elif isinstance(event, EyeSensitivityChanged):
            self._island.set_eye_sensitivity(event.percent)
        elif isinstance(event, EdgeSensitivityChanged):
            self._island.set_edge_sensitivity(event.percent)
        elif isinstance(event, IslandTransparencyChanged):
            self._island.set_island_transparency(event.percent)
        elif isinstance(event, IslandViewChanged):
            self._island.set_island_view(event.view, event.edge_look, event.noise)
        elif isinstance(event, IslandGlassChanged):
            self._island.set_glass_mode(event.mode)
        elif isinstance(event, IslandNotifStyleChanged):
            self._island.set_notif_style(event.style)
        elif isinstance(event, WallpaperChanging):
            self._island.wallpaper_changing()
        elif isinstance(event, LyricsModeChanged):
            self._island.set_lyric_mode(event.mode)
        elif isinstance(event, IslandExpandChanged):
            # the hotkey is fixed for now; the one in the event (settings) is not used
            self._island.set_island_expand(event.mode, ISLAND_HOTKEY)
        elif isinstance(event, LyricsFrameChanged):
            self._island.set_lyrics(event.index, event.current, event.next)
        elif isinstance(event, TrackChanged):
            self._island.set_track(TrackInfo(
                event.title, event.artist, event.playing,
                event.position, event.duration, event.live,
            ))
        elif isinstance(event, LevelChanged):
            self._island.set_mic_level(event.level)
        elif isinstance(event, InputIndicatorTriggered):
            self._island.show_indicator(event.kind, event.label, event.active)
        elif isinstance(event, VolumeIndicatorTriggered):
            self._island.show_volume(event.percent, event.muted)
        elif isinstance(event, SystemAudioSilentChanged):
            self._island.set_audio_silent(event.silent)
        elif isinstance(event, WinNotificationArrived):
            self._island.show_notification(
                event.notif_id, event.app_name, event.title, event.body, event.icon_path,
            )
        elif isinstance(event, AssistantReplyChunk):
            self._on_reply_chunk(event.text)
        elif isinstance(event, MessageAdded) and event.role == "assistant":
            if event.island:
                self._on_assistant_message(event.text, event.spoken)
        elif isinstance(event, SpeechChunkStarted):
            with self._lock:
                span = self._locate(event.text)
            if span is not None:
                self._island.reveal_chunk(span[0], span[1], event.seconds)

    def _send_reveal_update(self, text: str) -> None:
        update = getattr(self._island, "update_reveal_text", None)
        if callable(update):
            update(text)

    def _on_reply_chunk(self, raw_text: str) -> None:
        chunk = _squash(raw_text)
        if not chunk:
            return
        kind, payload = "noop", ""
        with self._lock:
            self._cancel_timer()
            self._text_shown = True
            if not self._streaming_reveal:
                self._streaming_reveal, self._reveal_pos = True, 0
                if len(chunk) <= MAX_REVEAL_CHARS:
                    self._reveal_text, kind, payload = chunk, "start", chunk
                else:
                    self._reveal_text, kind, payload = None, "show", clip_text(chunk)
            elif self._reveal_text is not None:
                combined = f"{self._reveal_text} {chunk}".strip()
                if len(combined) <= MAX_REVEAL_CHARS:
                    self._reveal_text, kind, payload = combined, "update", combined
                else:
                    self._reveal_text, kind, payload = None, "show", clip_text(combined)
        if kind == "start":
            self._island.start_reveal(payload)
        elif kind == "update":
            self._send_reveal_update(payload)
        elif kind == "show":
            self._island.show_text(payload)

    def _on_assistant_message(self, raw_text: str, spoken: bool) -> None:
        text = _squash(raw_text)
        if not text:
            return
        reveal = spoken and len(text) <= MAX_REVEAL_CHARS
        mode = "full"
        with self._lock:
            self._cancel_timer()
            self._text_shown = True
            was_streaming = self._streaming_reveal
            self._streaming_reveal = False
            if was_streaming and spoken:
                if len(text) <= MAX_REVEAL_CHARS:
                    self._reveal_text = text
                    self._reveal_pos = min(self._reveal_pos, len(text))
                    mode = "sync"
                else:
                    self._reveal_text, mode = None, "clip"
            else:
                self._reveal_text = text if reveal else None
                self._reveal_pos = 0
        if mode == "sync":
            self._send_reveal_update(text)
        elif mode == "clip":
            self._island.show_text(clip_text(raw_text))
        elif reveal:
            self._island.start_reveal(text)
        else:
            self._island.show_text(clip_text(raw_text))

    def _locate(self, chunk: str) -> tuple[int, int] | None:
        """Where a spoken piece sits in the answer; None if it is not part of it.

        Call with the lock held.
        """
        if self._reveal_text is None:
            return None
        span = locate_chunk(self._reveal_text, _squash(chunk), self._reveal_pos)
        if span is not None:
            self._reveal_pos = span[1]
        return span

    def _schedule_hide(self) -> None:
        self._cancel_timer()
        timer = self._timer_factory(self._hide_delay, self._hide)
        timer.daemon = True
        self._timer = timer
        timer.start()

    def _cancel_timer(self) -> None:
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None

    def _hide(self) -> None:
        with self._lock:
            if not self._text_shown:
                return
            self._text_shown = False
            self._timer = None
        self._island.clear_text()
