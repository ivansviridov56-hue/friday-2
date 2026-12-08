"""Tests for weather/summary intent parsing and concise Russian response formatting."""

from __future__ import annotations

from datetime import datetime

from friday.weather_client import DayForecast, WeatherReport
from friday.weather_format import format_summary, format_weather
from friday.weather_request import WeatherQuery, parse_weather_request


def _report(
    city: str,
    temp_now: int = 1,
    feels: int = -4,
    desc: str = "небольшой снег",
    wind: int = 5,
    t_min: int = 0,
    t_max: int = 2,
    precip: int = 80,
    tom_min: int = -3,
    tom_max: int = 0,
    tom_desc: str = "переменная облачность",
    tom_precip: int = 20,
    tom_code: int = 2,
) -> WeatherReport:
    return WeatherReport(
        city=city,
        temp_now=temp_now,
        feels_like=feels,
        weather_code=71,
        description=desc,
        wind_ms=wind,
        today=DayForecast("2026-12-08", 73, desc, t_min, t_max, precip, wind),
        tomorrow=DayForecast("2026-12-09", tom_code, tom_desc, tom_min, tom_max, tom_precip, 3),
    )


def test_parses_weather_queries_and_cities() -> None:
    assert parse_weather_request("какая погода?") == WeatherQuery("weather", "now", None)
    assert parse_weather_request("Что сейчас на улице?") == WeatherQuery("weather", "now", None)
    assert parse_weather_request("сколько градусов в Минске") == WeatherQuery(
        "weather", "now", "Минске"
    )
    assert parse_weather_request("погода в Питере завтра") == WeatherQuery(
        "weather", "tomorrow", "Питере"
    )
    assert parse_weather_request("какая погода будет завтра в Москве?") == WeatherQuery(
        "weather", "tomorrow", "Москве"
    )
    assert parse_weather_request("будет ли дождь сегодня") == WeatherQuery(
        "weather", "precip", None
    )
    assert parse_weather_request("нужен ли завтра зонт в Казани") == WeatherQuery(
        "weather", "precip_tomorrow", "Казани"
    )
    assert parse_weather_request("погода в городе") == WeatherQuery("weather", "now", None)


def test_parses_summary_and_morning_phrases() -> None:
    assert parse_weather_request("Доброе утро!") == WeatherQuery(
        "summary", "now", None, explicit_morning=True
    )
    assert parse_weather_request("доброе утро, Пятница") == WeatherQuery(
        "summary", "now", None, explicit_morning=True
    )
    assert parse_weather_request("сводка дня") == WeatherQuery(
        "summary", "now", None, explicit_morning=False
    )
    assert parse_weather_request("расскажи сводку на сегодня") == WeatherQuery(
        "summary", "now", None, explicit_morning=False
    )
    assert parse_weather_request("сводка") == WeatherQuery(
        "summary", "now", None, explicit_morning=False
    )
    assert parse_weather_request("сводка новостей") is None


def test_ignores_unrelated_and_music_phrases() -> None:
    assert parse_weather_request("включи песню погода в доме") is None
    assert parse_weather_request("запомни, что я люблю дождь") is None
    assert parse_weather_request("что на экране") is None
    assert parse_weather_request("как дела?") is None


def test_format_weather_single_and_multi_city() -> None:
    single = format_weather([_report("Минск")], "now")
    assert "В Минске сейчас +1" in single
    assert "небольшой снег" in single
    assert "ощущается как -4" in single
    assert "Сегодня от 0 до +2" in single

    multi = format_weather(
        [_report("Минск"), _report("Москва", temp_now=-1, feels=-5, desc="пасмурно")],
        "now",
    )
    assert "В Минске +1" in multi
    assert "В Москве -1" in multi
    assert "ветер" not in multi  # kept compact for multi-city TTS

    tom = format_weather([_report("Минск")], "tomorrow")
    assert "Завтра в Минске переменная облачность, от -3 до 0" in tom

    rain = format_weather([_report("Минск", precip=85)], "precip")
    assert "вероятность осадков 85%" in rain

    dry = format_weather(
        [_report("Минск", tom_precip=10, tom_code=2)], "precip_tomorrow"
    )
    assert "завтра без существенных осадков" in dry.lower()


def test_format_summary_includes_greeting_date_time_today_and_tomorrow() -> None:
    dt = datetime(2026, 12, 8, 9, 5)  # Tuesday
    reports = [_report("Минск"), _report("Москва", temp_now=-2, desc="ясно", t_min=-4, t_max=-1, tom_min=-5, tom_max=-2)]
    text = format_summary(reports, now=dt, explicit_morning=False)
    assert text.startswith("Доброе утро!")
    assert "вторник, 8 декабря, 09:05" in text
    assert "В Минске сейчас +1" in text
    assert "сегодня от 0 до +2" in text
    assert "завтра от -3 до 0" in text
    assert "В Москве сейчас -2" in text
