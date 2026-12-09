"""Tests for weather formatting across horizons, cities, feels-like and greetings."""
from __future__ import annotations

from datetime import datetime

import pytest

from friday.weather_client import DayForecast, WeatherReport
from friday.weather_format import format_summary, format_weather


def _day(date_str: str, t_min: int, t_max: int, desc: str = "ясно", code: int = 0, precip: int = 10, wind: int = 3) -> DayForecast:
    return DayForecast(date_str, code, desc, t_min, t_max, precip, wind)


def _report(
    city: str,
    *,
    temp_now: int = 1,
    feels: int = -4,
    desc: str = "небольшой снег",
    wind: int = 5,
    precip: int = 80,
) -> WeatherReport:
    days = (
        _day("2026-12-08", 0, 2, desc, 73, precip, wind),       # Tue
        _day("2026-12-09", -3, 0, "переменная облачность", 2, 20, 3),  # Wed
        _day("2026-12-10", -2, 1, "пасмурно", 3, 25, 4),        # Thu
        _day("2026-12-11", -1, 2, "небольшой дождь", 61, 70, 5), # Fri
        _day("2026-12-12", 0, 4, "дождь", 63, 85, 6),           # Sat
        _day("2026-12-13", -2, 1, "ясно", 0, 10, 3),            # Sun
        _day("2026-12-14", -4, 0, "ясно", 0, 5, 2),             # Mon
        _day("2026-12-15", -3, 1, "морось", 51, 55, 4),         # Tue +7
    )
    return WeatherReport(
        city=city,
        temp_now=temp_now,
        feels_like=feels,
        weather_code=71,
        description=desc,
        wind_ms=wind,
        today=days[0],
        tomorrow=days[1],
        days=days,
    )


def test_omits_feels_like_when_equal_to_temp_now() -> None:
    text = format_weather([_report("Минск", temp_now=3, feels=3)], "now")
    assert "ощущается" not in text
    assert "В Минске сейчас +3" in text


def test_multi_city_compact_keeps_wind_and_precip() -> None:
    text = format_weather(
        [
            _report("Казань", temp_now=2, feels=2, wind=6, precip=75),
            _report("Ростов-на-Дону", temp_now=5, feels=2, wind=4, precip=15),
        ],
        "now",
    )
    assert "В Казани +2" in text
    assert "ветер 6 м/с" in text
    assert "вероятность осадков 75%" in text
    assert "В Ростове-на-Дону +5" in text
    assert "ветер 4 м/с" in text


def test_formats_all_horizons_and_over_limit() -> None:
    rep = _report("Казань")
    assert "Сегодня в Казани" in format_weather([rep], "today")
    assert "Завтра в Казани" in format_weather([rep], "tomorrow")
    assert "Послезавтра в Казани" in format_weather([rep], "day_after", day_offset=2)
    in_3 = format_weather([rep], "in_days", day_offset=3)
    assert "В пятницу в Казани" in in_3
    weekend = format_weather([rep], "weekend")
    assert "В Казани на выходных:" in weekend
    assert "в субботу" in weekend and "в воскресенье" in weekend
    week = format_weather([rep], "week")
    assert "На неделю в Казани" in week
    assert "Могу рассказать погоду максимум на семь дней." == format_weather(
        [rep], "in_days", day_offset=8
    )


@pytest.mark.parametrize(
    ("hour", "expected"),
    [
        (0, "Доброй ночи!"),
        (4, "Доброй ночи!"),
        (5, "Доброе утро!"),
        (11, "Доброе утро!"),
        (12, "Добрый день!"),
        (16, "Добрый день!"),
        (17, "Добрый вечер!"),
        (22, "Добрый вечер!"),
        (23, "Доброй ночи!"),
    ],
)
def test_summary_greeting_boundary_hours(hour: int, expected: str) -> None:
    dt = datetime(2026, 12, 8, hour, 5)
    text = format_summary([_report("Минск")], now=dt, explicit_morning=False)
    assert text.startswith(expected)
    assert "08" not in text
    assert f"{hour:02d}:05" in text
