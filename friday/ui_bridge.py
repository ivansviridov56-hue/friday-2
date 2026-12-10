"""Bridge: turns UI events into JavaScript calls for the window.

Events that arrive before the page has loaded are queued and flushed in order.
The page counts as loaded only when `page_ready` says so (the `loaded` event alone came
before `window.fridayUi` existed on some starts); until then the check is repeated.
"""

from __future__ import annotations

import json
import logging
import threading
from typing import Callable

from friday.accent_logic import accent_vars
from friday.ui_events import (
    LyricsModeChanged,
    IslandCapsChanged,
    IslandVolumeChanged,
    IslandVolumeOsdChanged,
    IslandExpandChanged,
    IslandLanguageChanged,
    IslandNotifStyleChanged,
    IslandNotificationsChanged,
    CirclesStyleChanged,
    CoverChanged,
    IslandLookChanged,
    LevelChanged,
    LyricsFrameChanged,
    TrackChanged,
    AssistantReplyChunk,
    MessageAdded,
    SpeechChunkStarted,
    StateChanged,
    ThemeChanged,
    TransparencyChanged,
    AccentChanged,
    IslandEdgeChanged,
    EyeMusicChanged,
    EyeBassChanged,
    EyeSensitivityChanged,
    EdgeSensitivityChanged,
    IslandTransparencyChanged,
    IslandViewChanged,
    InputIndicatorTriggered,
    SystemAudioSilentChanged,
    WeatherCitiesChanged,
    LauncherConfigChanged,
    VolumeIndicatorTriggered,
    WinNotificationArrived,
    IslandGlassChanged,
    WallpaperChanging,
    UiEvent,
)

logger = logging.getLogger(__name__)


RETRY_SECONDS = 0.25
MAX_TRIES = 60  # about 15 s, then wait for the next `loaded` event
RECOVER_AFTER = 12  # about 3 s: ask once for a page reload


class UiBridge:
    def __init__(
        self,
        evaluate_js: Callable[[str], object],
        page_ready: Callable[[], bool] | None = None,
        *,
        recover: Callable[[], object] | None = None,
        recover_after: int = RECOVER_AFTER,
        retry_seconds: float = RETRY_SECONDS,
        max_tries: int = MAX_TRIES,
        timer_factory: Callable[..., threading.Timer] = threading.Timer,
    ) -> None:
        self._evaluate_js = evaluate_js
        self._page_ready = page_ready
        self._retry_seconds = retry_seconds
        self._max_tries = max_tries
        self._timer_factory = timer_factory
        self._recover = recover
        self._recover_after = recover_after
        self._recovered = False
        self._ready = False
        self._last_playing: bool | None = None
        self._pending: list[str] = []
        self._lock = threading.Lock()

    def on_event(self, event: UiEvent) -> None:
        if isinstance(event, TrackChanged):
            playing = bool(event.live and event.playing)
            with self._lock:
                if playing == self._last_playing:
                    return
                self._last_playing = playing
                script = f"window.fridayUi.setMusicPlaying({'true' if playing else 'false'})"
                if not self._ready:
                    self._pending.append(script)
                    return
                self._run(script)
            return
        script = self._to_script(event)
        if script is None:
            return
        with self._lock:
            if not self._ready:
                if not isinstance(event, (LevelChanged, WallpaperChanging)):
                    self._pending.append(script)
                return
            self._run(script)

    def mark_ready(self) -> None:
        """Call when the page has loaded; flushes queued events once the page answers."""
        if self._page_ready is None or self._probe():
            self._flush()
        else:
            self._retry(1)

    def _probe(self) -> bool:
        assert self._page_ready is not None
        try:
            return bool(self._page_ready())
        except Exception:
            logger.debug("page readiness check failed", exc_info=True)
            return False

    def _retry(self, tries: int) -> None:
        if self._ready:
            return
        if tries > self._max_tries:
            logger.warning("the page is still not ready, events wait for the next load")
            return
        if self._recover is not None and not self._recovered and tries >= self._recover_after:
            self._recovered = True  # only once, so a broken page cannot reload in a loop
            logger.warning("the page did not start, reloading it once")
            try:
                self._recover()
            except Exception:
                logger.exception("could not reload the page")
        timer = self._timer_factory(self._retry_seconds, self._retry_step, args=(tries,))
        timer.daemon = True
        timer.start()

    def _retry_step(self, tries: int) -> None:
        if self._ready:
            return
        if self._probe():
            self._flush()
        else:
            self._retry(tries + 1)

    def _flush(self) -> None:
        with self._lock:
            if self._ready:
                return
            self._ready = True
            pending, self._pending = self._pending, []
            for script in pending:
                self._run(script)

    @staticmethod
    def _to_script(event: UiEvent) -> str | None:
        if isinstance(event, StateChanged):
            return f"window.fridayUi.setState({json.dumps(event.state.value)})"
        if isinstance(event, MessageAdded):
            return (
                f"window.fridayUi.addMessage({json.dumps(event.role)}, "
                f"{json.dumps(event.text)})"
            )
        if isinstance(event, AssistantReplyChunk):
            return f"window.fridayUi.appendMessageChunk({json.dumps(event.text)})"
        if isinstance(event, LevelChanged):
            level = min(1.0, max(0.0, event.level))
            return f"window.fridayUi.setLevel({level:.3f})"
        if isinstance(event, CoverChanged):
            script = f"window.fridayUi.setCover({json.dumps(event.image)})"
            if event.color is not None:
                r, g, b = event.color
                script += f"; window.fridayUi.setCoverColor(\"{r}, {g}, {b}\")"
            if event.track is not None:
                title, artist = event.track
                script += (
                    f"; window.fridayUi.setOrbTrack("
                    f"{json.dumps(title)}, {json.dumps(artist)})"
                )
            return script
        if isinstance(event, CirclesStyleChanged):
            return f"window.fridayUi.setCirclesStyle({json.dumps(event.name)})"
        if isinstance(event, ThemeChanged):
            return f"window.fridayUi.setTheme({json.dumps(event.name)})"
        if isinstance(event, AccentChanged):
            payload = json.dumps(accent_vars(event.accent, event.light))
            return f"window.fridayUi.setAccent({payload})"
        if isinstance(event, TransparencyChanged):
            return f"window.fridayUi.setTransparency({int(event.percent)})"
        if isinstance(event, WallpaperChanging):
            return "window.fridayUi.wallpaperChanging()"
        if isinstance(
            event,
            (
                SpeechChunkStarted,
                IslandLookChanged,
                IslandEdgeChanged,
                EyeMusicChanged,
                EyeBassChanged,
                EyeSensitivityChanged,
                EdgeSensitivityChanged,
                IslandTransparencyChanged,
                IslandViewChanged,
                IslandGlassChanged,
                LyricsFrameChanged,
                LyricsModeChanged,
                IslandExpandChanged,
                IslandNotificationsChanged,
                IslandNotifStyleChanged,
                IslandLanguageChanged,
                IslandCapsChanged,
                IslandVolumeChanged,
                IslandVolumeOsdChanged,
                InputIndicatorTriggered,
                VolumeIndicatorTriggered,
                SystemAudioSilentChanged,
                WeatherCitiesChanged,
                LauncherConfigChanged,
                WinNotificationArrived,
            ),
        ):
            return None  # only the island uses these events
        # the type only: an event may carry a title or other text that is never logged
        logger.warning("unknown UI event %s", type(event).__name__)
        return None

    def _run(self, script: str) -> None:
        try:
            self._evaluate_js(script)
        except Exception:
            logger.exception("could not update the window")
