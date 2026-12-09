"""Recognize safe Windows control commands in a transcribed phrase.

The parser is intentionally whitelist-only. It recognizes a small set of local
desktop commands and returns None for ordinary speech, app-launch requests and
ambiguous phrases.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from enum import Enum

log = logging.getLogger(__name__)

class WindowsCommand(Enum):
    VOLUME_UP = "volume_up"
    VOLUME_DOWN = "volume_down"
    VOLUME_SET = "volume_set"
    VOLUME_MUTE = "volume_mute"
    VOLUME_UNMUTE = "volume_unmute"
    MINIMIZE_ALL = "minimize_all"
    LOCK = "lock"
    OPEN_SETTINGS = "open_settings"

@dataclass(frozen=True)
class WindowsCommandRequest:
    command: WindowsCommand
    percent: int | None = None

_FILLERS = frozenset(
    {
        "пятница",
        "пожалуйста",
        "давай",
        "ну",
        "мне",
        "сейчас",
        "быстро",
    }
)

# Short phrases like "сделай громче" imply volume without naming it.
_SHORT_PHRASE_WORDS = 2

_VOLUME = (
    "громк",
    "звук",
    "звука",
    "звуком",
    "звучани",
    "volume",
)
_IMPLICIT_VOLUME = (
    "громче",
    "тише",
)
_UP = (
    "увелич",
    "прибав",
    "добав",
    "повы",
    "выше",
    "громче",
)
_DOWN = (
    "уменьш",
    "убав",
    "пони",
    "ниже",
    "тише",
)
_MUTE = (
    "выключ",
    "отключ",
    "убери",
    "заглуш",
    "замьют",
    "mute",
)
_UNMUTE = (
    "включ",
    "верни",
    "размьют",
    "unmute",
)
_NEGATIVE = (
    "минус",
    "-",
)
_SETTINGS = (
    "настройк",
    "параметр",
)
_OPEN = (
    "открой",
    "открыть",
    "покажи",
    "запусти",
)
_LOCK = (
    "заблок",
    "блокир",
)
_PC = (
    "компьютер",
    "комп",
    "пк",
    "windows",
    "виндовс",
    "винду",
    "экран",
)
_MINIMIZE = (
    "сверни",
    "свернуть",
    "спрячь",
    "убери",
)
_ALL = (
    "все",
    "всё",
    "окна",
    "окошки",
)

_NUMBER_WORDS: dict[str, int] = {
    "ноль": 0,
    "нуль": 0,
    "десять": 10,
    "двадцать": 20,
    "тридцать": 30,
    "сорок": 40,
    "пятьдесят": 50,
    "шестьдесят": 60,
    "семьдесят": 70,
    "восемьдесят": 80,
    "девяносто": 90,
    "сто": 100,
}

def _words(text: str) -> list[str]:
    # Keep "-" as a token so "-10" can be rejected as a negative number.
    raw = re.findall(r"\w+|-", text.lower().replace("ё", "е"))
    return [word for word in raw if word not in _FILLERS]

def _has(words: list[str], stems: tuple[str, ...]) -> bool:
    return any(word.startswith(stem) for word in words for stem in stems)

def _number(words: list[str]) -> int | None:
    for index, word in enumerate(words):
        is_digit = word.isdigit()
        is_word = word in _NUMBER_WORDS
        if not (is_digit or is_word):
            continue
        if index > 0 and words[index - 1] in _NEGATIVE:
            return None
        value = int(word) if is_digit else _NUMBER_WORDS[word]
        if 0 <= value <= 100:
            return value
        return None
    return None

def _mentions_volume(words: list[str]) -> bool:
    if _has(words, _VOLUME):
        return True
    return len(words) <= _SHORT_PHRASE_WORDS and _has(words, _IMPLICIT_VOLUME)

def _is_volume_set(words: list[str]) -> WindowsCommandRequest | None:
    if not _has(words, _VOLUME):
        return None
    percent = _number(words)
    if percent is None:
        return None
    return WindowsCommandRequest(WindowsCommand.VOLUME_SET, percent=percent)

def _is_volume_change(words: list[str]) -> WindowsCommandRequest | None:
    if not _mentions_volume(words):
        return None
    if _has(words, _UP):
        return WindowsCommandRequest(WindowsCommand.VOLUME_UP)
    if _has(words, _DOWN):
        return WindowsCommandRequest(WindowsCommand.VOLUME_DOWN)
    return None

def _is_volume_mute(words: list[str]) -> WindowsCommandRequest | None:
    if not _has(words, _VOLUME):
        return None
    if _has(words, _UNMUTE):
        return WindowsCommandRequest(WindowsCommand.VOLUME_UNMUTE)
    if _has(words, _MUTE):
        return WindowsCommandRequest(WindowsCommand.VOLUME_MUTE)
    return None

def _is_minimize_all(words: list[str]) -> WindowsCommandRequest | None:
    if _has(words, _MINIMIZE) and _has(words, _ALL):
        return WindowsCommandRequest(WindowsCommand.MINIMIZE_ALL)
    return None

def _is_lock(words: list[str]) -> WindowsCommandRequest | None:
    if _has(words, _LOCK) and (_has(words, _PC) or len(words) <= 3):
        return WindowsCommandRequest(WindowsCommand.LOCK)
    return None

def _is_open_settings(words: list[str]) -> WindowsCommandRequest | None:
    if _has(words, _OPEN) and _has(words, _SETTINGS):
        return WindowsCommandRequest(WindowsCommand.OPEN_SETTINGS)
    return None

def parse_windows_command(text: str) -> WindowsCommandRequest | None:
    """Return a safe Windows command request, or None for non-commands."""
    words = _words(text)
    if not words:
        return None

    for matcher in (
        _is_volume_set,
        _is_volume_mute,
        _is_volume_change,
        _is_minimize_all,
        _is_lock,
        _is_open_settings,
    ):
        request = matcher(words)
        if request is not None:
            log.info("windows command %s from %r", request.command.name, text)
            return request
    return None