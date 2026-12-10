"""Whitelist parser for safe Windows desktop voice commands.

Strictly matches explicit Russian (and basic English) command phrases so free
conversation, questions and past-tense observations are never hijacked.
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
    {"пятница", "пожалуйста", "давай", "ну", "мне", "сейчас", "быстро", "чуть", "чуточку", "немного", "немножко", "слегка"}
)
_QUESTION_WORDS = frozenset(
    {
        "почему", "зачем", "отчего", "когда", "где", "куда", "откуда",
        "кто", "что", "какой", "какая", "какое", "какие", "сколько",
        "ли", "разве", "неужели",
    }
)
_SHORT_PHRASE_WORDS = 2

_VOLUME = ("громк", "звук", "звука", "звуком", "звучани", "volume")
_IMPLICIT_VOLUME = frozenset({"громче", "погромче", "тише", "потише"})
_UP_WORDS = frozenset(
    {
        "увеличь", "увеличу", "увеличить", "прибавь", "прибавлю", "прибавить", "прибавляй",
        "добавь", "добавлю", "добавить", "повысь", "повышу", "повысить",
        "подними", "подниму", "поднять", "усиль", "усилю", "усилить",
        "выше", "громче", "погромче",
    }
)
_DOWN_WORDS = frozenset(
    {
        "уменьши", "уменьшу", "уменьшить", "убавь", "убавлю", "убавить", "убавляй",
        "понизь", "понижу", "понизить", "опусти", "опущу", "опустить",
        "сбавь", "сбавлю", "сбавить", "приглуши", "приглушу", "приглушить",
        "ниже", "тише", "потише",
    }
)
_SET_VERBS = frozenset(
    {
        "поставь", "поставлю", "поставить", "сделай", "сделаю", "сделать",
        "установи", "установлю", "установить", "выстави", "выставлю", "выставить",
        "задай", "задам", "задать",
    }
)
_MUTE_WORDS = frozenset(
    {
        "выключи", "выключу", "выключить", "выключай", "выруби", "вырублю", "вырубить",
        "отключи", "отключу", "отключить", "отключай", "убери", "уберу", "убрать",
        "заглуши", "заглушу", "заглушить", "замьють", "замьючу", "замьютить", "mute",
    }
)
_UNMUTE_WORDS = frozenset(
    {"включи", "включу", "включить", "включай", "верни", "верну", "вернуть", "размьють", "размьючу", "размьютить", "unmute"}
)
_MAX_WORDS = frozenset({"максимум", "максимальную", "максимальный", "полную"})
_HALF_WORDS = frozenset({"половина", "половину"})
_MIN_WORDS = frozenset({"минимум", "минимальную", "минимальный"})
_NEGATIVE = frozenset({"минус", "-"})
_SETTINGS = ("настройк", "параметр")
_SETTINGS_EXCLUDED = (
    "музык", "яндекс", "пятниц", "браузер", "сайт", "игр",
    "дискорд", "телеграм", "приложен", "программ", "чат",
)
_OPEN_WORDS = frozenset({"открой", "открою", "открыть", "открывай", "покажи", "покажу", "показать", "запусти", "запущу", "запустить"})
_LOCK_WORDS = frozenset({"заблокируй", "заблокирую", "заблокировать", "блокируй", "блокирую", "блокировать"})
_PC = ("компьютер", "комп", "пк", "windows", "виндовс", "винду", "экран")
_MINIMIZE_WORDS = frozenset({"сверни", "сверну", "свернуть", "сворачивай", "спрячь", "спрячу", "спрятать", "убери", "уберу", "убрать"})
_MINIMIZE_BARE_VERBS = frozenset({"сверни", "сверну", "свернуть", "сворачивай"})
_WINDOW_WORDS = ("окн", "окон", "окошк")
_ALL_WORDS = frozenset({"все", "всё"})

_UNITS: dict[str, int] = {
    "ноль": 0, "нуль": 0,
    "один": 1, "одна": 1, "одну": 1,
    "два": 2, "две": 2,
    "три": 3, "четыре": 4, "пять": 5,
    "шесть": 6, "семь": 7, "восемь": 8, "девять": 9,
}
_TEENS: dict[str, int] = {
    "десять": 10, "одиннадцать": 11, "двенадцать": 12, "тринадцать": 13,
    "четырнадцать": 14, "пятнадцать": 15, "шестнадцать": 16,
    "семнадцать": 17, "восемнадцать": 18, "девятнадцать": 19,
}
_TENS: dict[str, int] = {
    "двадцать": 20, "тридцать": 30, "сорок": 40, "пятьдесят": 50,
    "шестьдесят": 60, "семьдесят": 70, "восемьдесят": 80, "девяносто": 90,
}
_OUT_OF_RANGE = frozenset(
    {"двести", "триста", "четыреста", "пятьсот", "шестьсот", "семьсот", "восемьсот", "девятьсот", "тысяча", "тысячи"}
)


def _words(text: str) -> list[str]:
    # Keep "-" as a token so "-10" can be rejected as a negative number.
    raw = re.findall(r"\w+|-", text.lower().replace("ё", "е"))
    return [word for word in raw if word not in _FILLERS]


def _has(words: list[str], stems: tuple[str, ...]) -> bool:
    return any(word.startswith(stem) for word in words for stem in stems)


def _has_any(words: list[str], vocab: frozenset[str]) -> bool:
    return any(word in vocab for word in words)


def _extract_number(words: list[str]) -> tuple[int, str | None] | None:
    """Return (0..100, preceding_word) or None if missing/negative/out-of-range."""
    for idx, word in enumerate(words):
        if word in _OUT_OF_RANGE:
            return None
        prev = words[idx - 1] if idx > 0 else None
        if prev in _NEGATIVE:
            return None
        if word.isdigit():
            val = int(word)
            return (val, prev) if 0 <= val <= 100 else None
        if word == "сто":
            if idx + 1 < len(words) and (
                words[idx + 1] in _UNITS or words[idx + 1] in _TEENS or words[idx + 1] in _TENS
            ):
                return None
            return (100, prev)
        if word in _TENS:
            val = _TENS[word]
            if idx + 1 < len(words) and words[idx + 1] in _UNITS and words[idx + 1] not in ("ноль", "нуль"):
                val += _UNITS[words[idx + 1]]
            return (val, prev)
        if word in _TEENS:
            return (_TEENS[word], prev)
        if word in _UNITS:
            return (_UNITS[word], prev)
    return None


def _mentions_volume(words: list[str], has_relative_num: bool) -> bool:
    if _has(words, _VOLUME):
        return True
    limit = 4 if has_relative_num else _SHORT_PHRASE_WORDS
    return len(words) <= limit and _has_any(words, _IMPLICIT_VOLUME)


def _is_volume_change(words: list[str]) -> WindowsCommandRequest | None:
    is_up = _has_any(words, _UP_WORDS)
    is_down = _has_any(words, _DOWN_WORDS)
    if not (is_up or is_down):
        return None
    num = _extract_number(words)
    has_rel_num = num is not None and num[1] == "на"
    if not _mentions_volume(words, has_rel_num):
        return None
    if num is not None and num[1] == "до":
        return WindowsCommandRequest(WindowsCommand.VOLUME_SET, percent=num[0])
    if num is not None and num[1] == "на":
        if num[0] <= 0:
            return None
        cmd = WindowsCommand.VOLUME_UP if is_up else WindowsCommand.VOLUME_DOWN
        return WindowsCommandRequest(cmd, percent=num[0])
    has_num_token = any(
        w.isdigit() or w in _UNITS or w in _TEENS or w in _TENS or w == "сто" or w in _OUT_OF_RANGE
        for w in words
    )
    if has_num_token:
        return None
    cmd = WindowsCommand.VOLUME_UP if is_up else WindowsCommand.VOLUME_DOWN
    return WindowsCommandRequest(cmd)


def _is_volume_set(words: list[str]) -> WindowsCommandRequest | None:
    if not _has(words, _VOLUME) or _has_any(words, _UP_WORDS) or _has_any(words, _DOWN_WORDS):
        return None
    num = _extract_number(words)
    if num is None:
        if len(words) <= 4:
            if _has_any(words, _MAX_WORDS):
                return WindowsCommandRequest(WindowsCommand.VOLUME_SET, percent=100)
            if _has_any(words, _HALF_WORDS):
                return WindowsCommandRequest(WindowsCommand.VOLUME_SET, percent=50)
            if _has_any(words, _MIN_WORDS):
                return WindowsCommandRequest(WindowsCommand.VOLUME_SET, percent=0)
        return None
    if not _has_any(words, _SET_VERBS) and len(words) > 4:
        return None
    return WindowsCommandRequest(WindowsCommand.VOLUME_SET, percent=num[0])


def _is_volume_mute(words: list[str]) -> WindowsCommandRequest | None:
    if words == ["без", "звука"]:
        return WindowsCommandRequest(WindowsCommand.VOLUME_MUTE)
    if not _has(words, _VOLUME):
        return None
    if _has_any(words, _UNMUTE_WORDS) and "без" not in words:
        return WindowsCommandRequest(WindowsCommand.VOLUME_UNMUTE)
    if _has_any(words, _MUTE_WORDS):
        return WindowsCommandRequest(WindowsCommand.VOLUME_MUTE)
    return None


def _is_minimize_all(words: list[str]) -> WindowsCommandRequest | None:
    if len(words) > 5 or not _has_any(words, _MINIMIZE_WORDS):
        return None
    if _has(words, _WINDOW_WORDS) and _has_any(words, _ALL_WORDS):
        return WindowsCommandRequest(WindowsCommand.MINIMIZE_ALL)
    if len(words) <= 2 and _has_any(words, _MINIMIZE_BARE_VERBS) and _has_any(words, _ALL_WORDS):
        return WindowsCommandRequest(WindowsCommand.MINIMIZE_ALL)
    return None


def _is_lock(words: list[str]) -> WindowsCommandRequest | None:
    if not _has_any(words, _LOCK_WORDS):
        return None
    if _has(words, _PC) or len(words) == 1:
        return WindowsCommandRequest(WindowsCommand.LOCK)
    return None


def _is_open_settings(words: list[str]) -> WindowsCommandRequest | None:
    if len(words) > 5 or _has(words, _SETTINGS_EXCLUDED):
        return None
    if _has_any(words, _OPEN_WORDS) and _has(words, _SETTINGS):
        return WindowsCommandRequest(WindowsCommand.OPEN_SETTINGS)
    return None


def parse_windows_command(text: str) -> WindowsCommandRequest | None:
    """Return a safe Windows command request, or None for non-commands."""
    if "?" in text:
        return None
    words = _words(text)
    if not words or _has_any(words, _QUESTION_WORDS):
        return None

    for matcher in (
        _is_volume_change,
        _is_volume_set,
        _is_volume_mute,
        _is_minimize_all,
        _is_lock,
        _is_open_settings,
    ):
        request = matcher(words)
        if request is not None:
            log.info("windows command %s from %r", request.command.name, text)
            return request
    return None
