"""The island as a Qt Quick window (stage 28b). Runs as its own process.

Run: python -m friday.island_quick
Commands arrive on stdin, one per line, like in friday.island_qt: "state <name>",
"theme <name>", "text <base64>", "clear", "reveal <base64>", "chunk <first> <last> <seconds>",
"done" or "quit". The process prints "ready" once the window is shown and exits when stdin
closes. The animation lives in IslandModel and the outline in island_shape; this file only
moves data between them and the page friday/ui/island.qml. Live-checked, no unit tests.
"""

from __future__ import annotations

import base64
import binascii
import math
import os
import signal
import sys
import threading
import time
from pathlib import Path

from PySide6.QtCore import (
    Property,
    QObject,
    QPointF,
    QRectF,
    Qt,
    QTimer,
    QUrl,
    Signal,
    Slot,
)
from PySide6.QtGui import (
    QColor,
    QCursor,
    QFont,
    QFontDatabase,
    QFontMetricsF,
    QGuiApplication,
    QSurfaceFormat,
)
from PySide6.QtQuick import QQuickView

from friday.island_logic import WAVE_PAD
from friday.island_looks import is_soft_look
from friday.island_model import (
    CAP_H,
    EXP_W,
    MAX_LINES,
    PAD_V,
    TEXT_LEFT,
    TEXT_RIGHT,
    WRAP_W,
    IslandModel,
)
from friday.island_edges import parse_spectrum_line
from friday.island_lyrics import (
    LINE_ROWS,
    LYRIC_ICON_X,
    LYRIC_MAX_W,
    LYRIC_TEXT_LEFT,
    LYRIC_TEXT_RIGHT,
    LYRIC_WRAP_W,
)
from friday.island_indicator import (
    INDICATOR_ICON_X,
    INDICATOR_TEXT_RIGHT,
    parse_indicator_arg,
)
from friday.island_volume import (
    VOLUME_RIGHT,
    parse_volume_arg,
)
from friday.island_notif import (
    STYLE_COMPACT,
    NotifItem,
    format_notif_action_line,
    parse_notif_arg,
)
from friday.notif_icon import safe_notif_icon_path
from friday.island_lyrics_wire import parse_lyric_line
from friday.island_panel import panel_window_height
from friday.island_shape import FLARE, edge_geometry
from friday.backdrop_lag import LAGGED_KINDS, OutlineLag, lag_from_env
from friday.island_backdrop import IslandBackdrop
from friday.island_buttons import (
    BUTTON_CY,
    BUTTON_D,
    BUTTON_SPACING,
    HOVER_ALPHA,
    PRESS_ALPHA,
    PRESS_SCALE,
    format_button_line,
)
from friday.island_expand import (
    format_hotkey_result,
    keys_enabled,
    mode_or_default,
    parse_expand_arg,
)
from friday.island_hotkey import HotkeyListener
from friday.island_input import InputGate, apply_input_mode
from friday.island_player import (
    ARTIST_ALPHA,
    ARTIST_PX,
    ARTIST_Y,
    BAR_H,
    BAR_TRACK_ALPHA,
    BAR_Y,
    COVER_PAD,
    COVER_RADIUS,
    COVER_SIZE,
    COVER_TOP,
    TEXT_FADE_IN,
    TEXT_FADE_OUT,
    TEXT_LEFT as COLUMN_LEFT,  # not the answer's TEXT_LEFT of island_model
    TEXT_RIGHT as COLUMN_RIGHT,
    TIME_ALPHA,
    TIME_PX,
    TIME_Y,
    TITLE_PX,
    progress_view,
)
from friday.island_track import TrackInfo, parse_track_arg
from friday.track_swap import MAX_TAG_CHARS, TrackSwap
from friday.panel_cover import cache_folder, safe_cover_path
from friday.island_mouse import ClickWatcher, buttons_down, left_down
from friday.island_seek import format_seek_line
from friday.music_spectrum import SpectrumFrame
from friday.transparency import parse_percent
from friday.island_noise import make_noise_png, noise_level_or_none, tile_size

ROOT = Path(__file__).resolve().parent.parent
QML_PATH = ROOT / "friday" / "ui" / "island.qml"
FPS_LOG = ROOT / "data" / "island_fps.txt"
WINDOW_W = max(EXP_W, LYRIC_MAX_W) + 2 * FLARE
EYE_BOX_W = 96
EYE_BOX_H = 56
DOT_LEFT = 22  # dot position (from the body's left edge) when expanded
FONT_PX = 13
FONT_FAMILIES = ["Rubik", "Segoe UI", "sans-serif"]
MAX_PAYLOAD = 8000  # base64 characters accepted per text command


def pick_family() -> str:
    """The first installed font of the list; the page takes one name only."""
    installed = set(QFontDatabase.families())
    for name in FONT_FAMILIES:
        if name in installed:
            return name
    return "Segoe UI"


