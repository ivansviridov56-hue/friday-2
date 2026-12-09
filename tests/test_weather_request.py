"""Tests for weather/summary intent parsing, follow-ups and LLM fallthrough."""
from __future__ import annotations

import pytest

from friday.assistant import Assistant
from friday.command_chain import COMMAND_ORDER, build_command_chain
from friday.llm import Reply
from friday.weather_handler import make_weather_handler
from friday.weather_request import (
    WeatherFollowup,
    WeatherQuery,
    parse_weather_followup,
    parse_weather_request,
)
from tests.datasets.weather_phrases import (
    NEGATIVE_WEATHER_CASES,
    POSITIVE_WEATHER_CASES,
)


def test_phrase_tables_meet_minimum_size() -> None:
    assert len(POSITIVE_WEATHER_CASES) >= 60
    assert len(NEGATIVE_WEATHER_CASES) >= 60


@pytest.mark.parametrize(
    ("phrase", "kind", "horizon", "city", "day_offset"),
    POSITIVE_WEATHER_CASES,
)
def test_parses_positive_weather_phrases(
    phrase: str,
    kind: str,
    horizon: str,
    city: str | None,
    day_offset: int | None,
) -> None:
    query = parse_weather_request(phrase)
    assert query is not None
    assert query.kind == kind
    assert query.horizon == horizon
    assert query.city == city
    assert query.day_offset == day_offset


@pytest.mark.parametrize("phrase", NEGATIVE_WEATHER_CASES)
def test_rejects_negative_weather_phrases(phrase: str) -> None:
    assert parse_weather_request(phrase) is None


@pytest.mark.parametrize("phrase", NEGATIVE_WEATHER_CASES)
def test_negative_phrases_reach_llm_not_weather_handler(phrase: str) -> None:
    class _NoStt:
        def transcribe(self, _audio) -> str:
            return ""

    class _FakeBrain:
        def __init__(self) -> None:
            self.calls: list[list[dict]] = []

        def ask(self, messages: list[dict]) -> Reply:
            self.calls.append(messages)
            return Reply("llm-ok", "fake", 1)

    class _FailWeather:
        def fetch_many(self, *_a, **_kw):
            raise AssertionError(f"weather must not handle: {phrase}")

    handlers = {name: (lambda _t: None) for name in COMMAND_ORDER}
    handlers["weather"] = make_weather_handler(_FailWeather(), lambda: ("Минск",))
    brain = _FakeBrain()
    assistant = Assistant(
        _NoStt(),
        brain,
        lambda _t: None,
        "system",
        commands=build_command_chain(handlers),
    )
    turn = assistant.handle_text(phrase)
    assert turn is not None
    assert turn.local_reply is None
    assert turn.reply is not None and turn.reply.text == "llm-ok"
    assert len(brain.calls) == 1


def test_parses_summary_morning_flag() -> None:
    assert parse_weather_request("Доброе утро!") == WeatherQuery(
        "summary", "now", None, explicit_morning=True
    )
    assert parse_weather_request("сводка дня") == WeatherQuery(
        "summary", "now", None, explicit_morning=False
    )


def test_parses_followup_phrases() -> None:
    assert parse_weather_followup("а в Уфе?") == WeatherFollowup(city="Уфе")
    assert parse_weather_followup("а в Ростове-на-Дону") == WeatherFollowup(
        city="Ростове-на-Дону"
    )
    assert parse_weather_followup("а завтра?") == WeatherFollowup(
        horizon="tomorrow", keep_city=True
    )
    assert parse_weather_followup("а послезавтра?") == WeatherFollowup(
        horizon="day_after", day_offset=2, keep_city=True
    )
    assert parse_weather_followup("а на выходных?") == WeatherFollowup(
        horizon="weekend", keep_city=True
    )
    assert parse_weather_followup("а на неделю?") == WeatherFollowup(
        horizon="week", keep_city=True
    )
    assert parse_weather_followup("а через три дня?") == WeatherFollowup(
        horizon="in_days", day_offset=3, keep_city=True
    )
    assert parse_weather_followup("а там?") == WeatherFollowup(keep_city=True)
    assert parse_weather_followup("а дождь будет?") == WeatherFollowup(
        horizon="precip", keep_city=True
    )
    assert parse_weather_followup("включи мою волну") is None
    assert parse_weather_followup("а сколько стоит билет в Уфе?") is None


def test_multi_city_and_comparison_queries_fall_through_to_llm() -> None:
    assert parse_weather_request("Сравни погоду сегодня в Москве и Питере") is None
    assert parse_weather_request("погода в Москве и Питере") is None
    assert parse_weather_request("где теплее в Казани или в Уфе") is None
    assert parse_weather_request("что надеть по погоде в Москве") is None
    assert parse_weather_followup("а в Москве и Питере?") is None
