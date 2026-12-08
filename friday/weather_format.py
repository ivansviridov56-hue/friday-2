"""Concise Russian text/TTS formatting for weather reports and daily summary."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from friday.weather_client import DayForecast, WeatherReport

_WEEKDAYS = (
    "понедельник",
    "вторник",
    "среда",
    "четверг",
    "пятница",
    "суббота",
    "воскресенье",
)

_MONTHS_GEN = (
    "",
    "января",
    "февраля",
    "марта",
    "апреля",
    "мая",
    "июня",
    "июля",
    "августа",
    "сентября",
    "октября",
    "ноября",
    "декабря",
)

_PRECIP_CODES = frozenset(range(51, 100))


def _prep_in(city: str) -> str:
    """Choose 'в' or 'во' for Russian prepositional phrasing."""
    low = city.strip().lower()
    if len(low) >= 2 and low[0] in ("в", "ф") and low[1] not in "аеёиоуыэюя":
        return "во"
    return "в"


def _city_prep(city: str) -> str:
    """Best-effort Russian prepositional form for spoken city names."""
    name = city.strip()
    if not name or name.lower().endswith("на-дону"):
        return name
    if name.lower() == "нижний новгород":
        return "Нижнем Новгороде"
    if name.lower().endswith("городок"):
        return name[:-2] + "ке"
    low = name.lower()
    if low.endswith("ы"):
        return name[:-1] + "ах"
    if low.endswith(("о", "е", "и", "у", "ю")):
        return name
    if low.endswith("а"):
        return name[:-1] + "е"
    if low.endswith("я"):
        return name[:-1] + "е"
    if low.endswith(("ь", "й")):
        return name[:-1] + "е"
    return name + "е"


def _cap(text: str) -> str:
    return text[:1].upper() + text[1:]


def _signed(temp: int) -> str:
    return f"+{temp}" if temp > 0 else str(temp)


def _greeting(hour: int, explicit_morning: bool) -> str:
    if explicit_morning:
        return "Доброе утро!"
    if 5 <= hour < 12:
        return "Доброе утро!"
    if 12 <= hour < 17:
        return "Добрый день!"
    if 17 <= hour < 23:
        return "Добрый вечер!"
    return "Доброй ночи!"


def _has_precip(day: DayForecast) -> bool:
    if day.weather_code in _PRECIP_CODES:
        return True
    return day.precip_prob is not None and day.precip_prob >= 40


def _format_one_now(rep: WeatherReport, *, compact: bool) -> str:
    where = f"{_prep_in(rep.city)} {_city_prep(rep.city)}"
    if compact:
        return f"{_cap(where)} {_signed(rep.temp_now)}, {rep.description}, ощущается как {_signed(rep.feels_like)}."
    return (
        f"{_cap(where)} сейчас {_signed(rep.temp_now)}, {rep.description}, "
        f"ощущается как {_signed(rep.feels_like)}, ветер {rep.wind_ms} м/с. "
        f"Сегодня от {_signed(rep.today.temp_min)} до {_signed(rep.today.temp_max)}."
    )


def _format_one_tomorrow(rep: WeatherReport, *, compact: bool) -> str:
    tom = rep.tomorrow
    if tom is None:
        return _format_one_now(rep, compact=compact)
    where = f"{_prep_in(rep.city)} {_city_prep(rep.city)}"
    base = (
        f"Завтра {where} {tom.description}, "
        f"от {_signed(tom.temp_min)} до {_signed(tom.temp_max)}"
    )
    if not compact and tom.wind_max_ms is not None:
        base += f", ветер до {tom.wind_max_ms} м/с"
    if tom.precip_prob is not None and tom.precip_prob >= 40:
        base += f", вероятность осадков {tom.precip_prob}%"
    return base + "."


def _format_one_precip(rep: WeatherReport, *, tomorrow: bool) -> str:
    day = rep.tomorrow if (tomorrow and rep.tomorrow is not None) else rep.today
    when = "завтра" if tomorrow else "сегодня"
    where = f"{_prep_in(rep.city)} {_city_prep(rep.city)}"
    if _has_precip(day):
        prob = f", вероятность осадков {day.precip_prob}%" if day.precip_prob is not None else ""
        return (
            f"{_cap(where)} {when} {day.description}{prob}, "
            f"от {_signed(day.temp_min)} до {_signed(day.temp_max)}."
        )
    return (
        f"{_cap(where)} {when} без существенных осадков, {day.description}, "
        f"от {_signed(day.temp_min)} до {_signed(day.temp_max)}."
    )


def format_weather(reports: Sequence[WeatherReport], horizon: str) -> str:
    """Format weather for 1 or more cities cleanly for both display and TTS."""
    if not reports:
        return "Укажи город в настройках или назови его в вопросе."
    compact = len(reports) > 1
    if horizon == "tomorrow":
        parts = [_format_one_tomorrow(rep, compact=compact) for rep in reports]
    elif horizon in ("precip", "precip_tomorrow"):
        parts = [
            _format_one_precip(rep, tomorrow=(horizon == "precip_tomorrow"))
            for rep in reports
        ]
    else:
        parts = [_format_one_now(rep, compact=compact) for rep in reports]
    return " ".join(parts)


def format_summary_head(
    *,
    now: datetime | None = None,
    explicit_morning: bool = False,
) -> str:
    """Format greeting + date, weekday and current time."""
    dt = now or datetime.now()
    weekday = _WEEKDAYS[dt.weekday()]
    month = _MONTHS_GEN[dt.month]
    return (
        f"{_greeting(dt.hour, explicit_morning)} "
        f"Сегодня {weekday}, {dt.day} {month}, {dt:%H:%M}."
    )


def format_summary(
    reports: Sequence[WeatherReport],
    *,
    now: datetime | None = None,
    explicit_morning: bool = False,
) -> str:
    """Format greeting + date/weekday/time + today & tomorrow weather for saved cities."""
    head = format_summary_head(now=now, explicit_morning=explicit_morning)
    if not reports:
        return f"{head} Чтобы я рассказывала о погоде, укажи город в настройках."
    city_parts: list[str] = []
    for rep in reports:
        where = f"{_prep_in(rep.city)} {_city_prep(rep.city)}"
        line = (
            f"{_cap(where)} сейчас {_signed(rep.temp_now)}, {rep.description}, "
            f"сегодня от {_signed(rep.today.temp_min)} до {_signed(rep.today.temp_max)}"
        )
        if rep.tomorrow is not None:
            line += (
                f", завтра от {_signed(rep.tomorrow.temp_min)} до "
                f"{_signed(rep.tomorrow.temp_max)}, {rep.tomorrow.description}"
            )
        city_parts.append(line + ".")
    return f"{head} {' '.join(city_parts)}"