class IslandBackend(QObject):
    """Holds the model; the page reads its properties after every frame."""

    changed = Signal()
    iconCountChanged = Signal()  # noqa: N815
    trackChanged = Signal()  # noqa: N815  (only when the title or the artist changes)
    coverChanged = Signal()  # noqa: N815  (only when the cover file changes, not per frame)
    _hotkey_pressed = Signal()  # emitted by the hotkey thread, handled on the Qt thread

    def __init__(self, font: QFont) -> None:
        super().__init__()
        self._family = font.family()
        metrics = QFontMetricsF(font)
        flags = int(Qt.TextFlag.TextWordWrap | Qt.AlignmentFlag.AlignLeft)

        def measure(text: str, wrap: int = WRAP_W) -> tuple[float, float]:
            rect = metrics.boundingRect(QRectF(0, 0, wrap, 10000), flags, text)
            return rect.width(), rect.height()

        line_h = metrics.lineSpacing()
        self._model = IslandModel(
            measure, line_h, lyric_measure=lambda text: measure(text, LYRIC_WRAP_W)
        )
        self._noise_url = ""
        self._cover_url = ""
        self._notif_folder = cache_folder(ROOT)
        self._swap = TrackSwap()
        self._applied = (self._swap.track, self._swap.received_at)
        self._track_texts = ("", "")
        self._track_view = (-1.0, "0:00", "")
        self._noise_canvas = (WINDOW_W, 1.0, 1.0)  # width, height, device pixel ratio
        self._noise_count = 0
        rows = max(MAX_LINES, 2 * LINE_ROWS)  # two wrapped lyric lines are the tallest
        self._height = max(
            CAP_H + 24, math.ceil(max(CAP_H, line_h * rows + 2 * PAD_V)) + WAVE_PAD
        )
        self._height = panel_window_height(self._height)
        self._outline: list[QPointF] = []
        self._line: list[QPointF] = []
        self._icon: list[float] = []
        self._icon_n = 0
        self._origin: tuple[float, float] | None = None
        self._eye_left: list[QPointF] = []
        self._eye_right: list[QPointF] = []
        self._raw_outline: list[tuple[float, float]] = []
        self._backdrop: IslandBackdrop | None = None
        self._backdrop_lag = OutlineLag(lag_from_env(os.environ))
        self._clicks = ClickWatcher()
        self._input_gate: InputGate | None = None
        self._hotkey = HotkeyListener(self._hotkey_pressed.emit, _report_hotkey)
        self._hotkey_pressed.connect(
            self.toggle_panel_key, Qt.ConnectionType.QueuedConnection
        )
        self._publish()

    def set_backdrop_controller(self, backdrop: IslandBackdrop) -> None:
        self._backdrop = backdrop

    def set_track(self, track: TrackInfo) -> None:
        self._swap.set_track(track, time.monotonic())
        self._apply_swap()

    def _apply_swap(self) -> None:
        """Hand the page what TrackSwap lets through: title and cover change together."""
        swap = self._swap
        if (swap.track, swap.received_at) != self._applied:
            self._applied = (swap.track, swap.received_at)
            self._model.set_track(swap.track, swap.received_at)
        if swap.cover != self._cover_url:
            self._cover_url = swap.cover
            self.coverChanged.emit()
        texts = (swap.track.title, swap.track.artist)
        if texts != self._track_texts:
            self._track_texts = texts
            self.trackChanged.emit()

    def set_cover(self, path: str, tag: str = "") -> None:
        """The panel cover: only a file of the cache folder is shown, anything else clears it."""
        found = safe_cover_path(path, cache_folder(ROOT)) if path else None
        url = QUrl.fromLocalFile(str(found)).toString() if found else ""
        self._swap.set_cover(url, tag)
        self._apply_swap()

    def set_origin(self, x: float, y: float) -> None:
        self._origin = (x, y)

    def set_input_window(self, hwnd: int) -> None:
        """The island window that catches the mouse over the open panel (else click-through)."""
        self._input_gate = InputGate(lambda through: apply_input_mode(hwnd, through))

    def window_height(self) -> int:
        return self._height

    def _publish(self) -> None:
        m = self._model
        calm = (m.wave_amplitude, m.wave_spatial, m.phase)
        out, line = edge_geometry(
            WINDOW_W,
            m.body_w,
            m.body_h,
            m.edge,
            calm,
            m.spectrum,
            m.eq_phase,
            m.eq_blend,
            scale=m.edge_scale,
        )
        self._outline = [QPointF(x, y) for x, y in out]
        self._raw_outline = out
        self._line = [QPointF(x, y) for x, y in line]
        if m.look == "eyes":
            left_pts, right_pts = m.eye_outlines
            cx = EYE_BOX_W / 2.0
            cy = EYE_BOX_H / 2.0
            self._eye_left = [QPointF(cx + x, cy + y) for x, y in left_pts]
            self._eye_right = [QPointF(cx + x, cy + y) for x, y in right_pts]
            self._icon = []
            if self._icon_n != 0:
                self._icon_n = 0
                self.iconCountChanged.emit()
        else:
            self._eye_left = []
            self._eye_right = []
            shapes = m.icon_shapes
            self._icon = [v for shape in shapes for v in shape]
            if len(shapes) != self._icon_n:
                self._icon_n = len(shapes)
                self.iconCountChanged.emit()
        self._track_view = progress_view(
            m.track, m.track_position(time.monotonic())
        )
        delayed = self._backdrop_lag.push(self._raw_outline)
        if self._backdrop is not None:
            kind = m.backdrop_brush_kind
            self._backdrop.update(
                kind, delayed if kind in LAGGED_KINDS else self._raw_outline
            )
        self.changed.emit()

    # ---- called by the page ----
    @Slot(float)
    def frame(self, dt: float) -> None:
        gaze = self._model.look == "eyes"
        if self._origin is not None and (gaze or self._model.hover_enabled or self._model.notif_shown):
            pos = QCursor.pos()
            cx, cy = float(pos.x()), float(pos.y())
            ox, oy = self._origin
            self._model.set_pointer(cx, cy, ox, oy)
            self._model.set_notif_pointer(cx, cy, ox, oy)
            if gaze:
                self._model.set_cursor(cx, cy, ox, oy)
        else:
            self._model.set_notif_pointer(-1.0, -1.0, 0.0, 0.0)
        if self._origin is not None and self._model.keys_enabled:
            if self._clicks.update(buttons_down()) and self._model.key_panel_open:
                pos = QCursor.pos()
                self._model.click_at(
                    float(pos.x()), float(pos.y()), self._origin[0], self._origin[1]
                )
        self._update_panel_input()
        self._update_buttons()
        self._swap.tick(time.monotonic())
        self._apply_swap()
        self._model.tick(dt, time.monotonic())
        self._publish()

    def _update_panel_input(self) -> None:
        """Solid over the shown panel (clicks stay in it), click-through everywhere else."""
        gate = self._input_gate
        if gate is None or self._origin is None:
            return
        solid = False
        if self._model.panel_shown or self._model.notif_shown:
            pos = QCursor.pos()
            ox, oy = self._origin
            solid = self._model.solid_at(float(pos.x()), float(pos.y()), ox, oy)
        gate.update(solid)

    def _update_buttons(self) -> None:
        if self._origin is None:
            return
        if self._model.panel_shown:  # else the model drops the hover itself
            pos = QCursor.pos()
            ox, oy = self._origin
            self._model.point_buttons(float(pos.x()), float(pos.y()), ox, oy)
        # asked every frame, so a button already held is never taken for a new press
        down = left_down()
        name = self._model.press_buttons(down)
        if name is not None:
            print(format_button_line(name), flush=True)
        seconds = self._model.press_seek(down)
        if seconds is not None:
            print(format_seek_line(seconds), flush=True)
        notif_action = self._model.press_notif(down)
        if notif_action is not None:
            print(format_notif_action_line(*notif_action), flush=True)

    # ---- commands from stdin ----
    def set_state(self, state: str) -> None:
        self._model.set_state(state)

    def set_theme(self, theme: str) -> None:
        self._model.set_theme(theme)

    def set_accent(self, accent: str) -> None:
        self._model.set_accent(accent)

    def set_look(self, look: str) -> None:
        self._model.set_look(look)

    def set_edge(self, edge: str) -> None:
        self._model.set_edge(edge)

    def set_eye_music(self, mode: str) -> None:
        self._model.set_eye_music(mode)

    def set_eye_bass(self, mode: str) -> None:
        self._model.set_eye_bass(mode)

    def set_eye_sensitivity(self, percent: int) -> None:
        self._model.set_eye_sensitivity(percent)

    def set_edge_sensitivity(self, percent: int) -> None:
        self._model.set_edge_sensitivity(percent)

    def set_island_transparency(self, percent: int) -> None:
        self._model.set_transparency(percent)

    def set_glass_mode(self, mode: str) -> None:
        self._model.set_glass_mode(mode)

    def wallpaper_changing(self) -> None:
        self._model.wallpaper_changing()

    def set_mic_level(self, level: float) -> None:
        self._model.set_mic_level(level)

    def set_spectrum(self, frame: SpectrumFrame) -> None:
        self._model.set_spectrum(frame)

    def set_lyric_mode(self, mode: str) -> None:
        self._model.set_lyric_mode(mode)

    def set_island_expand(self, mode: str, hotkey: str) -> None:
        self._model.set_expand_mode(mode)
        keys = keys_enabled(mode_or_default(mode))
        self._hotkey.set_hotkey(hotkey if keys else "")

    def toggle_panel_key(self) -> None:
        self._model.toggle_panel()

    def close_hotkey(self) -> None:
        self._hotkey.close()

    def set_lyrics(self, index: int, current: str, next_line: str) -> None:
        self._model.set_lyrics(index, current, next_line)

    def show_indicator(self, kind: str, label: str, active: bool) -> None:
        self._model.show_indicator(kind, label, active)

    def show_volume(self, percent: int, muted: bool) -> None:
        self._model.show_volume(percent, muted)

    def set_audio_silent(self, silent: bool) -> None:
        self._model.set_audio_silent(silent)

    def show_notification(self, item: NotifItem) -> None:
        found = (
            safe_notif_icon_path(item.icon_path, self._notif_folder)
            if item.icon_path
            else None
        )
        url = QUrl.fromLocalFile(str(found)).toString() if found else ""
        self._model.show_notification(
            NotifItem(item.notif_id, item.app_name, item.title, item.body, url)
        )

    def set_notif_style(self, style: str) -> None:
        self._model.set_notif_style(style)

    def show_text(self, text: str) -> None:
        self._model.show_text(text)

    def clear_text(self) -> None:
        self._model.clear_text()

    def update_reveal_text(self, text: str) -> None:
        self._model.update_reveal_text(text)

    def start_reveal(self, text: str) -> None:
        self._model.start_reveal(text)

    def reveal_chunk(self, first: int, last: int, seconds: float) -> None:
        self._model.reveal_chunk(first, last, seconds, time.monotonic())

    def finish_reveal(self) -> None:
        self._model.finish_reveal()

    # ---- properties read by the page (names are camelCase on purpose) ----
    @Property(int, constant=True)
    def windowW(self) -> int:  # noqa: N802
        return WINDOW_W

    @Property(int, constant=True)
    def windowH(self) -> int:  # noqa: N802
        return self._height

    @Property(str, constant=True)
    def fontFamily(self) -> str:  # noqa: N802
        return self._family

    @Property(int, constant=True)
    def textLeft(self) -> int:  # noqa: N802
        return TEXT_LEFT

    @Property(int, constant=True)
    def textRight(self) -> int:  # noqa: N802
        return TEXT_RIGHT

    @Property(int, constant=True)
    def wrapW(self) -> int:  # noqa: N802
        return WRAP_W

    @Property("QVariantList", notify=changed)  # type: ignore[arg-type]
    def outline(self) -> list:
        return self._outline

    @Property("QVariantList", notify=changed)  # type: ignore[arg-type]
    def lightLine(self) -> list:  # noqa: N802
        return self._line

    @Property(float, notify=changed)
    def bodyW(self) -> float:  # noqa: N802
        return self._model.body_w

    @Property(float, notify=changed)
    def bodyH(self) -> float:  # noqa: N802
        return self._model.body_h

    @Property(float, notify=changed)
    def linesH(self) -> float:  # noqa: N802
        return self._model.lines_h

    @Property(float, notify=changed)
    def scroll(self) -> float:
        return self._model.scroll

    @Property(float, notify=changed)
    def pulse(self) -> float:
        return self._model.pulse

    @Property(float, notify=changed)
    def textAlpha(self) -> float:  # noqa: N802
        return self._model.text_alpha

    @Property(float, notify=changed)
    def eyeY(self) -> float:  # noqa: N802
        return self._model.eye_y

    @Property(str, notify=coverChanged)
    def coverSource(self) -> str:  # noqa: N802
        return self._cover_url

    @Property(float, notify=changed)
    def coverAlpha(self) -> float:  # noqa: N802
        return self._model.cover_alpha

    @Property(int, constant=True)
    def coverSize(self) -> int:  # noqa: N802
        return COVER_SIZE

    @Property(int, constant=True)
    def coverRadius(self) -> int:  # noqa: N802
        return COVER_RADIUS

    @Property(int, constant=True)
    def coverPad(self) -> int:  # noqa: N802
        return COVER_PAD

    @Property(int, constant=True)
    def coverTop(self) -> int:  # noqa: N802
        return COVER_TOP

    @Property(str, notify=trackChanged)
    def trackTitle(self) -> str:  # noqa: N802
        return self._track_texts[0]

    @Property(str, notify=trackChanged)
    def trackArtist(self) -> str:  # noqa: N802
        return self._track_texts[1]

    @Property(float, notify=changed)
    def trackProgress(self) -> float:  # noqa: N802
        return self._track_view[0]

    @Property(str, notify=changed)
    def trackElapsed(self) -> str:  # noqa: N802
        return self._track_view[1]

    @Property(str, notify=changed)
    def trackTotal(self) -> str:  # noqa: N802
        return self._track_view[2]

    @Property(int, constant=True)
    def textColumnLeft(self) -> int:  # noqa: N802
        return COLUMN_LEFT

    @Property(int, constant=True)
    def textColumnRight(self) -> int:  # noqa: N802
        return COLUMN_RIGHT

    @Property("QVariantList", constant=True)  # type: ignore[arg-type]
    def playerLayout(self) -> list:  # noqa: N802
        """Numbers for the text column: sizes, positions and dimming, see island_player.py."""
        return [
            TITLE_PX, ARTIST_PX, TIME_PX, ARTIST_Y, BAR_Y, BAR_H, TIME_Y,
            ARTIST_ALPHA, TIME_ALPHA, BAR_TRACK_ALPHA,
            int(TEXT_FADE_OUT * 1000), int(TEXT_FADE_IN * 1000),
        ]  # fmt: skip

    @Property("QVariantList", constant=True)  # type: ignore[arg-type]
    def buttonLayout(self) -> list:  # noqa: N802
        """Diameter, spacing, centre height, circle opacity (hover, pressed) and the
        icon size while pressed, see island_buttons.py."""
        return [
            BUTTON_D, BUTTON_SPACING, BUTTON_CY, HOVER_ALPHA, PRESS_ALPHA, PRESS_SCALE,
        ]  # fmt: skip

    @Property("QVariantList", notify=changed)  # type: ignore[arg-type]
    def buttonPress(self) -> list:  # noqa: N802
        return self._model.button_press

    @Property(float, notify=changed)
    def buttonOpacity(self) -> float:  # noqa: N802
        return self._model.button_opacity

    @Property("QVariantList", notify=changed)  # type: ignore[arg-type]
    def buttonIcons(self) -> list:  # noqa: N802
        return self._model.button_icons

    @Property("QVariantList", notify=changed)  # type: ignore[arg-type]
    def seekBar(self) -> list:  # noqa: N802
        """Shift of the progress bar's top edge and its height (thicker on hover)."""
        return self._model.seek_bar

    @Property("QVariantList", notify=changed)  # type: ignore[arg-type]
    def buttonHover(self) -> list:  # noqa: N802
        return self._model.button_hover

    @Property(float, notify=changed)
    def dotX(self) -> float:  # noqa: N802
        m = self._model
        left = (WINDOW_W - m.body_w) / 2
        x = WINDOW_W / 2 + (left + DOT_LEFT - WINDOW_W / 2) * m.expand
        ind_blend = max(m.indicator.blend, m.volume.blend)
        side_x = left + LYRIC_ICON_X + (INDICATOR_ICON_X - LYRIC_ICON_X) * ind_blend
        side_x += (left + m.notif.icon_x - side_x) * m.notif.blend
        side_blend = min(
            1.0, m.lyrics.blend + m.indicator.blend + m.volume.blend + m.notif.blend
        )
        x += (side_x - x) * side_blend
        return m.panel.center_x(x, WINDOW_W / 2)

    @Property(int, constant=True)
    def lyricLeft(self) -> int:  # noqa: N802
        return LYRIC_TEXT_LEFT

    @Property(int, constant=True)
    def lyricRight(self) -> int:  # noqa: N802
        return LYRIC_TEXT_RIGHT

    @Property(int, constant=True)
    def lyricWrapW(self) -> int:  # noqa: N802
        return LYRIC_WRAP_W

    @Property(float, notify=changed)
    def lyricAlpha(self) -> float:  # noqa: N802
        m = self._model
        return m.lyrics.text_alpha * (1.0 - min(1.0, m.notif.content_alpha * 2.0))

    @Property(float, notify=changed)
    def lyricH(self) -> float:  # noqa: N802
        return self._model.lyrics.content_h

    @Property("QVariantList", notify=changed)  # type: ignore[arg-type]
    def lyricRows(self) -> list:  # noqa: N802
        return [[row.text, row.y, row.alpha] for row in self._model.lyrics.rows]

    @Property(int, constant=True)
    def indicatorRight(self) -> int:  # noqa: N802
        return int(INDICATOR_TEXT_RIGHT)

    @Property(float, notify=changed)
    def indicatorAlpha(self) -> float:  # noqa: N802
        m = self._model
        return m.indicator.text_alpha * (1.0 - min(1.0, m.lyrics.text_alpha * 2.0))

    @Property(str, notify=changed)
    def indicatorKind(self) -> str:  # noqa: N802
        return self._model.indicator.kind

    @Property(str, notify=changed)
    def indicatorLabel(self) -> str:  # noqa: N802
        return self._model.indicator.label

    @Property(str, notify=changed)
    def indicatorAccent(self) -> str:  # noqa: N802
        return self._model.indicator.accent_for(self._model.dot_color)

    @Property(int, constant=True)
    def volumeRight(self) -> int:  # noqa: N802
        return int(VOLUME_RIGHT)

    @Property(float, notify=changed)
    def volumeAlpha(self) -> float:  # noqa: N802
        m = self._model
        return m.volume.content_alpha * (1.0 - min(1.0, m.lyrics.text_alpha * 2.0))

    @Property(float, notify=changed)
    def volumeLevel(self) -> float:  # noqa: N802
        return self._model.volume.level

    @Property(bool, notify=changed)
    def volumeMuted(self) -> bool:  # noqa: N802
        return self._model.volume.muted

    @Property(str, notify=changed)
    def volumeLabel(self) -> str:  # noqa: N802
        return self._model.volume.label

    @Property(str, notify=changed)
    def volumeAccent(self) -> str:  # noqa: N802
        return self._model.volume.accent_for(self._model.dot_color)

    @Property(float, notify=changed)
    def notifAlpha(self) -> float:  # noqa: N802
        m = self._model
        return m.notif.content_alpha * (1.0 - min(1.0, m.lyrics.text_alpha * 2.0))

    @Property(bool, notify=changed)
    def notifCompact(self) -> bool:  # noqa: N802
        return self._model.notif.style == STYLE_COMPACT

    @Property(int, notify=changed)
    def notifQueueCount(self) -> int:  # noqa: N802
        return self._model.notif.queue_count

    @Property(bool, notify=changed)
    def notifHover(self) -> bool:  # noqa: N802
        return self._model.notif.hovering

    @Property(bool, notify=changed)
    def notifCloseHover(self) -> bool:  # noqa: N802
        return self._model.notif.close_hover

    @Property(bool, notify=changed)
    def notifPressed(self) -> bool:  # noqa: N802
        return self._model.notif.pressed

    @Property("QVariantList", notify=changed)  # type: ignore[arg-type]
    def notifCurrent(self) -> list:  # noqa: N802
        n = self._model.notif
        item = n.current
        if item is None:
            return []
        alpha = n.current_alpha * (1.0 - min(1.0, self._model.lyrics.text_alpha * 2.0))
        badge = (item.app_name[:1] or "W").upper()
        return [item.app_name, item.title, item.body, item.icon_path, n.current_y_offset, alpha, badge]

    @Property("QVariantList", notify=changed)  # type: ignore[arg-type]
    def notifOutgoing(self) -> list:  # noqa: N802
        n = self._model.notif
        item = n.outgoing
        if item is None:
            return []
        alpha = n.outgoing_alpha * (1.0 - min(1.0, self._model.lyrics.text_alpha * 2.0))
        badge = (item.app_name[:1] or "W").upper()
        return [item.app_name, item.title, item.body, item.icon_path, n.outgoing_y_offset, alpha, badge]

    @Property(str, notify=changed)
    def visibleText(self) -> str:  # noqa: N802
        return self._model.visible_text

    @Property(int, notify=iconCountChanged)
    def iconCount(self) -> int:  # noqa: N802
        return self._icon_n

    @Property("QVariantList", notify=changed)  # type: ignore[arg-type]
    def iconData(self) -> list:  # noqa: N802
        return self._icon

    @Property(bool, notify=changed)
    def iconSoft(self) -> bool:  # noqa: N802
        return is_soft_look(self._model.look)

    @Property(float, notify=changed)
    def iconAngle(self) -> float:  # noqa: N802
        return self._model.icon_angle

    @Property(bool, notify=changed)
    def isEyes(self) -> bool:  # noqa: N802
        return self._model.look == "eyes"

    @Property(int, constant=True)
    def eyeBoxW(self) -> int:  # noqa: N802
        return EYE_BOX_W

    @Property(int, constant=True)
    def eyeBoxH(self) -> int:  # noqa: N802
        return EYE_BOX_H

    @Property("QVariantList", notify=changed)  # type: ignore[arg-type]
    def eyeLeft(self) -> list:  # noqa: N802
        return self._eye_left

    @Property("QVariantList", notify=changed)  # type: ignore[arg-type]
    def eyeRight(self) -> list:  # noqa: N802
        return self._eye_right

    @Property(str, notify=changed)
    def markup(self) -> str:
        return self._model.markup

    @Property(str, notify=changed)
    def dotColor(self) -> str:  # noqa: N802
        return self._model.dot_color

    @Property(str, notify=changed)
    def bodyColor(self) -> str:  # noqa: N802
        return self._model.body_color

    @Property(float, notify=changed)
    def glossOpacity(self) -> float:  # noqa: N802
        return self._model.gloss_opacity

    @Property(str, notify=changed)
    def veilColor(self) -> str:  # noqa: N802
        return self._model.veil_color

    @Property(float, notify=changed)
    def veilAlpha(self) -> float:  # noqa: N802
        return self._model.veil_alpha

    @Property(str, notify=changed)
    def bodyFill(self) -> str:  # noqa: N802
        return self._model.body_fill

    @Property(str, notify=changed)
    def bodyTop(self) -> str:  # noqa: N802
        return self._model.body_top

    def set_noise_canvas(self, width: float, height: float, dpr: float) -> None:
        """Remember the window size; the noise texture must match it in physical pixels."""
        self._noise_canvas = (width, height, dpr)

    def set_island_view(self, view: str, edge_look: str, noise: str) -> None:
        """Apply the view; the noise tile is rebuilt only for the matte view."""
        self._model.set_view(view, edge_look)
        level = noise_level_or_none(noise) if view == "matte" else None
        folder = ROOT / "data"
        if level is None:
            self._noise_url = ""
        else:
            width, height, dpr = self._noise_canvas
            w, h = tile_size(width, height, dpr)
            self._noise_count += 1
            # a new name every time, so Qt never serves the old picture from its cache
            path = folder / f"island_noise_{self._noise_count}.png"
            folder.mkdir(parents=True, exist_ok=True)
            path.write_bytes(make_noise_png(w, h, level=level))
            self._noise_url = QUrl.fromLocalFile(str(path)).toString()
        for old in folder.glob("island_noise*.png"):
            if self._noise_url and old.name == Path(self._noise_url).name:
                continue
            try:
                old.unlink()
            except OSError:
                pass

    @Property(str, notify=changed)
    def noiseSource(self) -> str:  # noqa: N802
        return self._noise_url

    @Property(bool, notify=changed)
    def noiseOn(self) -> bool:  # noqa: N802
        return bool(self._noise_url)

    @Property(str, notify=changed)
    def bodyBottom(self) -> str:  # noqa: N802
        return self._model.body_bottom

    @Property(str, notify=changed)
    def rimColor(self) -> str:  # noqa: N802
        return self._model.rim_color

    @Property(str, notify=changed)
    def textColor(self) -> str:  # noqa: N802
        return self._model.text_color

    @Property(str, notify=changed)
    def lineColor(self) -> str:  # noqa: N802
        m = self._model
        ind_blend = m.indicator.blend
        if ind_blend > 0.0:
            base = QColor(m.text_color)
            accent = QColor(m.indicator.accent_for(m.dot_color))
            r = round(base.red() + (accent.red() - base.red()) * ind_blend)
            g = round(base.green() + (accent.green() - base.green()) * ind_blend)
            b = round(base.blue() + (accent.blue() - base.blue()) * ind_blend)
            a0 = 70 + 25 * m.gloss_opacity
            a = round(a0 + (215 - a0) * ind_blend)
            return QColor(r, g, b, a).name(QColor.NameFormat.HexArgb)
        color = QColor(m.text_color)
        color.setAlpha(round(70 + 25 * m.gloss_opacity))
        return color.name(QColor.NameFormat.HexArgb)


