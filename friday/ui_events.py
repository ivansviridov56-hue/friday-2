"""UI-facing events: assistant state and chat messages.

Independent of any window toolkit, so it can be tested without a GUI.
"""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Literal

logger = logging.getLogger(__name__)


class State(str, Enum):
    LOADING = "loading"
    ERROR = "error"
    IDLE = "idle"
    LISTENING = "listening"
    THINKING = "thinking"
    SPEAKING = "speaking"


@dataclass(frozen=True)
class StateChanged:
    state: State


@dataclass(frozen=True)
class MessageAdded:
    """`spoken=False`: window only; `island=False`: do not print on the island."""

    role: Literal["user", "assistant"]
    text: str
    spoken: bool = True
    island: bool = True


@dataclass(frozen=True)
class AssistantReplyChunk:
    """One sentence/segment streamed from the LLM while generating. Not remembered."""

    text: str


@dataclass(frozen=True)
class SpeechChunkStarted:
    """One piece of her answer starts to sound: its text (as cleaned for speech) and its
    length in seconds. Not remembered by the bus."""

    text: str
    seconds: float


@dataclass(frozen=True)
class LevelChanged:
    """Microphone loudness 0..1 for the window; not remembered by the bus."""

    level: float


@dataclass(frozen=True)
class CoverChanged:
    """Cover of the current track as a data URL; None hides the music circle.

    `idle` says there is no track at all (not just a track without a cover): the island
    panel then keeps the last cover. `track` is the (title, artist) the cover belongs
    to (never logged). `color` is the accent colour of the cover (r, g, b) for the circle
    and its tooltip; None when there is none.
    """

    image: str | None
    idle: bool = field(default=False, compare=False)
    track: tuple[str, str] | None = field(default=None, compare=False, repr=False)
    color: tuple[int, int, int] | None = field(default=None, compare=False)


@dataclass(frozen=True)
class CirclesStyleChanged:
    """Look of the background circles (see friday/circles_style.py); remembered by the bus."""

    name: str


@dataclass(frozen=True)
class ThemeChanged:
    """Colour theme of the window (see friday/theme.py); remembered by the bus."""

    name: str


@dataclass(frozen=True)
class AccentChanged:
    """Accent colours of Windows (see friday/accent_logic.py); remembered by the bus."""

    accent: str
    light: str


@dataclass(frozen=True)
class WallpaperChanging:
    """The wallpaper is about to change; the page covers the blur snap. Not remembered by the bus."""


@dataclass(frozen=True)
class TransparencyChanged:
    """Window transparency of the current theme, percent 0..100; remembered by the bus."""

    percent: int


@dataclass(frozen=True)
class IslandLookChanged:
    """Look of the island icon (see friday/island_looks.py); remembered by the bus."""

    name: str


@dataclass(frozen=True)
class IslandEdgeChanged:
    """Bottom-edge style of the island (see friday/island_edges.py); remembered by the bus."""

    name: str


@dataclass(frozen=True)
class EyeMusicChanged:
    """Whether the island eyes groove to Yandex Music ('off' or 'on'); remembered by the bus."""

    name: str


@dataclass(frozen=True)
class EyeBassChanged:
    """Bass effect for the island eyes (see friday/eye_groove.py); remembered by the bus."""

    name: str


@dataclass(frozen=True)
class EyeSensitivityChanged:
    """Eye dance amplitude sensitivity 0..100%; remembered by the bus."""

    percent: int


@dataclass(frozen=True)
class EdgeSensitivityChanged:
    """Island music-edge amplitude sensitivity 0..100%; remembered by the bus."""

    percent: int


@dataclass(frozen=True)
class IslandTransparencyChanged:
    """Island transparency 0..100% for the current theme; remembered by the bus."""

    percent: int


@dataclass(frozen=True)
class IslandViewChanged:
    """Island view: 'tint' / 'matte', edge look and noise level; remembered by the bus."""

    view: str
    edge_look: str
    noise: str


@dataclass(frozen=True)
class IslandGlassChanged:
    """Island glass blur mode: 'acrylic', 'mica', 'gloss'; remembered by the bus."""

    mode: str


@dataclass(frozen=True)
class LyricsFrameChanged:
    """Lyric line for the island: number of the current line (-1 before the first),
    its text and the next line's text ("" = nothing). Not remembered by the bus."""

    index: int
    current: str
    next: str


@dataclass(frozen=True)
class TrackChanged:
    """The Yandex Music track for the island panel (title and artist are never logged).

    An empty title means nothing is playing. `position` is the playback position in
    seconds at the moment of the event, `duration` 0 means unknown. `live` False means
    Music no longer shows a track and this is the last one seen. Not remembered by the bus.
    """

    title: str
    artist: str
    playing: bool
    position: float
    duration: float
    live: bool = True


