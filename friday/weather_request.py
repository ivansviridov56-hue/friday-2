"""Parse Russian voice phrases for weather queries, horizons, follow-ups and summary."""
from __future__ import annotations

import re
from dataclasses import dataclass

from friday.weather_morph import title_city
from friday.weather_request_rules import (
    COMMAND_BLOCKED_PREFIXES,
    COMMAND_VERBS,
    FEEL_WORDS,
    FORECAST_STEM,
    MAX_FORECAST_DAYS,
    NON_CITY_WORDS,
    PLACE_TIME_STEMS,
    PRECIP_STEMS,
    QUESTION_FRAMES,
    RUS_NUM_WORDS,
    STRONG_WEATHER_STEMS,
    SUMMARY_PHRASES,
    TEMP_STEMS,
    TRAILING_NOISE,
    VETO_CATEGORIES,
)

_SPACE_RE = re.compile(r"\s+")
_PUNCT_RE = re.compile(r'[?!.,:;"«»()]+')
_MORNING_RE = re.compile(r"^доброе утро(?:\s+пятница)?$")
_SUMMARY_EXACT_RE = re.compile(r"^сводка(?:\s+пятница)?$")
_CITY_IN_RE = re.compile(r"\b(?:в|во)\s+([а-яёa-z][а-яёa-z\s-]{1,40})", re.IGNORECASE)
_IN_DAYS_RE = re.compile(
    r"\bчерез\s+(\d+|один|одного|одну|два|две|пару|пара|три|четыре|пять|шесть|"
    r"семь|восемь|девять|десять|одиннадцать|двенадцать|тринадцать|четырнадцать|"
    r"пятнадцать|двадцать|тридцать)\s+(?:день|дня|дней)\b"
)
_FOR_DAYS_RE = re.compile(r"\bна\s+(\d+|три|четыре|пять|шесть|семь|восемь|девять|десять)\s+(?:день|дня|дней)\b")
_WEEK_RE = re.compile(r"\b(?:на|через)\s+(?:всю\s+)?недел[юеи]\b")
_MONTH_RE = re.compile(r"\b(?:на|через)\s+месяц\b")
_WEEKEND_RE = re.compile(r"\b(?:на|в)\s+(?:эти\s+|ближайшие\s+)?выходн\w*\b")
_FOLLOWUP_CITY_RE = re.compile(
    r"^(?:а\s+|и\s+|ну\s+)?(?:как\s+|что\s+(?:по|там)\s+)?(?:в|во)\s+([а-яёa-z][а-яёa-z\s-]{1,35})$"
)
_FOLLOWUP_HORIZON_RE = re.compile(
    r"^(?:а\s+|и\s+|ну\s+)?(?:как\s+|что\s+)?(?:там\s+)?"
    r"(сегодня|сейчас|завтра|послезавтра|на выходных|в выходные|на неделю|"
    r"через\s+\S+\s+(?:день|дня|дней)|дождь(?:\s+будет)?|снег(?:\s+будет)?|осадки(?:\s+будут)?|там(?:\s+как)?)$"
)


@dataclass(frozen=True)
class WeatherQuery:
    kind: str  # "weather" | "summary"
    horizon: str  # "now"|"today"|"tomorrow"|"day_after"|"in_days"|"weekend"|"week"|"precip*"
    city: str | None = None
    explicit_morning: bool = False
    day_offset: int | None = None
    is_followup: bool = False


@dataclass(frozen=True)
class WeatherFollowup:
    city: str | None = None
    horizon: str | None = None
    day_offset: int | None = None
    keep_city: bool = False


def _normalize(text: str) -> str:
    clean = _PUNCT_RE.sub(" ", (text or "").lower().replace("ё", "е"))
    return _SPACE_RE.sub(" ", clean).strip()


def _has_veto(norm: str) -> bool:
    for stems in VETO_CATEGORIES.values():
        if any(stem in norm for stem in stems):
            return True
    return False


def _has_query_frame(norm: str, words: list[str]) -> bool:
    if any(frame in norm for frame in QUESTION_FRAMES):
        return True
    if any(w.startswith(COMMAND_VERBS) for w in words):
        # "расскажи про ..." is narrative unless weather/forecast noun is explicit.
        if "расскажи про" in norm and not any(s in norm for s in STRONG_WEATHER_STEMS):
            return False
        return True
    if len(words) <= 4 and ("будет" in words or "ожидается" in words or "ли" in words):
        return True
    return False


def _extract_city(norm: str) -> str | None:
    clean = _IN_DAYS_RE.sub(" ", norm)
    clean = _WEEK_RE.sub(" ", clean)
    clean = _WEEKEND_RE.sub(" ", clean)
    clean = _FOR_DAYS_RE.sub(" ", clean)
    for match in _CITY_IN_RE.finditer(clean):
        words = match.group(1).split()
        kept: list[str] = []
        for word in words:
            if word in TRAILING_NOISE or word.isdigit() or word in RUS_NUM_WORDS:
                break
            kept.append(word)
        candidate = " ".join(kept).strip(" -")
        if not candidate or candidate in NON_CITY_WORDS:
            continue
        if " и " in candidate:
            return "__MULTI__"
        return title_city(candidate)
    return None