class _Commands(QObject):
    state = Signal(str)
    theme = Signal(str)
    accent = Signal(str)
    look = Signal(str)
    edge = Signal(str)
    eye_music = Signal(str)
    eye_bass = Signal(str)
    eye_sensitivity = Signal(int)
    edge_sensitivity = Signal(int)
    island_transparency = Signal(int)
    view = Signal(str, str, str)
    glass_mode = Signal(str)
    veil = Signal()
    mic_level = Signal(float)
    spectrum = Signal(object)
    lyric = Signal(int, str, str)
    indicator = Signal(str, str, bool)
    volume = Signal(int, bool)
    audio_silent = Signal(bool)
    notif = Signal(object)
    notif_style = Signal(str)
    lyric_mode = Signal(str)
    track = Signal(object)
    cover = Signal(str, str)
    expand = Signal(str, str)
    text = Signal(str)
    clear = Signal()
    reveal = Signal(str)
    reveal_more = Signal(str)
    chunk = Signal(int, int, float)
    done = Signal()
    quit_ = Signal()


def _report_hotkey(hotkey: str, ok: bool, code: int) -> None:
    """Tell the main program whether the hotkey could be registered (e.g. error 1409:
    another program already uses the combination)."""
    print(format_hotkey_result(ok, code, hotkey), flush=True)


