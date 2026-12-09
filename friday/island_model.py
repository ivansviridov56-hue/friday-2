"""Animation model of the island: the window only draws what this model says. No Qt here.

Text is measured by a callable given from outside (Qt in the app, a fake in the tests):
measure(text) -> (width, height) of the text wrapped at WRAP_W.
"""

from __future__ import annotations

import math
from typing import Callable

from friday.island_logic import (
    DEFAULT_THEME,
    WAVE_EASE_RATE,
    blend_factor,
    body_for,
    color_for,
    ease_params,
    ease_width,
    scroll_for,
    smoothstep,
    step_toward,
    target_body_width,
    text_color_for,
    visible_lines_height,
    wave_params,
    with_alpha,
)
from friday.island_matte import (
    DEFAULT_EDGE_LOOK,
    DEFAULT_VIEW,
    body_stops,
    edge_look_or_default,
    rim_color,
    view_or_default,
)
from friday.island_glass import (
    DEFAULT_GLASS_MODE,
    WallpaperVeil,
    backdrop_brush_kind,
    glass_mode_or_default,
    gloss_sheen_opacity,
    veil_color_for,
)
from friday.eye_emotions import EyeEmotionEngine, compose_eye_expression
from friday.eye_gaze import EyeGaze
from friday.eye_geometry import EyeExpression, Point
from friday.eye_groove import (
    DEFAULT_EYE_BASS,
    DEFAULT_EYE_MUSIC,
    EyeGroove,
    GroovePose,
    eye_bass_or_default,
    eye_music_or_default,
)
from friday.eye_sleep import EyeSleep
from friday.island_expand import (
    DEFAULT_MODE,
    hover_enabled,
    keys_enabled,
    mode_or_default,
)
from friday.island_buttons import BUTTONS, ButtonState, button_at, button_icons
from friday.island_seek import SeekClick, bar_geometry, in_zone, seek_position, seekable
from friday.island_hover import HoverTracker, pointer_in_zone
from friday.island_indicator import IslandIndicator
from friday.island_volume import IslandVolume
from friday.island_notif import IslandNotif, NotifItem
from friday.island_lyrics import SHOW_SECONDS as LYRIC_SHOW_S, IslandLyrics
from friday.island_panel import PANEL_H, PANEL_W, IslandPanel
from friday.island_player import content_alpha
from friday.island_track import NO_TRACK, TrackInfo, position_after
from friday.island_looks import (
    DEFAULT_LOOK,
    Shape,
    eye_polygons_from_expression,
    eye_shapes_from_expression,
    look_or_default,
    look_shapes,
)
from friday.island_edges import (
    DEFAULT_EDGE,
    DEFAULT_EDGE_SENSITIVITY,
    EQ_PHASE_BASE,
    EQ_PHASE_ENERGY,
    ease_blend,
    ease_spectrum,
    edge_or_default,
    edge_scale,
    edge_sensitivity_or_default,
    pulse_wave,
    should_show_music,
)
from friday.music_spectrum import SpectrumFrame
from friday.text_reveal import progress_at, reveal_end
from friday.word_fade import Span, add_span, build_markup, live_spans
from friday.island_transparency import (
    DEFAULT_PERCENT as DEFAULT_ISLAND_TRANSPARENCY,
    opacity_for,
)
from friday.transparency import parse_percent

Measure = Callable[[str], tuple[float, float]]

CAP_W = 150  # body width when collapsed
CAP_H = 34  # body height when collapsed
EXP_W = 440  # the widest the body gets
PAD_V = 9
TEXT_LEFT = 40
TEXT_RIGHT = 18
MAX_LINES = 2
WRAP_W = EXP_W - TEXT_LEFT - TEXT_RIGHT  # text is always wrapped at this width
EXPAND_SECONDS = 0.45
WIDTH_EASE_RATE = 14.0
SCROLL_EASE_RATE = 10.0
COLOR_SECONDS = 0.35
PULSE_SECONDS = 1.3
PULSING = frozenset({"listening", "speaking"})
MAX_TICK = 0.1  # a longer pause between ticks counts as this long


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _rgb(color: str) -> tuple[int, int, int]:
    h = color.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def mix_hex(a: str, b: str, t: float) -> str:
    """Colour between a and b ('#rrggbb'); t is clamped to 0..1."""
    t = min(max(t, 0.0), 1.0)
    mixed = (round(x + (y - x) * t) for x, y in zip(_rgb(a), _rgb(b)))
    return "#{:02x}{:02x}{:02x}".format(*mixed)