@dataclass(frozen=True)
class LyricsModeChanged:
    """Lyrics on the island: 'off', 'one' or 'two' lines; remembered by the bus."""

    mode: str


@dataclass(frozen=True)
class IslandExpandChanged:
    """How the island panel opens ('off', 'hover', 'keys', 'both') and the hotkey
    text ("" = none), e.g. "ctrl+alt+f"; remembered by the bus."""

    mode: str
    hotkey: str


@dataclass(frozen=True)
class InputIndicatorTriggered:
    """Transient keyboard layout or Caps Lock indicator for the island. Not remembered by the bus."""

    kind: str
    label: str
    active: bool = True


@dataclass(frozen=True)
class VolumeIndicatorTriggered:
    """Transient volume slider indicator for the island. Not remembered by the bus."""

    percent: int
    muted: bool = False


@dataclass(frozen=True)
class SystemAudioSilentChanged:
    """Whether system audio is silent (0% or muted); remembered by the bus."""

    silent: bool


@dataclass(frozen=True)
class IslandNotificationsChanged:
    """Whether Windows notifications are shown on the island; remembered by the bus."""

    enabled: bool


@dataclass(frozen=True)
class IslandNotifStyleChanged:
    """Notification card layout ('card' or 'compact'); remembered by the bus."""

    style: str


@dataclass(frozen=True)
class IslandLanguageChanged:
    """Whether keyboard layout flashes are shown on the island; remembered by the bus."""

    enabled: bool


@dataclass(frozen=True)
class IslandCapsChanged:
    """Whether Caps Lock flashes are shown on the island; remembered by the bus."""

    enabled: bool


@dataclass(frozen=True)
class IslandVolumeChanged:
    """Whether master volume slider flashes are shown on the island; remembered by the bus."""

    enabled: bool


@dataclass(frozen=True)
class IslandVolumeOsdChanged:
    """Whether hardware volume keys suppress the system OSD; remembered by the bus."""

    enabled: bool


@dataclass(frozen=True)
class WeatherCitiesChanged:
    """Saved weather cities list (up to 3); remembered by the bus."""

    cities: tuple[str, ...]


@dataclass(frozen=True)
class LauncherConfigChanged:
    """Saved custom launcher targets and scenes; remembered by the bus."""

    targets: dict[str, dict[str, Any]]
    scenes: dict[str, list[dict[str, Any]]]
    scene_aliases: dict[str, list[str]]


@dataclass(frozen=True)
class WinNotificationArrived:
    """One Windows toast notification for the island. Not remembered by the bus."""

    notif_id: int
    app_name: str
    aumid: str
    title: str
    body: str
    icon_path: str = ""


UiEvent = (
    StateChanged
    | TrackChanged
    | MessageAdded
    | AssistantReplyChunk
    | SpeechChunkStarted
    | LevelChanged
    | CoverChanged
    | CirclesStyleChanged
    | ThemeChanged
    | AccentChanged
    | TransparencyChanged
    | IslandLookChanged
    | IslandEdgeChanged
    | EyeMusicChanged
    | EyeBassChanged
    | EyeSensitivityChanged
    | EdgeSensitivityChanged
    | IslandTransparencyChanged
    | IslandViewChanged
    | WallpaperChanging
    | IslandGlassChanged
    | LyricsFrameChanged
    | LyricsModeChanged
    | IslandExpandChanged
    | IslandNotificationsChanged
    | IslandNotifStyleChanged
    | IslandLanguageChanged
    | IslandCapsChanged
    | IslandVolumeChanged
    | IslandVolumeOsdChanged
    | InputIndicatorTriggered
    | VolumeIndicatorTriggered
    | SystemAudioSilentChanged
    | WeatherCitiesChanged
    | LauncherConfigChanged
    | WinNotificationArrived
)
Listener = Callable[[UiEvent], None]