def _decode(payload: str) -> str | None:
    if len(payload) > MAX_PAYLOAD:
        return None
    try:
        return base64.b64decode(payload).decode("utf-8")
    except (binascii.Error, UnicodeDecodeError):
        return None


def _read_stdin(commands: _Commands) -> None:
    """Reader thread: turns lines into signals; EOF means the parent is gone."""
    for line in sys.stdin:
        parts = line.strip().split(" ", 1)
        name = parts[0]
        arg = parts[1] if len(parts) == 2 else ""
        if name == "state" and arg:
            commands.state.emit(arg)
        elif name == "theme" and arg:
            commands.theme.emit(arg)
        elif name == "accent" and arg:
            commands.accent.emit(arg)
        elif name == "look" and arg:
            commands.look.emit(arg)
        elif name == "edge" and arg:
            commands.edge.emit(arg)
        elif name == "eyemusic" and arg:
            commands.eye_music.emit(arg)
        elif name == "eyebass" and arg:
            commands.eye_bass.emit(arg)
        elif name in ("eyesens", "edgesens") and arg:
            try:
                percent = parse_percent(int(arg))
            except ValueError:
                percent = None
            if percent is not None:
                signal_ = (
                    commands.eye_sensitivity
                    if name == "eyesens"
                    else commands.edge_sensitivity
                )
                signal_.emit(percent)
        elif name == "islandtr" and arg:
            try:
                percent = parse_percent(int(arg))
            except ValueError:
                percent = None
            if percent is not None:
                commands.island_transparency.emit(percent)
        elif name == "view" and arg:
            words = arg.split()
            if len(words) == 3:
                commands.view.emit(words[0], words[1], words[2])
        elif name == "glass" and arg:
            commands.glass_mode.emit(arg)
        elif name == "veil":
            commands.veil.emit()
        elif name == "eq" and arg:
            frame = parse_spectrum_line(arg)
            if frame is not None:
                commands.spectrum.emit(frame)
        elif name == "lyricmode" and arg:
            commands.lyric_mode.emit(arg)
        elif name == "expand" and arg:
            commands.expand.emit(*parse_expand_arg(arg))
        elif name == "track" and arg:
            track = parse_track_arg(arg)
            if track is not None:
                commands.track.emit(track)
        elif name == "cover" and arg:
            encoded, _, tag = arg.partition(" ")
            path = "" if encoded == "-" else _decode(encoded)
            if path is not None and len(tag) <= MAX_TAG_CHARS:
                commands.cover.emit(path, tag)
        elif name == "lyric" and arg:
            lyric = parse_lyric_line(arg)
            if lyric is not None:
                commands.lyric.emit(*lyric)
        elif name == "indicator" and arg:
            ind = parse_indicator_arg(arg)
            if ind is not None:
                commands.indicator.emit(*ind)
        elif name == "volume" and arg:
            vol = parse_volume_arg(arg)
            if vol is not None:
                commands.volume.emit(*vol)
        elif name == "silent" and arg in ("0", "1"):
            commands.audio_silent.emit(arg == "1")
        elif name == "notif" and arg:
            item = parse_notif_arg(arg)
            if item is not None:
                commands.notif.emit(item)
        elif name == "notifstyle" and arg:
            commands.notif_style.emit(arg)
        elif name == "level" and arg:
            try:
                level = float(arg)
            except ValueError:
                level = None
            if level is not None and math.isfinite(level):
                commands.mic_level.emit(min(max(level, 0.0), 1.0))
        elif name in ("text", "reveal", "reveal_more") and arg:
            text = _decode(arg)
            if text is not None:
                if name == "text":
                    commands.text.emit(text)
                elif name == "reveal":
                    commands.reveal.emit(text)
                else:
                    commands.reveal_more.emit(text)
        elif name == "clear":
            commands.clear.emit()
        elif name == "chunk" and arg:
            try:
                first, last, seconds = arg.split()
                commands.chunk.emit(int(first), int(last), float(seconds))
            except ValueError:
                pass
        elif name == "done":
            commands.done.emit()
        elif name == "quit":
            break
    commands.quit_.emit()


