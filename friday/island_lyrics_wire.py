"""Parsing of the "lyric" stdin line of the island process (pure logic, no Qt).

Format: "<index> <current> <next>", texts in base64, "-" for an empty one.
The texts are never logged.
"""

from __future__ import annotations

import base64
import binascii

MAX_LYRIC_PAYLOAD = 2000  # base64 characters accepted per lyric line


def _decode_or_none(payload: str) -> str | None:
    if payload == "-":
        return ""
    if len(payload) > MAX_LYRIC_PAYLOAD:
        return None
    try:
        return base64.b64decode(payload, validate=True).decode("utf-8")
    except (binascii.Error, ValueError):
        return None


def parse_lyric_line(arg: str) -> tuple[int, str, str] | None:
    """(index, current, next) from the arguments of the line, None when invalid."""
    parts = arg.split()
    if len(parts) != 3:
        return None
    try:
        index = int(parts[0])
    except ValueError:
        return None
    current = _decode_or_none(parts[1])
    next_line = _decode_or_none(parts[2])
    if current is None or next_line is None:
        return None
    return index, current, next_line