class IslandModel:
    _view: str = DEFAULT_VIEW
    _edge_look: str = DEFAULT_EDGE_LOOK

    def __init__(
        self,
        measure: Measure,
        line_height: float,
        *,
        eye_seed: int | None = None,
        eye_sleep: EyeSleep | None = None,
        lyric_measure: Measure | None = None,
    ) -> None:
        if line_height <= 0:
            raise ValueError("line_height must be positive")
        self._measure = measure
        self._line_h = float(line_height)
        self._lyrics = IslandLyrics(lyric_measure or measure, line_height)
        self._indicator = IslandIndicator()
        self._volume = IslandVolume()
        self._notif = IslandNotif()
        self._panel = IslandPanel()
        self._track = NO_TRACK
        self._track_at = 0.0
        self._buttons = ButtonState()
        self._seek = SeekClick()
        self._expand_mode = DEFAULT_MODE
        self._hover = HoverTracker()
        self._pointer_inside = False
        self._key_open = False  # opened by the hotkey: only the hotkey closes it
        self._hover_blocked = False  # after a hotkey close, until the cursor leaves
        self._sources_want_open = False  # what the hotkey / hover decided last
        self._state = "idle"
        self._theme = DEFAULT_THEME
        self._accent: str | None = None
        start = color_for("idle", DEFAULT_THEME)
        self._color_from = start
        self._color_to = start
        self._color_t = 1.0
        self._body = body_for(DEFAULT_THEME)
        self._text_color = text_color_for(DEFAULT_THEME)
        self._wave = wave_params("idle")
        self._phase = 0.0
        self._pulse_t = 0.0
        self._text = ""
        self._reveal = False
        self._shown = 0
        self._base = 0
        self._active: tuple[int, int, float, float] | None = None
        self._expand_p = 0.0
        self._expand_target = 0.0
        self._expand = 0.0
        self._open_w = float(CAP_W)
        self._target_w = float(CAP_W)
        self._open_lines_h = self._line_h
        self._target_lines_h = self._line_h
        self._scroll = 0.0
        self._target_scroll = 0.0
        self._width_key = -1
        self._spans: list[Span] = []
        self._now = 0.0
        self._look = DEFAULT_LOOK
        self._icon_t = 0.0
        self._emotions = EyeEmotionEngine(seed=eye_seed, sleep=eye_sleep)
        self._gaze = EyeGaze()
        self._last_gaze_move = 0
        self._eye_expr_cache: EyeExpression | None = None
        self._eye_music = DEFAULT_EYE_MUSIC
        self._eye_bass = DEFAULT_EYE_BASS
        self._groove = EyeGroove()
        self._edge = DEFAULT_EDGE
        self._edge_sensitivity = DEFAULT_EDGE_SENSITIVITY
        self._transparency = DEFAULT_ISLAND_TRANSPARENCY
        self._glass_mode = DEFAULT_GLASS_MODE
        self._veil_color = veil_color_for(DEFAULT_THEME)
        self._veil = WallpaperVeil()
        self._target_spectrum = SpectrumFrame((0.0,) * 10, 0.0, 0.0, 0.0, False)
        self._spectrum = self._target_spectrum
        self._silent_spectrum = self._target_spectrum
        self._audio_silent = False
        self._eq_blend = 0.0
        self._eq_phase = 0.0

    # ---- what the window draws ----
    @property
    def expand(self) -> float:
        return self._expand

    @property
    def body_w(self) -> float:
        base = _lerp(CAP_W, self._open_w, self._expand)
        return self._panel.body_w(
            self._notif.body_w(
                self._volume.body_w(self._indicator.body_w(self._lyrics.body_w(base)))
            )
        )

    @property
    def body_h(self) -> float:
        open_h = max(CAP_H, self._open_lines_h + 2 * PAD_V)
        base = _lerp(CAP_H, open_h, self._expand)
        return self._panel.body_h(self._notif.body_h(self._lyrics.body_h(base)))

    @property
    def lyrics(self) -> IslandLyrics:
        return self._lyrics

    @property
    def indicator(self) -> IslandIndicator:
        return self._indicator

    @property
    def volume(self) -> IslandVolume:
        return self._volume

    @property
    def notif(self) -> IslandNotif:
        return self._notif

    @property
    def panel(self) -> IslandPanel:
        return self._panel

    @property
    def gaze_offset(self) -> tuple[float, float]:
        return self._gaze.offset

    @property
    def icon_scale(self) -> float:
        """The eyes get smaller to make room for a lyric line or indicator; other looks do not."""
        if self._look != "eyes":
            return 1.0
        return min(self._lyrics.icon_scale, self._indicator.icon_scale, self._volume.icon_scale, self._notif.icon_scale)

    @property
    def lines_h(self) -> float:
        return self._open_lines_h

    @property
    def scroll(self) -> float:
        return self._scroll

    @property
    def phase(self) -> float:
        return self._phase

    @property
    def wave_amplitude(self) -> float:
        return self._wave.amplitude

    @property
    def wave_spatial(self) -> float:
        return self._wave.spatial

    @property
    def pulse(self) -> float:
        if self._state not in PULSING:
            return 0.0
        return 0.5 - 0.5 * math.cos(2 * math.pi * self._pulse_t / PULSE_SECONDS)

    def _base_dot_color(self) -> str:
        return mix_hex(self._color_from, self._color_to, smoothstep(self._color_t))

    def _composed_eye_expression(self) -> EyeExpression:
        if self._eye_expr_cache is not None:
            return self._eye_expr_cache
        groove = self._groove.pose if self._state == "idle" else GroovePose()
        expr = compose_eye_expression(
            self._emotions.expression,
            self._state,
            self.pulse,
            self._gaze.offset,
            groove,
            allow_gaze=self._emotions.allow_gaze,
        )
        mute_k = self._volume.mute_blend
        if mute_k > 0.0:
            w_scale = 1.0 + 0.14 * mute_k
            top_min = 0.68 * mute_k
            bot_min = 0.12 * mute_k
            expr = expr._replace(
                left=expr.left._replace(
                    w_mul=expr.left.w_mul * w_scale,
                    top_lid=max(expr.left.top_lid, top_min),
                    bottom_lid=max(expr.left.bottom_lid, bot_min),
                ),
                right=expr.right._replace(
                    w_mul=expr.right.w_mul * w_scale,
                    top_lid=max(expr.right.top_lid, top_min),
                    bottom_lid=max(expr.right.bottom_lid, bot_min),
                ),
                dy=expr.dy + 0.6 * mute_k,
            )
        self._eye_expr_cache = expr
        return expr

    @property
    def dot_color(self) -> str:
        base = self._base_dot_color()
        if self._indicator.blend > 0.0:
            base = mix_hex(base, self._indicator.accent_for(base), self._indicator.blend)
        if self._volume.mute_blend > 0.0:
            base = mix_hex(base, self._volume.accent_for(base), self._volume.mute_blend)
        if self._look == "eyes":
            flash = self._composed_eye_expression().flash
            if flash > 0.0:
                return mix_hex(base, "#ffffff", min(max(flash, 0.0), 1.0))
        return base

    @property
    def body_color(self) -> str:
        return self._body

    @property
    def body_fill(self) -> str:
        """Body colour with the island transparency applied, '#aarrggbb'."""
        return with_alpha(self._body, self.body_opacity)

    def set_view(self, view: object, edge_look: object = None) -> None:
        self._view = view_or_default(view)
        self._edge_look = edge_look_or_default(edge_look)
        if not self._veil_enabled():
            self._veil.clear()

    def set_glass_mode(self, mode: object) -> None:
        self._glass_mode = glass_mode_or_default(mode)

    @property
    def body_top(self) -> str:
        return body_stops(self._body, self.body_opacity, self._view, self._edge_look)[0]

    @property
    def body_bottom(self) -> str:
        return body_stops(self._body, self.body_opacity, self._view, self._edge_look)[1]

    @property
    def rim_color(self) -> str:
        return rim_color(self._view, self._edge_look)

    @property
    def glass_mode(self) -> str:
        return self._glass_mode

    @property
    def backdrop_brush_kind(self) -> str | None:
        return backdrop_brush_kind(self._view, self._glass_mode, self._transparency)

    @property
    def gloss_opacity(self) -> float:
        return gloss_sheen_opacity(self._view, self._glass_mode, self._transparency)

    @property
    def veil_color(self) -> str:
        return self._veil_color

    @property
    def veil_alpha(self) -> float:
        return self._veil.alpha

    @property
    def text_color(self) -> str:
        return self._text_color

    @property
    def visible_text(self) -> str:
        return self._text[: self._shown] if self._reveal else self._text

    @property
    def text_alpha(self) -> float:
        if not self._text:
            return 0.0
        return min(1.0, max(0.0, (self._expand - 0.5) * 2))

    @property
    def markup(self) -> str:
        return build_markup(self.visible_text, self._spans, self._now, self._fade_color)

    def _fade_color(self, alpha: float) -> str:
        return with_alpha(self._text_color, alpha)

    @property
    def look(self) -> str:
        return self._look

    @property
    def eye_music(self) -> str:
        return self._eye_music

    @property
    def eye_bass(self) -> str:
        return self._eye_bass

    @property
    def eye_sensitivity(self) -> int:
        return self._groove.sensitivity

    @property
    def icon_angle(self) -> float:
        if self._look != "eyes":
            return 0.0
        return self._composed_eye_expression().head_angle

    @property
    def icon_shapes(self) -> list[Shape]:
        if self._look == "eyes":
            return eye_shapes_from_expression(self._composed_eye_expression())
        return look_shapes(self._look, self._state, self._icon_t, self.pulse)

    @property
    def eye_outlines(self) -> tuple[list[Point], list[Point]]:
        if self._look != "eyes":
            return [], []
        k = self.icon_scale
        left, right = eye_polygons_from_expression(self._composed_eye_expression())
        return [(x * k, y * k) for x, y in left], [(x * k, y * k) for x, y in right]

    @property
    def active_emotion(self) -> str | None:
        return self._emotions.active_emotion if self._look == "eyes" else None

    @property
    def eye_sleepiness(self) -> float:
        return self._emotions.sleepiness if self._look == "eyes" else 0.0

    @property
    def edge(self) -> str:
        return self._edge

    @property
    def edge_sensitivity(self) -> int:
        return self._edge_sensitivity

    @property
    def edge_scale(self) -> float:
        return edge_scale(self._edge_sensitivity)

    @property
    def transparency(self) -> int:
        return self._transparency

    @property
    def body_opacity(self) -> float:
        """Opacity 0.0..1.0 of the island body for the current transparency."""
        return opacity_for(self._transparency)

    @property
    def spectrum(self) -> SpectrumFrame:
        return self._spectrum

    @property
    def eq_blend(self) -> float:
        return self._eq_blend

    @property
    def eq_phase(self) -> float:
        return self._eq_phase

    # ---- commands ----
    def set_state(self, state: str) -> None:
        if state != self._state and self._look == "eyes":
            if state != "idle":
                self._groove.reset()
        was_pulsing = self._state in PULSING
        self._color_from = self._base_dot_color()
        self._color_to = color_for(state, self._theme, self._accent)
        self._color_t = 0.0
        self._state = state
        self._emotions.set_state(state)
        if state in PULSING and not was_pulsing:
            self._pulse_t = 0.0
        self._eye_expr_cache = None

    def set_theme(self, theme: str) -> None:
        self._theme = theme
        self._body = body_for(theme)
        self._text_color = text_color_for(theme)
        self._veil_color = veil_color_for(theme)
        self.set_state(self._state)

    def set_accent(self, accent: str) -> None:
        """Windows accent colour; only the win11 theme uses it (see color_for)."""
        self._accent = accent
        self.set_state(self._state)
        self._veil.on_accent(self._now)

    def set_look(self, name: str) -> None:
        new_look = look_or_default(name)
        if new_look != self._look:
            self._look = new_look
            self._gaze.reset()
            self._groove.reset()
            self._emotions.reset()
            self._emotions.set_state(self._state)
        self._eye_expr_cache = None

    def set_mic_level(self, level: float) -> None:
        self._emotions.set_mic_level(level)
        self._eye_expr_cache = None

    def set_eye_music(self, name: str) -> None:
        self._eye_music = eye_music_or_default(name)
        self._groove.set_style(self._eye_music)
        self._eye_expr_cache = None

    def set_eye_bass(self, name: str) -> None:
        self._eye_bass = eye_bass_or_default(name)
        self._groove.set_mode(self._eye_bass)
        self._eye_expr_cache = None

    def set_eye_sensitivity(self, percent: object) -> None:
        self._groove.set_sensitivity(percent)
        self._eye_expr_cache = None

    def set_cursor(
        self,
        cursor_x: float,
        cursor_y: float,
        origin_x: float,
        origin_y: float,
    ) -> None:
        if self._panel.active or self._notif.active:  # the eyes slide down with panel or notif
            origin_y += self.eye_y - CAP_H / 2
        self._gaze.set_cursor(cursor_x, cursor_y, origin_x, origin_y)
        self._eye_expr_cache = None

    @property
    def eye_y(self) -> float:
        """Vertical centre of the icon: the middle of the body, but in the top strip while
        the panel shows a player."""
        middle = self.body_h / 2
        y = self._notif.eye_y(middle)
        return y + (CAP_H / 2 - y) * self._panel.player_blend

    @property
    def cover_alpha(self) -> float:
        return content_alpha(self._panel.blend, self._panel.player_blend)

    def point_buttons(
        self, cursor_x: float, cursor_y: float, origin_x: float, origin_y: float
    ) -> None:
        """Where the cursor is, for the player buttons (raw screen coordinates, `origin`
        as in set_pointer). Nothing is pointed at until the panel is fully open."""
        index = None
        bar_x = None
        if self._buttons_ready():
            x = cursor_x - (origin_x - PANEL_W / 2)
            y = cursor_y - (origin_y - CAP_H / 2)
            index = button_at(x, y)
            if seekable(self._track) and in_zone(x, y):
                bar_x = x
        self._buttons.point(index)
        self._seek.point(bar_x)

    def press_buttons(self, down: bool) -> str | None:
        """The left mouse button, once per frame, after point_buttons. Returns the name
        of a button that was just clicked."""
        index = self._buttons.press(down)
        return None if index is None else BUTTONS[index]

    def press_seek(self, down: bool) -> float | None:
        """The left mouse button, once per frame, after point_buttons. Returns the place
        of the track (seconds) that was just clicked on the progress bar."""
        x = self._seek.press(down)
        return None if x is None else seek_position(x, self._track.duration)

    @property
    def seek_hover(self) -> bool:
        return self._seek.hover

    @property
    def seek_bar(self) -> list[float]:
        """[shift of the bar's top edge, its height] in px: it thickens on hover."""
        return list(bar_geometry(self._seek.blend))

    @property
    def button_press(self) -> list[float]:
        return self._buttons.press_blends

    @property
    def button_opacity(self) -> float:
        return self._buttons.opacity

    def _buttons_ready(self) -> bool:
        return (
            self.panel_shown
            and self._panel.blend >= 1.0
            and self._track.present
            and self._track.live
        )

    @property
    def button_hover(self) -> list[float]:
        return self._buttons.blends

    @property
    def button_icons(self) -> list[str]:
        return button_icons(self._buttons.pause_blend)

    @property
    def track(self) -> TrackInfo:
        return self._track

    def set_track(self, track: TrackInfo, now: float) -> None:
        """The track for the panel; `now` is the island's own clock (seconds)."""
        self._track = track
        self._track_at = now

    def track_position(self, now: float) -> float:
        """Where the track is now: the last known position plus the time that passed."""
        return position_after(self._track, now - self._track_at)

    def set_panel(self, is_open: bool) -> None:
        self._panel.set_open(is_open)
        self._eye_expr_cache = None

    @property
    def hover_enabled(self) -> bool:
        return hover_enabled(self._expand_mode)

    def set_expand_mode(self, mode: object) -> None:
        """How the panel opens: 'off', 'hover', 'keys' or 'both' (anything else = 'off')."""
        self._expand_mode = mode_or_default(mode)
        if not self.hover_enabled:
            self._hover.reset()
            self._pointer_inside = False
        if not keys_enabled(self._expand_mode):
            self._key_open = False
        self._hover_blocked = False
        self._sync_panel()

    def toggle_panel(self) -> None:
        """The hotkey: open the panel, or close it however it was opened. Ignored unless
        the mode allows keys. After a close the cursor must leave the island before
        hover can open the panel again, or it would reopen at once."""
        if not keys_enabled(self._expand_mode):
            return
        if self._key_open or self._hover.wants_open:
            self._key_open = False
            self._hover.reset()
            self._hover_blocked = True
        else:
            self._key_open = True
        self._sync_panel()

    def _sync_panel(self) -> None:
        """Open or close the panel when the hotkey / hover decision changes (not every
        frame, so a panel set directly with set_panel is left alone)."""
        wanted = self._key_open or self._hover.wants_open
        if wanted != self._sources_want_open:
            self._sources_want_open = wanted
            self.set_panel(wanted)

    def set_pointer(
        self,
        cursor_x: float,
        cursor_y: float,
        origin_x: float,
        origin_y: float,
    ) -> None:
        """Where the cursor is, for hover (raw screen coordinates; `origin` is the
        centre of the collapsed island). Ignored unless hover is on."""
        if not self.hover_enabled:
            return
        if self._notif.active:
            self._pointer_inside = False
            return
        self._pointer_inside = self._in_zone(cursor_x, cursor_y, origin_x, origin_y)

    def _in_zone(
        self, cursor_x: float, cursor_y: float, origin_x: float, origin_y: float
    ) -> bool:
        """Is the cursor over the island: the panel while it is shown, else the body."""
        if self._panel.wanted_open and not self._answer_open():
            zone_w, zone_h = float(PANEL_W), float(PANEL_H)
        else:
            zone_w, zone_h = self.body_w, self.body_h
        return pointer_in_zone(
            cursor_x, cursor_y, origin_x, origin_y, CAP_H, zone_w, zone_h
        )

    @property
    def panel_shown(self) -> bool:
        """The panel is open (or opening) and not giving way to an answer."""
        return self._panel.wanted_open and not self._answer_open()

    @property
    def notif_shown(self) -> bool:
        return (
            self._notif.clickable
            and not self.panel_shown
            and not self._answer_open()
            and self._state == "idle"
        )

    def set_notif_pointer(
        self, cursor_x: float, cursor_y: float, origin_x: float, origin_y: float
    ) -> None:
        if not self.notif_shown:
            self._notif.point(None, None)
            return
        left = origin_x - self.body_w / 2.0
        top = origin_y - CAP_H / 2.0
        self._notif.point(cursor_x - left, cursor_y - top)

    def press_notif(self, down: bool) -> tuple[str, int] | None:
        if not self.notif_shown:
            self._notif.press(False)
            return None
        return self._notif.press(down)

    def solid_at(
        self, cursor_x: float, cursor_y: float, origin_x: float, origin_y: float
    ) -> bool:
        """Should the island window catch the mouse here? Only over the shown panel or
        active notification body; everywhere else the mouse goes through."""
        if self.panel_shown and self._panel.blend > 0.0:
            return pointer_in_zone(
                cursor_x, cursor_y, origin_x, origin_y, CAP_H, self.body_w, self.body_h
            )
        if self.notif_shown and self._notif.blend > 0.0:
            return pointer_in_zone(
                cursor_x, cursor_y, origin_x, origin_y, CAP_H, self.body_w, self.body_h
            )
        return False

    @property
    def keys_enabled(self) -> bool:
        return keys_enabled(self._expand_mode)

    @property
    def key_panel_open(self) -> bool:
        """The panel was opened by the hotkey (hover does not close it)."""
        return self._key_open

    def click_at(
        self, cursor_x: float, cursor_y: float, origin_x: float, origin_y: float
    ) -> None:
        """A mouse click at this place. It closes a hotkey-opened panel when it is outside
        the island; a click inside, or any click while the panel was opened by hover, does
        nothing (hover closes its own panel when the cursor leaves)."""
        if self._key_open and not self._in_zone(cursor_x, cursor_y, origin_x, origin_y):
            self._key_open = False
            self._sync_panel()

    def set_lyric_mode(self, mode: object) -> None:
        self._lyrics.set_mode(mode)

    def set_lyrics(self, index: int, current: str, next_line: str) -> None:
        self._lyrics.set_frame(index, current, next_line)

    def show_indicator(self, kind: str, label: str, active: bool = True) -> None:
        self._indicator.trigger(kind, label, active)

    def show_volume(self, percent: int, muted: bool = False) -> None:
        self._volume.trigger(percent, muted)

    def show_notification(self, item: NotifItem) -> None:
        self._notif.push(item)

    def set_notif_style(self, style: str) -> None:
        self._notif.set_style(style)

    def set_edge(self, name: str) -> None:
        self._edge = edge_or_default(name)

    def set_edge_sensitivity(self, percent: object) -> None:
        self._edge_sensitivity = edge_sensitivity_or_default(percent)

    def set_transparency(self, percent: object) -> None:
        value = parse_percent(percent)
        self._transparency = DEFAULT_ISLAND_TRANSPARENCY if value is None else value
        if not self._veil_enabled():
            self._veil.clear()

    def wallpaper_changing(self) -> None:
        self._veil.trigger(self._now, self._veil_enabled())

    def set_spectrum(self, frame: SpectrumFrame) -> None:
        self._target_spectrum = frame
        self._eye_expr_cache = None

    def set_audio_silent(self, silent: bool) -> None:
        self._audio_silent = bool(silent)
        self._eye_expr_cache = None

    def show_text(self, text: str) -> None:
        self._spans = []
        self._reveal = False
        self._text = text
        self._width_key = -1
        self._update_targets()
        self._open_w = self._target_w
        self._open_lines_h = self._target_lines_h
        self._scroll = self._target_scroll
        self._expand_target = 1.0
        self._eye_expr_cache = None

    def clear_text(self) -> None:
        self._expand_target = 0.0
        self._eye_expr_cache = None

    def update_reveal_text(self, text: str) -> None:
        if not self._reveal:
            return
        self._text = text
        limit = len(text)
        self._shown = min(self._shown, limit)
        self._base = min(self._base, limit)
        if self._active is not None:
            start, end, seconds, t0 = self._active
            self._active = (min(start, limit), min(end, limit), seconds, t0)
        self._eye_expr_cache = None

    def start_reveal(self, text: str) -> None:
        self._spans = []
        self._text = text
        self._reveal = True
        self._shown = 0
        self._base = 0
        self._active = None
        self._width_key = -1
        self._open_w = float(CAP_W)
        self._target_w = float(CAP_W)
        self._open_lines_h = self._line_h
        self._target_lines_h = self._line_h
        self._scroll = 0.0
        self._target_scroll = 0.0
        self._expand_target = 1.0
        self._eye_expr_cache = None

    def reveal_chunk(self, start: int, end: int, seconds: float, now: float) -> None:
        self._now = now
        if not self._reveal:
            return
        if self._active is not None:
            self._base = max(self._base, self._active[1])
        self._base = max(self._base, min(start, len(self._text)))
        self._active = (start, end, seconds, now)
        self._update_reveal(now)
        self._emotions.on_speech_chunk(seconds)
        self._eye_expr_cache = None

    def finish_reveal(self) -> None:
        if not self._reveal:
            return
        self._reveal = False
        self._active = None
        self._spans = add_span(self._spans, self._shown, len(self._text), self._now)
        self._shown = len(self._text)
        if self._look == "eyes":
            self._emotions.trigger_event("speaking_done")
        self._eye_expr_cache = None

    def tick(self, dt: float, now: float) -> None:
        self._eye_expr_cache = None
        dt = min(max(dt, 0.0), MAX_TICK)
        self._now = now
        self._wave = ease_params(
            self._wave, wave_params(self._state), blend_factor(dt, WAVE_EASE_RATE)
        )
        target_spec = self._silent_spectrum if self._audio_silent else self._target_spectrum
        self._spectrum = ease_spectrum(self._spectrum, target_spec, dt)
        want_eq = should_show_music(
            self._edge,
            self._state,
            self._expand,
            self._target_spectrum.active and not self._audio_silent,
        )
        self._eq_blend = ease_blend(self._eq_blend, want_eq, dt)
        phase_speed = self._wave.speed
        if self._edge == "pulse" and self._eq_blend > 0.0:
            _, _, beat_speed = pulse_wave(
                self._wave.amplitude,
                self._wave.spatial,
                self._spectrum.bass,
                self._spectrum.energy,
                self._spectrum.treble,
                self._eq_blend,
            )
            phase_speed += (beat_speed - phase_speed) * self._eq_blend
        self._phase += dt * phase_speed
        self._eq_phase += dt * (EQ_PHASE_BASE + EQ_PHASE_ENERGY * self._spectrum.energy)
        self._pulse_t += dt
        self._icon_t += dt
        self._color_t = min(1.0, self._color_t + dt / COLOR_SECONDS)
        self._step_expand(dt)
        if self.hover_enabled:
            if self._hover_blocked and not self._pointer_inside:
                self._hover_blocked = False
            self._hover.tick(dt, self._pointer_inside and not self._hover_blocked)
        self._sync_panel()
        self._panel.tick(dt, not self._answer_open(), self._track.present)
        if not self._buttons_ready():
            self._buttons.point(None)
            self._seek.point(None)
        self._seek.tick(dt)
        self._buttons.tick(
            dt,
            self._track.live,
            animate=self._panel.blend > 0.0,
            playing=self._track.playing,
        )
        notif_busy = (
            self._state != "idle" or self._answer_open() or self._panel.active
        )
        close_s = (
            LYRIC_SHOW_S
            if (
                self._lyrics.has_text
                and not self._panel.wanted_open
                and not self._audio_silent
            )
            else None
        )
        self._indicator.tick(
            dt,
            notif_busy,
            blocked=self._notif.wanted or self._volume.wanted,
            close_seconds=close_s,
        )
        self._volume.tick(
            dt,
            notif_busy,
            blocked=self._indicator.active or self._notif.active,
            close_seconds=close_s,
        )
        self._notif.tick(
            dt,
            notif_busy,
            blocked=self._indicator.active or self._volume.active,
            close_seconds=close_s,
        )
        lyrics_allowed = (
            self._state == "idle"
            and not self._answer_open()
            and not self._indicator.wanted
            and not self._volume.wanted
            and not self._notif.wanted
            and not self._audio_silent
        )
        self._lyrics.tick(dt, lyrics_allowed and not self._panel.wanted_open)
        self._update_reveal(now)
        self._spans = live_spans(self._spans, now)
        self._update_targets()
        self._open_w = ease_width(self._open_w, self._target_w, dt, WIDTH_EASE_RATE)
        self._open_lines_h = ease_width(
            self._open_lines_h, self._target_lines_h, dt, WIDTH_EASE_RATE
        )
        self._scroll = ease_width(
            self._scroll, self._target_scroll, dt, SCROLL_EASE_RATE
        )
        self._gaze.tick(dt, now, active=self._gaze_active())
        move_seq = self._gaze.move_count
        if move_seq != self._last_gaze_move:
            self._last_gaze_move = move_seq
            if self._gaze_active():
                self._emotions.interrupt_idle()
        self._groove.tick(dt, self._spectrum, active=self._groove_active())
        gaze_active = self._gaze_active() and (
            abs(self._gaze.offset[0]) > 0.02 or abs(self._gaze.offset[1]) > 0.02
        )
        music_active = self._groove_active() and (
            self._target_spectrum.active or self._groove.blend > 0.05
        )
        expanded = self._expand > 0.05 or self._expand_target > 0.0
        self._veil.tick(dt, now, self._veil_enabled())
        self._emotions.tick(
            dt,
            now,
            gaze_active=gaze_active,
            music_active=music_active or self._lyrics.active,
            expanded=expanded,
        )

    # ---- inside ----
    def _veil_enabled(self) -> bool:
        return self._view == "glass" and self._transparency > 0

    def _answer_open(self) -> bool:
        return self._expand > 0.0 or self._expand_target > 0.0

    def _calm_eyes(self) -> bool:
        return self._look == "eyes" and self._state == "idle" and not self._answer_open()

    def _gaze_active(self) -> bool:
        return (
            self._calm_eyes()
            and not self._lyrics.active
            and not self._indicator.active
            and not self._volume.active
            and not self._notif.active
        )

    def _groove_active(self) -> bool:
        return (
            self._eye_music != "off"
            and self._calm_eyes()
            and not self._notif.active
            and not self._audio_silent
        )

    def _step_expand(self, dt: float) -> None:
        if self._expand_p == self._expand_target:
            return
        self._expand_p = step_toward(
            self._expand_p, self._expand_target, dt, EXPAND_SECONDS
        )
        self._expand = smoothstep(self._expand_p)
        if self._expand_p == self._expand_target and self._expand <= 0.0:
            self._forget_text()

    def _forget_text(self) -> None:
        self._spans = []
        self._text = ""
        self._reveal = False
        self._active = None
        self._shown = 0
        self._open_w = float(CAP_W)
        self._target_w = float(CAP_W)
        self._open_lines_h = self._line_h
        self._target_lines_h = self._line_h
        self._scroll = 0.0
        self._target_scroll = 0.0
        self._width_key = -1

    def _update_reveal(self, now: float) -> None:
        if not self._reveal:
            return
        shown = self._base
        if self._active is not None:
            start, end, seconds, t0 = self._active
            progress = progress_at(now - t0, seconds)
            shown = max(shown, reveal_end(self._text, start, end, progress))
        if shown > self._shown:
            self._spans = add_span(self._spans, self._shown, shown, now)
        self._shown = shown

    def _update_targets(self) -> None:
        text = self.visible_text
        if len(text) == self._width_key:
            return
        self._width_key = len(text)
        width, height = self._measure(text) if text else (0.0, 0.0)
        self._target_w = target_body_width(width, CAP_W, EXP_W, TEXT_LEFT, TEXT_RIGHT)
        self._target_lines_h = max(
            self._line_h, visible_lines_height(height, self._line_h, MAX_LINES)
        )
        self._target_scroll = scroll_for(height, self._line_h, MAX_LINES)
