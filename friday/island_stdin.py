"""Decode parent process commands without importing Qt at runtime."""
from __future__ import annotations

import base64
import binascii
import math
from collections.abc import Iterable
from typing import TYPE_CHECKING

from friday.island_edges import parse_spectrum_line
from friday.island_expand import parse_expand_arg
from friday.island_indicator import parse_indicator_arg
from friday.island_lyrics_wire import parse_lyric_line
from friday.island_notif import parse_notif_arg
from friday.island_track import parse_track_arg
from friday.island_volume import parse_volume_arg
from friday.track_swap import MAX_TAG_CHARS
from friday.transparency import parse_percent

if TYPE_CHECKING:
    from friday.island_quick import _Commands

MAX_PAYLOAD = 8000  # base64 characters accepted per text command


def _decode(payload: str) -> str | None:
    if len(payload) > MAX_PAYLOAD:
        return None
    try:
        return base64.b64decode(payload).decode("utf-8")
    except (binascii.Error, UnicodeDecodeError):
        return None


def read_commands(commands: _Commands, lines: Iterable[str]) -> None:
    """Reader thread: turns lines into signals; EOF means the parent is gone."""
    for line in lines:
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
