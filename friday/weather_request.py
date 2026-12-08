"""Parse Russian voice phrases for weather queries and daily summary."""

from __future__ import annotations

import re
from dataclasses import dataclass

_SPACE_RE = re.compile(r"\s+")
_PUNCT_RE = re.compile(r'[?!.,:;"«»()]+')

_BLOCKED_PREFIXES = (
    "включи ",
    "поставь ",
    "запусти ",
    "запомни",
    "забудь",
    "что на экране",
    "посмотри на экран",
)

_TIME_WORDS = frozenset(
    {
        "сейчас",
        "сегодня",
        "завтра",
        "утром",
        "днем",
        "вечером",
        "ночью",
        "улице",
        "городе",
        "городах",
        "моих городах",
        "этом городе",
        "доме",
        "мире",
    }
)

_SUMMARY_PHRASES = (
    "сводка дня",
    "сводка на сегодня",
    "утренняя сводка",
    "сводку дня",
    "сводку на сегодня",
    "что на сегодня по погоде",
)

_MORNING_RE = re.compile(r"^доброе утро(?:\s+пятница)?$")
_SUMMARY_EXACT_RE = re.compile(r"^сводка(?:\s+пятница)?$")
_PRECIP_WORDS = ("дожд", "ливн", "снег", "снегопад", "осадк", "зонт")
_WEATHER_WORDS = (
    "погод",
    "градус",
    "температур",
    "на улице",
    "за окном",
    "прогноз",
    "холодно",
    "тепло",
    "жарко",
)
_CITY_IN_RE = re.compile(r"\b(?:в|во)\s+([а-яёa-z][а-яёa-z\s-]{1,40})", re.IGNORECASE)
_TRAILING_NOISE = {
    "сейчас",
    "сегодня",
    "завтра",
    "на",
    "завтрашний",
    "день",
    "утром",
    "днем",
    "вечером",
    "ночью",
    "будет",
    "ли",
    "погода",
    "погоду",
    "градусов",
    "тепло",
    "холодно",
    "дождь",
    "снег",
    "осадки",
    "пятница",
}


@dataclass(frozen=True)
class WeatherQuery:
    kind: str  # "weather" | "summary"
    horizon: str  # "now" | "tomorrow" | "precip" | "precip_tomorrow"
    city: str | None = None
    explicit_morning: bool = False


def _normalize(text: str) -> str:
    clean = _PUNCT_RE.sub(" ", (text or "").lower().replace("ё", "е"))
    return _SPACE_RE.sub(" ", clean).strip()


def _extract_city(raw_clean: str) -> str | None:
    for match in _CITY_IN_RE.finditer(raw_clean):
        words = match.group(1).split()
        kept: list[str] = []
        for word in words:
            if word in _TRAILING_NOISE:
                break
            kept.append(word)
        candidate = " ".join(kept).strip(" -")
        if not candidate or candidate in _TIME_WORDS:
            continue
        return candidate.title()
    return None


def parse_weather_request(text: str) -> WeatherQuery | None:
    """Return a structured `WeatherQuery`, or None if the phrase is unrelated."""
    norm = _normalize(text)
    if not norm:
        return None
    if any(norm.startswith(prefix) for prefix in _BLOCKED_PREFIXES):
        return None
    if _MORNING_RE.match(norm):
        return WeatherQuery("summary", "now", None, explicit_morning=True)
    if _SUMMARY_EXACT_RE.match(norm) or any(phrase in norm for phrase in _SUMMARY_PHRASES):
        return WeatherQuery("summary", "now", None, explicit_morning=False)

    has_precip = any(stem in norm for stem in _PRECIP_WORDS)
    has_weather = any(stem in norm for stem in _WEATHER_WORDS)
    if not (has_precip or has_weather):
        return None

    is_tomorrow = "завтра" in norm
    if has_precip and "погод" not in norm and "градус" not in norm:
        horizon = "precip_tomorrow" if is_tomorrow else "precip"
    else:
        horizon = "tomorrow" if is_tomorrow else "now"

    city = _extract_city(norm)
    return WeatherQuery("weather", horizon, city)