def _parse_num(token: str) -> int | None:
    if token.isdigit():
        return int(token)
    return RUS_NUM_WORDS.get(token)


def _detect_horizon(norm: str, *, precip_only: bool) -> tuple[str, int | None]:
    if _MONTH_RE.search(norm):
        return "in_days", 30
    in_days = _IN_DAYS_RE.search(norm)
    if in_days:
        offset = _parse_num(in_days.group(1))
        if offset is not None:
            if offset == 1 and not precip_only:
                return "tomorrow", None
            if offset == 2 and not precip_only:
                return "day_after", 2
            return ("precip_in_days" if precip_only else "in_days"), offset
    for_days = _FOR_DAYS_RE.search(norm)
    if for_days:
        offset = _parse_num(for_days.group(1))
        if offset is not None:
            if offset > MAX_FORECAST_DAYS:
                return "in_days", offset
            return ("precip_week" if precip_only else "week"), offset
    if _WEEK_RE.search(norm):
        return ("precip_week" if precip_only else "week"), None
    if _WEEKEND_RE.search(norm):
        return ("precip_weekend" if precip_only else "weekend"), None
    if "послезавтра" in norm:
        return ("precip_day_after" if precip_only else "day_after"), 2
    if "завтра" in norm:
        return ("precip_tomorrow" if precip_only else "tomorrow"), None
    if precip_only:
        return "precip", None
    if "сегодня" in norm and "сейчас" not in norm:
        return "today", None
    return "now", None


def parse_weather_request(text: str) -> WeatherQuery | None:
    """Return a structured `WeatherQuery`, or None if the phrase is unrelated."""
    norm = _normalize(text)
    if not norm:
        return None
    if any(norm.startswith(prefix) for prefix in COMMAND_BLOCKED_PREFIXES):
        return None
    if _MORNING_RE.match(norm):
        return WeatherQuery("summary", "now", None, explicit_morning=True)
    if _SUMMARY_EXACT_RE.match(norm) or any(p in norm for p in SUMMARY_PHRASES):
        return WeatherQuery("summary", "now", None, explicit_morning=False)
    if _has_veto(norm):
        return None

    words = norm.split()
    has_strong = any(s in norm for s in STRONG_WEATHER_STEMS)
    has_forecast = FORECAST_STEM in norm
    has_temp = any(s in norm for s in TEMP_STEMS)
    has_precip = any(s in norm for s in PRECIP_STEMS)
    has_feel = any(w in FEEL_WORDS for w in words)
    has_place_time = any(s in norm for s in PLACE_TIME_STEMS)
    city = _extract_city(norm)
    if city == "__MULTI__":
        return None
    has_place = city is not None or has_place_time

    if has_strong:
        pass
    elif has_forecast and (has_place or _has_query_frame(norm, words)):
        pass
    elif has_temp and has_place and ("у " not in norm or "у нас" in norm):
        pass
    elif ("на улице" in norm or "за окном" in norm) and _has_query_frame(norm, words):
        pass
    elif (has_precip or has_feel) and _has_query_frame(norm, words):
        pass
    else:
        return None

    precip_only = has_precip and not has_strong and not has_temp and not has_forecast
    horizon, day_offset = _detect_horizon(norm, precip_only=precip_only)
    return WeatherQuery(
        "weather",
        horizon,
        city,
        explicit_morning=False,
        day_offset=day_offset,
    )


def parse_weather_followup(text: str) -> WeatherFollowup | None:
    """Parse short weather follow-up like 'а в Уфе?', 'а завтра?', 'а там?'."""
    norm = _normalize(text)
    if not norm or len(norm.split()) > 7:
        return None
    if any(norm.startswith(prefix) for prefix in COMMAND_BLOCKED_PREFIXES) or _has_veto(norm):
        return None
    m_city = _FOLLOWUP_CITY_RE.match(norm)
    if m_city:
        city = _extract_city(norm)
        if not city or city == "__MULTI__":
            return None
        # Also allow trailing horizon inside "а в Уфе завтра"
        if any(t in norm for t in ("завтра", "послезавтра", "выходн", "недел", "сегодня", "сейчас")):
            horizon, offset = _detect_horizon(norm, precip_only=False)
            return WeatherFollowup(city=city, horizon=horizon, day_offset=offset)
        return WeatherFollowup(city=city)
    m_hor = _FOLLOWUP_HORIZON_RE.match(norm)
    if m_hor:
        tail = m_hor.group(1)
        if tail.startswith("там"):
            return WeatherFollowup(keep_city=True)
        precip_only = any(s in tail for s in PRECIP_STEMS)
        horizon, offset = _detect_horizon(tail, precip_only=precip_only)
        return WeatherFollowup(horizon=horizon, day_offset=offset, keep_city=True)
    return None
