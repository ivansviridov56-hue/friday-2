"""Tests for weather_handler and command-chain / Assistant integration."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from friday.assistant import Assistant, CommandReply
from friday.command_chain import COMMAND_ORDER, build_command_chain
from friday.weather_client import (
    CityNotFoundError,
    DayForecast,
    WeatherError,
    WeatherReport,
)
from friday.weather_handler import make_weather_handler

ROOT = Path(__file__).resolve().parent.parent


def _report(city: str, temp_now: int = 2, desc: str = "ясно") -> WeatherReport:
    return WeatherReport(
        city=city,
        temp_now=temp_now,
        feels_like=temp_now - 2,
        weather_code=0,
        description=desc,
        wind_ms=4,
        today=DayForecast("2026-12-08", 0, desc, temp_now - 1, temp_now + 2, 10, 4),
        tomorrow=DayForecast(
            "2026-12-09", 61, "небольшой дождь", temp_now, temp_now + 3, 75, 5
        ),
    )


class _FakeClient:
    def __init__(self, responses: dict[str, WeatherReport | Exception]) -> None:
        self._responses = responses
        self.calls: list[tuple[str, tuple[str, ...]]] = []

    def fetch(self, raw_city: str, saved_cities=()) -> WeatherReport:
        saved = tuple(saved_cities)
        self.calls.append((raw_city, saved))
        item = self._responses[raw_city]
        if isinstance(item, Exception):
            raise item
        return item


def test_ignores_unrelated_and_music_phrases() -> None:
    client = _FakeClient({})
    handler = make_weather_handler(client, lambda: ("Минск",))
    assert handler("как дела?") is None
    assert handler("включи песню погода в доме") is None
    assert client.calls == []


def test_asks_for_city_when_none_saved_and_none_named() -> None:
    client = _FakeClient({})
    handler = make_weather_handler(client, lambda: ())
    reply = handler("какая погода?")
    assert reply == CommandReply(
        "Укажи город в настройках или назови его в вопросе.", spoken=True
    )
    assert client.calls == []


def test_uses_saved_cities_in_order_and_passes_saved_for_stem_match() -> None:
    client = _FakeClient(
        {
            "Минск": _report("Минск", temp_now=1, desc="облачно"),
            "Москва": _report("Москва", temp_now=-2, desc="небольшой снег"),
        }
    )
    handler = make_weather_handler(client, lambda: ("Минск", "Москва"))
    reply = handler("какая погода сейчас?")
    assert reply is not None and reply.spoken is True
    assert "В Минске +1" in reply.text
    assert "В Москве -2" in reply.text
    assert client.calls == [
        ("Минск", ("Минск", "Москва")),
        ("Москва", ("Минск", "Москва")),
    ]


def test_explicit_city_overrides_saved_list_for_query() -> None:
    client = _FakeClient({"Питере": _report("Санкт-Петербург", temp_now=3)})
    handler = make_weather_handler(client, lambda: ("Минск",))
    reply = handler("погода в Питере завтра")
    assert reply is not None and reply.spoken is True
    assert "Завтра в Санкт-Петербурге небольшой дождь" in reply.text
    assert client.calls == [("Питере", ("Минск",))]


def test_summary_and_morning_phrases_work_with_and_without_cities() -> None:
    dt = datetime(2026, 12, 8, 8, 30)
    empty_handler = make_weather_handler(_FakeClient({}), lambda: (), now=lambda: dt)
    empty_reply = empty_handler("доброе утро")
    assert empty_reply is not None and empty_reply.spoken is True
    assert empty_reply.text.startswith("Доброе утро! Сегодня вторник, 8 декабря, 08:30.")
    assert "укажи город в настройках" in empty_reply.text

    client = _FakeClient({"Минск": _report("Минск", temp_now=1)})
    full_handler = make_weather_handler(client, lambda: ("Минск",), now=lambda: dt)
    full_reply = full_handler("сводка дня")
    assert full_reply is not None and full_reply.spoken is True
    assert "В Минске сейчас +1" in full_reply.text
    assert "завтра от +1 до +4" in full_reply.text


def test_handles_city_not_found_and_network_errors_gracefully() -> None:
    not_found_client = _FakeClient({"Атлантиде": CityNotFoundError("no match")})
    handler = make_weather_handler(not_found_client, lambda: ())
    reply = handler("погода в Атлантиде")
    assert reply == CommandReply("Не нашла город Атлантиде.", spoken=True)

    partial_client = _FakeClient(
        {
            "Несуществующий": CityNotFoundError("no match"),
            "Минск": _report("Минск", temp_now=0),
        }
    )
    partial_handler = make_weather_handler(
        partial_client, lambda: ("Несуществующий", "Минск")
    )
    partial_reply = partial_handler("какая погода?")
    assert partial_reply is not None and "Минске" in partial_reply.text

    err_client = _FakeClient({"Минск": WeatherError("timeout")})
    err_handler = make_weather_handler(err_client, lambda: ("Минск",))
    err_reply = err_handler("какая погода?")
    assert err_reply == CommandReply(
        "Не получилось узнать погоду, попробуй чуть позже.", spoken=True
    )

    dt = datetime(2026, 12, 8, 8, 30)
    sum_err = make_weather_handler(err_client, lambda: ("Минск",), now=lambda: dt)(
        "доброе утро"
    )
    assert sum_err is not None and sum_err.spoken is True
    assert sum_err.text.startswith("Доброе утро! Сегодня вторник, 8 декабря, 08:30.")
    assert "Не получилось загрузить погоду." in sum_err.text


def test_assistant_speaks_weather_via_command_chain_without_calling_llm() -> None:
    class _NoStt:
        def transcribe(self, _audio) -> str:
            return ""

    class _FailBrain:
        def ask(self, _messages):
            raise AssertionError("LLM must not be called for weather commands")

    spoken: list[str] = []
    handlers = {name: (lambda _t: None) for name in COMMAND_ORDER}
    handlers["weather"] = make_weather_handler(
        _FakeClient({"Минск": _report("Минск", temp_now=4)}), lambda: ("Минск",)
    )
    assistant = Assistant(
        _NoStt(),
        _FailBrain(),
        spoken.append,
        "system",
        commands=build_command_chain(handlers),
    )
    turn = assistant.handle_text("какая погода?")
    assert turn is not None
    assert turn.reply is None
    assert turn.local_reply is not None and "В Минске сейчас +4" in turn.local_reply
    assert spoken == [turn.local_reply]


def test_voice_wiring_includes_weather_handler() -> None:
    voice_src = (ROOT / "friday/voice.py").read_text(encoding="utf-8")
    assert "make_weather_handler" in voice_src
    assert '"weather":' in voice_src
    assert "settings.weather_cities" in voice_src
