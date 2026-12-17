"""Tests for weather handler: follow-up context, TTL, parallel partial errors and wiring."""
from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path

from friday.assistant import Assistant, CommandReply
from friday.command_chain import COMMAND_ORDER, build_command_chain
from friday.weather_client import (
    CityFetchOutcome,
    CityNotFoundError,
    DayForecast,
    NetworkWeatherError,
    RateLimitError,
    WeatherError,
    WeatherReport,
)
from friday.weather_handler import FOLLOWUP_TTL_S, make_weather_handler

ROOT = Path(__file__).resolve().parent.parent


def _report(city: str, temp_now: int = 2, desc: str = "ясно") -> WeatherReport:
    days = (
        DayForecast("2026-12-08", 0, desc, 0, 3, 10, 4),
        DayForecast("2026-12-09", 2, "облачно", -1, 2, 20, 3),
        DayForecast("2026-12-10", 61, "небольшой дождь", 1, 4, 70, 5),
        DayForecast("2026-12-11", 0, "ясно", -2, 1, 10, 2),
        DayForecast("2026-12-12", 0, "ясно", -1, 3, 10, 3),
        DayForecast("2026-12-13", 2, "облачно", 0, 2, 15, 4),
    )
    return WeatherReport(city, temp_now, temp_now - 2, 0, desc, 4, days[0], days[1], days)


class _FakeClient:
    def __init__(self, mapping: dict[str, WeatherReport | Exception]) -> None:
        self._mapping = mapping
        self.calls: list[tuple[str, tuple[str, ...], dict[str, str]]] = []

    def fetch(self, raw_city: str, saved_cities=(), aliases=None) -> WeatherReport:
        self.calls.append((raw_city, tuple(saved_cities), dict(aliases or {})))
        item = self._mapping[raw_city]
        if isinstance(item, Exception):
            raise item
        return item

    def fetch_many(self, targets, saved_cities=(), aliases=None):
        out: list[CityFetchOutcome] = []
        for t in targets:
            try:
                out.append(CityFetchOutcome(t, report=self.fetch(t, saved_cities, aliases)))
            except WeatherError as exc:
                out.append(CityFetchOutcome(t, error=exc))
        return out


def test_followup_city_horizon_and_ttl_expiry() -> None:
    clock = [100.0]
    client = _FakeClient(
        {
            "Минске": _report("Минск", temp_now=1),
            "Уфе": _report("Уфа", temp_now=5),
            "Минск": _report("Минск", temp_now=1),
        }
    )
    handler = make_weather_handler(
        client,
        lambda: ("Минск",),
        clock=lambda: clock[0],
        aliases=lambda: {"домой": "Брест"},
    )
    # Without prior context, follow-up returns None.
    assert handler("а в Уфе?") is None
    assert handler("а завтра?") is None

    r1 = handler("погода в Минске")
    assert r1 is not None and "В Минске сейчас +1" in r1.text

    # Follow-up city within TTL keeps horizon ("now").
    clock[0] += 30.0
    r2 = handler("а в Уфе?")
    assert r2 is not None and "В Уфе сейчас +5" in r2.text

    # Follow-up horizon keeps last city ("Уфе").
    clock[0] += 30.0
    r3 = handler("а завтра?")
    assert r3 is not None and "Завтра в Уфе" in r3.text

    # Follow-up "а там?" repeats for current context city.
    clock[0] += 20.0
    r4 = handler("а там?")
    assert r4 is not None and "в Уфе" in r4.text

    # After TTL expires, follow-up is ignored.
    clock[0] += FOLLOWUP_TTL_S + 1.0
    assert handler("а в Уфе?") is None


def test_handles_partial_errors_rate_limit_network_and_over_limit(caplog) -> None:
    client = _FakeClient(
        {
            "Минск": _report("Минск", temp_now=0),
            "Брест": NetworkWeatherError("timeout"),
            "Атлантиде": CityNotFoundError("no match"),
            "Лимит": RateLimitError("429"),
            "Сеть": NetworkWeatherError("down"),
        }
    )
    h_partial = make_weather_handler(client, lambda: ("Минск", "Брест"))
    rep = h_partial("какая погода?")
    assert rep is not None and "В Минске" in rep.text
    assert "По городу Брест данные не получила." in rep.text

    h_429 = make_weather_handler(client, lambda: ("Лимит",))
    assert "ограничил запросы" in h_429("какая погода?").text

    h_net = make_weather_handler(client, lambda: ("Сеть",))
    assert "проверь интернет" in h_net("какая погода?").text

    h_nf = make_weather_handler(client, lambda: ())
    assert h_nf("погода в Атлантиде") == CommandReply("Не нашла город Атлантиде.", spoken=True)
    assert "Атлантиде" not in caplog.text

    # > 7 days answers without calling API.
    before = len(client.calls)
    over = h_nf("погода через 10 дней")
    assert over == CommandReply("Могу рассказать погоду максимум на семь дней.", spoken=True)
    assert len(client.calls) == before

    # Privacy: raw user phrase must not appear in logs.
    with caplog.at_level(logging.INFO):
        h_partial("а завтра?")
    assert "а завтра?" not in caplog.text


def test_summary_and_assistant_integration() -> None:
    dt = datetime(2026, 12, 8, 8, 30)
    client = _FakeClient({"Минск": _report("Минск", temp_now=4)})
    handlers = {name: (lambda _t: None) for name in COMMAND_ORDER}
    handlers["weather"] = make_weather_handler(client, lambda: ("Минск",), now=lambda: dt)
    spoken: list[str] = []

    class _NoStt:
        def transcribe(self, _audio) -> str:
            return ""

    class _FailBrain:
        def ask(self, _m):
            raise AssertionError("LLM must not be called")

    assistant = Assistant(_NoStt(), _FailBrain(), spoken.append, "sys", commands=build_command_chain(handlers))
    turn = assistant.handle_text("сводка дня")
    assert turn is not None and turn.local_reply is not None
    assert "В Минске сейчас +4" in turn.local_reply
    assert spoken == [turn.local_reply]


def test_voice_wiring_includes_weather_handler() -> None:
    voice_src = (ROOT / "friday/voice.py").read_text(encoding="utf-8")
    assert "make_weather_handler" in voice_src
    assert '"weather":' in voice_src
    assert "settings.weather_cities" in voice_src
    assert "DEFAULT_GEO_CACHE_PATH" in voice_src
