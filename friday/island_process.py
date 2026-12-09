"""Runs the Qt island as a child process and sends it the state (same interface as Island)."""

from __future__ import annotations

import logging
import math
import subprocess
import sys
import threading
import base64
from collections.abc import Callable
from typing import Any
from friday.island_buttons import parse_button_line
from friday.island_seek import parse_seek_line
from friday.island_edges import format_spectrum_line
from friday.music_spectrum import SpectrumFrame
from friday.island_expand import (
    describe_hotkey_error,
    format_expand_arg,
    parse_hotkey_result,
)
from friday.island_indicator import format_indicator_arg
from friday.island_volume import format_volume_arg
from friday.island_notif import (
    NotifItem,
    format_notif_arg,
    parse_notif_action_line,
    style_or_default,
)
from friday.island_track import TrackInfo, format_track_arg
from friday.transparency import parse_percent

log = logging.getLogger(__name__)

START_TIMEOUT = 15.0
STOP_TIMEOUT = 3.0


def _spawn() -> Any:
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    return subprocess.Popen(
        [sys.executable, "-m", "friday.island_quick"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        creationflags=flags,
    )


MAX_LYRIC_CHARS = 300


def _b64_or_dash(text: str) -> str:
    """Base64 of the text, "-" for an empty one (the base64 alphabet has no dash)."""
    if not text:
        return "-"
    return base64.b64encode(text[:MAX_LYRIC_CHARS].encode("utf-8")).decode("ascii")


class IslandProcess:
    def __init__(self, spawn: Callable[[], Any] = _spawn) -> None:
        self._spawn = spawn
        self._proc: Any = None
        self._running = False
        self._ready_seen = False
        self._reader_done = threading.Event()
        self._lock = threading.Lock()
        self._on_button: Callable[[str], None] | None = None
        self._on_seek: Callable[[float], None] | None = None
        self._on_notif: Callable[[str, int], None] | None = None

    @property
    def is_running(self) -> bool:
        return self._running

    def set_button_handler(self, handler: Callable[[str], None] | None) -> None:
        """Who gets the player buttons pressed on the island. The handler runs on the
        reader thread and must return at once."""
        self._on_button = handler

    def set_seek_handler(self, handler: Callable[[float], None] | None) -> None:
        """Who gets a click on the progress bar (seconds). Runs on the reader thread and
        must return at once."""
        self._on_seek = handler

    def set_notif_handler(self, handler: Callable[[str, int], None] | None) -> None:
        """Who gets notification open/dismiss clicks. Runs on the reader thread."""
        self._on_notif = handler

    def start(self) -> bool:
        """Start the island process. Returns False if it did not come up."""
        if self._running:
            return True
        try:
            proc = self._spawn()
        except OSError:
            log.exception("island: could not start the process")
            return False
        self._proc = proc
        self._ready_seen = False
        self._reader_done.clear()
        threading.Thread(
            target=self._read, args=(proc,), name="island-reader", daemon=True
        ).start()
        self._reader_done.wait(START_TIMEOUT)
        if not self._ready_seen or proc.poll() is not None:
            log.warning("island: the process did not report ready")
            self._kill(proc)
            self._proc = None
            return False
        self._running = True
        return True

    def set_state(self, state: str) -> None:
        """Show the colour of a state. Ignored when the island is not running."""
        self._send_word("state", state)

    def set_theme(self, theme: str) -> None:
        """Switch the colour theme. Ignored when the island is not running."""
        self._send_word("theme", theme)

    def set_accent(self, accent: str) -> None:
        """Send the Windows accent ('#rrggbb'). Ignored when the island is not running."""
        self._send_word("accent", accent)

    def set_look(self, look: str) -> None:
        """Switch the look of the icon (dot, eyes, equalizer). Ignored when not running."""
        self._send_word("look", look)

    def set_edge(self, edge: str) -> None:
        """Switch the bottom-edge mode (wave, smooth, bars, pulse). Ignored when not running."""
        self._send_word("edge", edge)

    def set_eye_music(self, mode: str) -> None:
        """Switch music-driven eye groove ('off' or 'on'). Ignored when not running."""
        self._send_word("eyemusic", mode)

    def set_eye_bass(self, mode: str) -> None:
        """Switch bass effect for the island eyes. Ignored when not running."""
        self._send_word("eyebass", mode)

    def set_eye_sensitivity(self, percent: int) -> None:
        """Send eye dance sensitivity 0..100%. Ignored when invalid or not running."""
        self._send_percent("eyesens", percent)

    def set_edge_sensitivity(self, percent: int) -> None:
        """Send music-edge sensitivity 0..100%. Ignored when invalid or not running."""
        self._send_percent("edgesens", percent)

    def set_island_transparency(self, percent: int) -> None:
        """Send island transparency 0..100%. Ignored when invalid or not running."""
        self._send_percent("islandtr", percent)

    def set_island_view(self, view: str, edge_look: str, noise: str) -> None:
        """Send the island view, edge look and noise level. Ignored when invalid or not running."""
        for word in (view, edge_look, noise):
            if not isinstance(word, str) or not word or any(c.isspace() for c in word):
                return
        self._send(f"view {view} {edge_look} {noise}\n")

    def set_glass_mode(self, mode: str) -> None:
        """Send the glass blur mode ('acrylic', 'mica', 'gloss'). Ignored when not running."""
        self._send_word("glass", mode)

    def wallpaper_changing(self) -> None:
        """Cover the blurred island before a Windows blur snap on wallpaper change."""
        self._send("veil\n")

    def set_mic_level(self, level: float) -> None:
        """Send normalized microphone loudness 0..1 to the island."""
        if isinstance(level, bool) or not isinstance(level, (int, float)):
            return
        if not math.isfinite(level):
            return
        clamped = min(max(float(level), 0.0), 1.0)
        self._send(f"level {clamped:.3f}\n")

    def set_spectrum(self, frame: SpectrumFrame) -> None:
        """Send the current music spectrum frame to the island."""
        line = format_spectrum_line(frame)
        if line is not None:
            self._send(f"{line}\n")

    def show_text(self, text: str) -> None:
        """Show the answer text (sent as base64, never logged). Ignored when not running."""
        if not isinstance(text, str) or not text.strip():
            return
        payload = base64.b64encode(text.encode("utf-8")).decode("ascii")
        self._send(f"text {payload}\n")

    def clear_text(self) -> None:
        """Hide the answer text. Ignored when not running."""
        self._send("clear\n")

    def update_reveal_text(self, text: str) -> None:
        """Extend the text being revealed while streaming. Ignored when not running."""
        if not isinstance(text, str) or not text.strip():
            return
        payload = base64.b64encode(text.encode("utf-8")).decode("ascii")
        self._send(f"reveal_more {payload}\n")

    def start_reveal(self, text: str) -> None:
        """Show the answer text to be revealed in step with her voice (base64, never logged)."""
        if not isinstance(text, str) or not text.strip():
            return
        payload = base64.b64encode(text.encode("utf-8")).decode("ascii")
        self._send(f"reveal {payload}\n")

    def reveal_chunk(self, start: int, end: int, seconds: float) -> None:
        """Tell the island that the piece text[start:end] starts to sound and lasts `seconds`."""
        if not isinstance(start, int) or not isinstance(end, int):
            return
        if start < 0 or end < start:
            return
        if not isinstance(seconds, (int, float)) or not math.isfinite(seconds):
            return
        if seconds < 0:
            return
        self._send(f"chunk {start} {end} {seconds:.3f}\n")

    def finish_reveal(self) -> None:
        """The speech is over: show the whole text at once. Ignored when not running."""
        self._send("done\n")

    def set_lyrics(self, index: int, current: str, next_line: str) -> None:
        """Send the lyric line and the next one (base64, never logged). Ignored when invalid."""
        if isinstance(index, bool) or not isinstance(index, int):
            return
        if not isinstance(current, str) or not isinstance(next_line, str):
            return
        self._send(f"lyric {index} {_b64_or_dash(current)} {_b64_or_dash(next_line)}\n")

    def set_track(self, track: TrackInfo) -> None:
        """Send the current track for the panel (base64, never logged). Ignored when not running."""
        self._send(f"track {format_track_arg(track)}\n")

    def set_cover(self, path: str, tag: str = "") -> None:
        """The panel cover file (\"\" = no cover). The island opens only its own cache folder.
        Ignored when not running."""
        if not isinstance(path, str):
            return
        encoded = base64.b64encode(path.encode("utf-8")).decode("ascii") if path else "-"
        self._send(f"cover {encoded} {tag}\n" if tag else f"cover {encoded}\n")

    def set_lyric_mode(self, mode: str) -> None:
        """Lyrics view: 'off', 'one' or 'two'. Ignored when not running."""
        self._send_word("lyricmode", mode)

    def set_island_expand(self, mode: str, hotkey: str) -> None:
        """How the panel opens ('off', 'hover', 'keys', 'both') and the hotkey text ("" =
        none). Ignored when not running."""
        self._send(f"expand {format_expand_arg(mode, hotkey)}\n")

    def show_indicator(self, kind: str, label: str, active: bool) -> None:
        """Show a brief layout or Caps Lock indicator on the island."""
        arg = format_indicator_arg(kind, label, active)
        self._send(f"indicator {arg}\n")

    def show_volume(self, percent: int, muted: bool) -> None:
        """Show a brief volume bar indicator on the island."""
        arg = format_volume_arg(percent, muted)
        self._send(f"volume {arg}\n")

    def set_audio_silent(self, silent: bool) -> None:
        """Tell the island whether system audio is at 0% or muted."""
        self._send(f"silent {1 if silent else 0}\n")

    def show_notification(
        self, notif_id: int, app_name: str, title: str, body: str, icon_path: str = ""
    ) -> None:
        """Enqueue a Windows notification on the island (encoded, never logged)."""
        arg = format_notif_arg(NotifItem(notif_id, app_name, title, body, icon_path))
        self._send(f"notif {arg}\n")

    def set_notif_style(self, style: str) -> None:
        """Switch the notification card layout ('card' or 'compact')."""
        self._send_word("notifstyle", style_or_default(style))

    def _send_percent(self, command: str, percent: object) -> None:
        value = parse_percent(percent)
        if value is not None:
            self._send(f"{command} {value}\n")

    def _send_word(self, command: str, value: str) -> None:
        if not isinstance(value, str) or not value or any(c.isspace() for c in value):
            return
        self._send(f"{command} {value}\n")

    def stop(self) -> None:
        """Close the island. Safe to call twice or without start()."""
        proc, self._proc = self._proc, None
        self._running = False
        if proc is None:
            return
        try:
            proc.stdin.write("quit\n")
            proc.stdin.flush()
        except (OSError, ValueError):
            pass
        try:
            proc.stdin.close()
        except (OSError, ValueError):
            pass
        try:
            proc.wait(STOP_TIMEOUT)
        except subprocess.TimeoutExpired:
            self._kill(proc)

    def _send(self, line: str) -> None:
        with self._lock:
            proc = self._proc
            if not self._running or proc is None:
                return
            try:
                proc.stdin.write(line)
                proc.stdin.flush()
            except (OSError, ValueError):
                log.warning("island: the process is gone")
                self._running = False

    def _read(self, proc: Any) -> None:
        """Reads the child's output; "ready" ends the wait in start(), EOF ends it too."""
        try:
            for line in proc.stdout:
                text = line.strip()
                if text == "ready" and not self._ready_seen:
                    self._ready_seen = True
                    self._reader_done.set()
                elif (button := parse_button_line(text)) is not None:
                    self._press(button)
                elif (seconds := parse_seek_line(text)) is not None:
                    self._seek(seconds)
                elif (notif_act := parse_notif_action_line(text)) is not None:
                    self._notif_action(*notif_act)
                else:
                    self._log_hotkey_result(text)
        except (OSError, ValueError):
            pass
        finally:
            self._reader_done.set()

    def _press(self, button: str) -> None:
        handler = self._on_button
        if handler is None:
            return
        try:
            handler(button)
        except Exception:  # the reader thread must survive
            log.exception("island: the button handler failed")

    def _seek(self, seconds: float) -> None:
        handler = self._on_seek
        if handler is None:
            return
        try:
            handler(seconds)
        except Exception:  # the reader thread must survive
            log.exception("island: the seek handler failed")

    def _notif_action(self, action: str, notif_id: int) -> None:
        handler = self._on_notif
        if handler is None:
            return
        try:
            handler(action, notif_id)
        except Exception:  # the reader thread must survive
            log.exception("island: the notification handler failed")

    @staticmethod
    def _log_hotkey_result(line: str) -> None:
        result = parse_hotkey_result(line)
        if result is None:
            return
        ok, code, hotkey = result
        if ok:
            log.info("island: hotkey %s registered", hotkey)
        else:
            log.warning(
                "island: hotkey %s was not registered: %s",
                hotkey,
                describe_hotkey_error(code),
            )

    @staticmethod
    def _kill(proc: Any) -> None:
        try:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(2.0)
                except subprocess.TimeoutExpired:
                    proc.kill()
        except OSError:
            log.debug("island: kill failed", exc_info=True)