def _count_frames(view: QQuickView) -> QTimer | None:
    """With FRIDAY_ISLAND_FPS=1 the frames that really reached the screen are counted."""
    if os.environ.get("FRIDAY_ISLAND_FPS") != "1":
        return None
    frames = [0]
    view.frameSwapped.connect(lambda: frames.__setitem__(0, frames[0] + 1))

    def write() -> None:
        FPS_LOG.parent.mkdir(parents=True, exist_ok=True)
        with open(FPS_LOG, "a", encoding="utf-8") as f:
            f.write(f"island quick fps: {frames[0]}\n")
        frames[0] = 0

    timer = QTimer(view)
    timer.timeout.connect(write)
    timer.start(1000)
    return timer


def main() -> None:
    fmt = QSurfaceFormat()
    fmt.setAlphaBufferSize(8)
    fmt.setSamples(4)
    QSurfaceFormat.setDefaultFormat(fmt)
    app = QGuiApplication(sys.argv)

    font = QFont()
    font.setFamily(pick_family())
    font.setPixelSize(FONT_PX)
    backend = IslandBackend(font)

    view = QQuickView()
    view.setFlags(
        Qt.WindowType.FramelessWindowHint
        | Qt.WindowType.WindowStaysOnTopHint
        | Qt.WindowType.Tool
        | Qt.WindowType.WindowDoesNotAcceptFocus
        | Qt.WindowType.WindowTransparentForInput
    )
    view.setColor(QColor(0, 0, 0, 0))
    view.setResizeMode(QQuickView.ResizeMode.SizeRootObjectToView)
    view.rootContext().setContextProperty("backend", backend)
    view.setSource(QUrl.fromLocalFile(str(QML_PATH)))
    if view.status() == QQuickView.Status.Error:
        for err in view.errors():
            print("island QML error:", err.toString(), file=sys.stderr, flush=True)
        sys.exit(1)

    screen = app.primaryScreen().geometry()
    x = screen.x() + (screen.width() - WINDOW_W) // 2
    view.setGeometry(x, screen.y(), WINDOW_W, backend.window_height())
    backend.set_origin(x + WINDOW_W / 2, screen.y() + CAP_H / 2)
    backend.set_noise_canvas(
        WINDOW_W, backend.window_height(), app.primaryScreen().devicePixelRatio()
    )
    # An explicit arrow: the window catches the mouse over the open panel, and with no
    # cursor of its own Windows could show a stray one (a busy ring) there.
    view.setCursor(QCursor(Qt.CursorShape.ArrowCursor))
    view.show()
    backend.set_input_window(int(view.winId()))
    backdrop = IslandBackdrop(int(view.winId()), WINDOW_W)
    if backdrop.start():
        backend.set_backdrop_controller(backdrop)
    fps_timer = _count_frames(view)

    commands = _Commands()
    commands.state.connect(backend.set_state)
    commands.theme.connect(backend.set_theme)
    commands.accent.connect(backend.set_accent)
    commands.look.connect(backend.set_look)
    commands.edge.connect(backend.set_edge)
    commands.eye_music.connect(backend.set_eye_music)
    commands.eye_bass.connect(backend.set_eye_bass)
    commands.eye_sensitivity.connect(backend.set_eye_sensitivity)
    commands.edge_sensitivity.connect(backend.set_edge_sensitivity)
    commands.island_transparency.connect(backend.set_island_transparency)
    commands.view.connect(backend.set_island_view)
    commands.glass_mode.connect(backend.set_glass_mode)
    commands.veil.connect(backend.wallpaper_changing)
    commands.mic_level.connect(backend.set_mic_level)
    commands.spectrum.connect(backend.set_spectrum)
    commands.lyric.connect(backend.set_lyrics)
    commands.indicator.connect(backend.show_indicator)
    commands.volume.connect(backend.show_volume)
    commands.audio_silent.connect(backend.set_audio_silent)
    commands.notif.connect(backend.show_notification)
    commands.notif_style.connect(backend.set_notif_style)
    commands.track.connect(backend.set_track)
    commands.cover.connect(backend.set_cover)
    commands.lyric_mode.connect(backend.set_lyric_mode)
    commands.expand.connect(backend.set_island_expand)
    commands.text.connect(backend.show_text)
    commands.clear.connect(backend.clear_text)
    commands.reveal.connect(backend.start_reveal)
    commands.reveal_more.connect(backend.update_reveal_text)
    commands.chunk.connect(backend.reveal_chunk)
    commands.done.connect(backend.finish_reveal)
    commands.quit_.connect(app.quit)
    threading.Thread(target=_read_stdin, args=(commands,), daemon=True).start()

    signal.signal(signal.SIGINT, lambda *_: app.quit())
    keepalive = QTimer()  # lets Python see Ctrl+C while Qt is running
    keepalive.timeout.connect(lambda: None)
    keepalive.start(200)

    print("ready", flush=True)
    app.exec()
    backend.close_hotkey()
    del view
    backdrop.close()
    del backend
    del fps_timer


if __name__ == "__main__":
    main()
