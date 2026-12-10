"""Whitelist parser for local voice commands launching apps, websites and scenes."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from enum import Enum

from friday.launcher_catalog import LauncherCatalog

log = logging.getLogger(__name__)


class LauncherCommandKind(Enum):
    OPEN_TARGET = "open_target"
    RUN_SCENE = "run_scene"


@dataclass(frozen=True)
class LauncherCommandRequest:
    kind: LauncherCommandKind
    key: str
    label: str


_FILLERS = frozenset(
    {"пятница", "пожалуйста", "давай", "ну", "мне", "сейчас", "быстро", "плиз", "ка"}
)

_QUESTION_WORDS = frozenset(
    {
        "почему", "зачем", "отчего", "когда", "где", "куда", "откуда",
        "кто", "что", "какой", "какая", "какое", "какие", "сколько",
        "ли", "разве", "неужели", "как",
    }
)

_VETO_WORDS = frozenset(
    {
        "не", "нет", "ни", "было", "была", "были", "был", "будет",
        "если", "можно", "можешь", "умеешь", "надо", "нужно", "хочу",
        "открыл", "открыла", "открыли", "открывал", "открывала",
        "запустил", "запустила", "запустили", "запускал", "запускала",
        "включил", "включила", "включили", "включал", "включала",
    }
)

_BLOCKED_STEMS = (
    "музык", "музик", "мьюзик", "песн", "трек", "композиц", "волн",
    "настройк", "параметр",
)

_TARGET_VERBS = frozenset(
    {
        "открой", "откройте", "открою", "открыть", "открывай",
        "откой", "откойка",
        "запусти", "запустите", "запущу", "запустить", "запускай",
        "включи", "включите", "включу", "включить", "включай",
        "покажи", "покажите", "покажу", "показать",
    }
)

_SCENE_VERBS = _TARGET_VERBS | frozenset(
    {"активируй", "активируйте", "активировать", "поставь", "поставьте", "поставить"}
)

_PLAY_AMBIGUOUS_VERBS = frozenset({"включи", "включите", "включу", "включить", "включай"})

_CATEGORY_NOUNS = frozenset(
    {"программу", "программа", "приложение", "сайт", "страницу", "игру", "сцену"}
)

_BROWSER_SUFFIXES: tuple[tuple[str, ...], ...] = (
    ("в", "яндекс", "браузере"),
    ("в", "яндекс", "браузер"),
    ("на", "яндекс", "браузере"),
    ("на", "яндекс", "браузер"),
    ("через", "яндекс", "браузер"),
    ("в", "яндексе"),
    ("на", "яндексе"),
    ("на", "яндекс"),
    ("через", "яндекс"),
    ("в", "браузере"),
    ("через", "браузер"),
)


def _tokenize(text: str) -> list[str]:
    raw = re.findall(r"\w+", text.lower().replace("ё", "е"))
    return [w for w in raw if w not in _FILLERS]


def _has_blocked_stem(words: list[str]) -> bool:
    return any(word.startswith(stem) for word in words for stem in _BLOCKED_STEMS)


def _strip_browser_suffix(words: list[str]) -> list[str]:
    for suffix in _BROWSER_SUFFIXES:
        n = len(suffix)
        if len(words) > n and tuple(words[-n:]) == suffix:
            return words[:-n]
    return words


def _resolve_target_tokens(tokens: list[str], catalog: LauncherCatalog):
    phrase = " ".join(tokens)
    target = catalog.resolve_target(phrase)
    if target is not None:
        return target
    if len(tokens) == 1:
        word = tokens[0]
        if word.endswith("у"):
            return catalog.resolve_target(word[:-1] + "а")
        if word.endswith("ю"):
            return catalog.resolve_target(word[:-1] + "я")
    return None


_SCENE_PREFIX_NOUNS = frozenset({"сцена", "сцену", "режим"})


def parse_launcher_command(
    text: str,
    catalog: LauncherCatalog,
) -> LauncherCommandRequest | None:
    """Return a safe launcher request for explicit commands, else None."""
    if not text or "?" in text:
        return None
    words = _tokenize(text)
    if not words or len(words) > 8:
        return None
    if any(w in _QUESTION_WORDS or w in _VETO_WORDS for w in words):
        return None
    if _has_blocked_stem(words):
        return None

    full_phrase = " ".join(words)
    if len(words) <= 6:
        custom_scene = catalog.resolve_scene(full_phrase)
        if custom_scene is not None and custom_scene.key.startswith("custom_scene:"):
            req = LauncherCommandRequest(
                LauncherCommandKind.RUN_SCENE, custom_scene.key, custom_scene.label
            )
            log.info("launcher command custom_scene=%s from %r", custom_scene.key, text)
            return req

    if len(words) >= 2 and words[0] in _SCENE_PREFIX_NOUNS:
        prefixed_scene = catalog.resolve_scene(full_phrase) or catalog.resolve_scene(
            " ".join(words[1:])
        )
        if prefixed_scene is not None:
            req = LauncherCommandRequest(
                LauncherCommandKind.RUN_SCENE, prefixed_scene.key, prefixed_scene.label
            )
            log.info("launcher command scene=%s from %r", prefixed_scene.key, text)
            return req

    if len(words) < 2:
        return None
    verb = words[0]
    if verb not in _SCENE_VERBS:
        return None

    rest = words[1:]
    if len(rest) >= 2 and rest[0] in _CATEGORY_NOUNS:
        rest = rest[1:]
    rest = _strip_browser_suffix(rest)
    if not rest:
        return None

    phrase = " ".join(rest)
    scene = catalog.resolve_scene(phrase)
    if scene is not None:
        req = LauncherCommandRequest(LauncherCommandKind.RUN_SCENE, scene.key, scene.label)
        log.info("launcher command scene=%s from %r", scene.key, text)
        return req

    if verb not in _TARGET_VERBS:
        return None
    if verb in _PLAY_AMBIGUOUS_VERBS and phrase == "яндекс":
        return None

    target = _resolve_target_tokens(rest, catalog)
    if target is not None:
        req = LauncherCommandRequest(LauncherCommandKind.OPEN_TARGET, target.key, target.label)
        log.info("launcher command target=%s from %r", target.key, text)
        return req
    return None