class UiEventBus:
    """Thread-safe publish/subscribe. A failing listener never breaks others.

    Remembers the last state: a listener that subscribes late gets it at once,
    so it never misses a state published before it joined.
    """

    def __init__(self) -> None:
        self._listeners: list[Listener] = []
        self._last_state: StateChanged | None = None
        self._last_cover: CoverChanged | None = None
        self._last_track: TrackChanged | None = None
        self._last_style: CirclesStyleChanged | None = None
        self._last_theme: ThemeChanged | None = None
        self._last_accent: AccentChanged | None = None
        self._last_transparency: TransparencyChanged | None = None
        self._last_island_look: IslandLookChanged | None = None
        self._last_island_edge: IslandEdgeChanged | None = None
        self._last_eye_music: EyeMusicChanged | None = None
        self._last_eye_bass: EyeBassChanged | None = None
        self._last_eye_sensitivity: EyeSensitivityChanged | None = None
        self._last_edge_sensitivity: EdgeSensitivityChanged | None = None
        self._last_island_transparency: IslandTransparencyChanged | None = None
        self._last_island_view: IslandViewChanged | None = None
        self._last_island_glass: IslandGlassChanged | None = None
        self._last_lyrics_mode: LyricsModeChanged | None = None
        self._last_island_expand: IslandExpandChanged | None = None
        self._last_island_notifications: IslandNotificationsChanged | None = None
        self._last_island_notif_style: IslandNotifStyleChanged | None = None
        self._last_island_language: IslandLanguageChanged | None = None
        self._last_island_caps: IslandCapsChanged | None = None
        self._last_island_volume: IslandVolumeChanged | None = None
        self._last_island_volume_osd: IslandVolumeOsdChanged | None = None
        self._last_audio_silent: SystemAudioSilentChanged | None = None
        self._last_weather_cities: WeatherCitiesChanged | None = None
        self._last_launcher_config: LauncherConfigChanged | None = None
        self._lock = threading.Lock()

    def subscribe(self, listener: Listener) -> None:
        with self._lock:
            self._listeners.append(listener)
            replay = [
                e
                for e in (
                    self._last_theme,
                    self._last_transparency,
                    self._last_island_look,
                    self._last_island_edge,
                    self._last_eye_music,
                    self._last_eye_bass,
                    self._last_eye_sensitivity,
                    self._last_edge_sensitivity,
                    self._last_island_transparency,
                    self._last_island_view,
                    self._last_island_glass,
                    self._last_lyrics_mode,
                    self._last_island_expand,
                    self._last_island_notifications,
                    self._last_island_notif_style,
                    self._last_island_language,
                    self._last_island_caps,
                    self._last_island_volume,
                    self._last_island_volume_osd,
                    self._last_audio_silent,
                    self._last_weather_cities,
                    self._last_launcher_config,
                    self._last_accent,
                    self._last_state,
                    self._last_cover,
                    self._last_track,
                    self._last_style,
                )
                if e is not None
            ]
        for event in replay:
            self._deliver(listener, event)

    def unsubscribe(self, listener: Listener) -> None:
        with self._lock:
            if listener in self._listeners:
                self._listeners.remove(listener)

    def publish(self, event: UiEvent) -> None:
        with self._lock:
            if isinstance(event, StateChanged):
                self._last_state = event
            elif isinstance(event, CoverChanged):
                self._last_cover = event
            elif isinstance(event, TrackChanged):
                self._last_track = event
            elif isinstance(event, CirclesStyleChanged):
                self._last_style = event
            elif isinstance(event, ThemeChanged):
                self._last_theme = event
            elif isinstance(event, TransparencyChanged):
                self._last_transparency = event
            elif isinstance(event, AccentChanged):
                self._last_accent = event
            elif isinstance(event, IslandLookChanged):
                self._last_island_look = event
            elif isinstance(event, IslandEdgeChanged):
                self._last_island_edge = event
            elif isinstance(event, EyeMusicChanged):
                self._last_eye_music = event
            elif isinstance(event, EyeBassChanged):
                self._last_eye_bass = event
            elif isinstance(event, EyeSensitivityChanged):
                self._last_eye_sensitivity = event
            elif isinstance(event, EdgeSensitivityChanged):
                self._last_edge_sensitivity = event
            elif isinstance(event, IslandTransparencyChanged):
                self._last_island_transparency = event
            elif isinstance(event, IslandViewChanged):
                self._last_island_view = event
            elif isinstance(event, IslandGlassChanged):
                self._last_island_glass = event
            elif isinstance(event, LyricsModeChanged):
                self._last_lyrics_mode = event
            elif isinstance(event, IslandExpandChanged):
                self._last_island_expand = event
            elif isinstance(event, IslandNotificationsChanged):
                self._last_island_notifications = event
            elif isinstance(event, IslandNotifStyleChanged):
                self._last_island_notif_style = event
            elif isinstance(event, IslandLanguageChanged):
                self._last_island_language = event
            elif isinstance(event, IslandCapsChanged):
                self._last_island_caps = event
            elif isinstance(event, IslandVolumeChanged):
                self._last_island_volume = event
            elif isinstance(event, IslandVolumeOsdChanged):
                self._last_island_volume_osd = event
            elif isinstance(event, SystemAudioSilentChanged):
                self._last_audio_silent = event
            elif isinstance(event, WeatherCitiesChanged):
                self._last_weather_cities = event
            elif isinstance(event, LauncherConfigChanged):
                self._last_launcher_config = event
            listeners = list(self._listeners)
        for listener in listeners:
            self._deliver(listener, event)

    @staticmethod
    def _deliver(listener: Listener, event: UiEvent) -> None:
        try:
            listener(event)
        except Exception:
            logger.exception("UI listener failed on %s", type(event).__name__)
