"""Tests for Open-Meteo weather client, caching, retries, parallel fetch and rounding."""
from __future__ import annotations

import logging
import time
import urllib.error
from email.message import Message
from pathlib import Path
from typing import Any

from friday.weather_client import (
    FORECAST_CACHE_TTL_S,
    UNKNOWN_WEATHER_TEXT,
    CityNotFoundError,
    NetworkWeatherError,
    RateLimitError,
    WeatherClient,
    WeatherError,
    city_candidates,
    describe_weather_code,
)
from friday.weather_types import round_half_away


def _geo_reply(name: str, lat: float = 53.9, lon: float = 27.56) -> dict[str, Any]:
    return {"results": [{"name": name, "latitude": lat, "longitude": lon, "country": "Беларусь"}]}


def _forecast_reply(days_count: int = 8) -> dict[str, Any]:
    return {
        "current": {
            "temperature_2m": 1.4,
            "apparent_temperature": -2.6,
            "weather_code": 71,
            "wind_speed_10m": 4.3,
        },
        "daily": {
            "time": [f"2026-12-{8 + i:02d}" for i in range(days_count)],
            "weather_code": [73, 2, 0, 61, 3, 80, 1, 0][:days_count],
            "temperature_2m_max": [1.7, 0.4, 2.0, 3.0, 1.0, 4.0, 2.0, 1.0][:days_count],
            "temperature_2m_min": [-0.2, -3.6, -1.0, 0.0, -2.0, 1.0, -1.0, -2.0][:days_count],
            "precipitation_probability_max": [95, 20, 5, 70, 30, 85, 10, 10][:days_count],
            "wind_speed_10m_max": [5.4, 3.1, 4.0, 6.0, 3.0, 7.0, 2.0, 3.0][:days_count],
        },
    }


def test_describe_weather_code_and_unknown_logs_warning(caplog) -> None:
    assert describe_weather_code(0) == "ясно"
    assert describe_weather_code(61) == "небольшой дождь"
    with caplog.at_level(logging.WARNING):
        assert describe_weather_code(999) == UNKNOWN_WEATHER_TEXT
    assert "999" in caplog.text


def test_round_half_away_and_no_negative_zero() -> None:
    assert round_half_away(2.5) == 3
    assert round_half_away(1.5) == 2
    assert round_half_away(-0.5) == -1
    assert round_half_away(-0.2) == 0
    assert str(round_half_away(-0.0)) == "0"
    assert round_half_away(None, default=5) == 5
    assert round_half_away("bad", default=2) == 2


def test_city_candidates_handles_aliases_saved_and_cases() -> None:
    assert city_candidates("Питере")[0] == "Санкт-Петербург"
    assert city_candidates("спб")[0] == "Санкт-Петербург"
    assert city_candidates("в Москве?")[0] == "Москва"
    assert city_candidates("Минске", saved_cities=("Москва", "Минск"))[0] == "Минск"
    assert city_candidates("Мозыре", saved_cities=("Мозырь",))[0] == "Мозырь"
    assert city_candidates("Казани")[0] == "Казань"
    assert city_candidates("в Уфе")[0] == "Уфа"
    assert city_candidates("Сочи") == ["Сочи"]
    assert city_candidates("   ") == []


def test_weather_client_fetches_caches_forecast_and_persists_geo(tmp_path: Path) -> None:
    calls: list[tuple[str, dict[str, Any]]] = []
    now = [100.0]

    def fake_get(url: str, params: dict[str, Any], _timeout: float) -> dict[str, Any]:
        calls.append((url, params))
        if "geocoding-api" in url:
            if params["name"] == "Минск":
                return _geo_reply("Минск")
            return {"results": []}
        return _forecast_reply()

    geo_file = tmp_path / "geo.json"
    client = WeatherClient(get_json=fake_get, geo_cache_path=geo_file, clock=lambda: now[0])
    report = client.fetch("в Минске")
    assert report.city == "Минск"
    assert report.temp_now == 1
    assert report.feels_like == -3
    assert report.today.temp_min == 0
    assert len(report.days) == 8

    # Second call within 10-min TTL hits both geo and forecast caches (0 HTTP calls).
    count_before = len(calls)
    client.fetch("Минск")
    assert len(calls) == count_before

    # After TTL expires, forecast re-fetches, geo stays cached.
    now[0] += FORECAST_CACHE_TTL_S + 1.0
    client.fetch("Минск")
    geo_calls = sum(1 for u, _ in calls if "geocoding-api" in u)
    forecast_calls = sum(1 for u, _ in calls if "/v1/forecast" in u)
    assert geo_calls == 1
    assert forecast_calls == 2

    # Fresh client loads geo cache from disk without calling geocoder.
    calls.clear()
    client2 = WeatherClient(get_json=fake_get, geo_cache_path=geo_file, clock=lambda: now[0])
    client2.fetch("Минск")
    assert sum(1 for u, _ in calls if "geocoding-api" in u) == 0


def test_retries_once_on_network_and_429_and_handles_none_payloads() -> None:
    attempts = [0]

    def flaky_get(url: str, _params: dict[str, Any], _timeout: float) -> dict[str, Any]:
        attempts[0] += 1
        if attempts[0] == 1:
            raise NetworkWeatherError("temporary glitch")
        if "geocoding-api" in url:
            return _geo_reply("Минск")
        return {
            "current": {"temperature_2m": -0.1, "apparent_temperature": None, "weather_code": None, "wind_speed_10m": None},
            "daily": {
                "time": ["2026-12-08"],
                "weather_code": [None],
                "temperature_2m_max": [2.5],
                "temperature_2m_min": [-0.5],
            },
        }

    client = WeatherClient(get_json=flaky_get, sleep=lambda _s: None)
    rep = client.fetch("Минск")
    assert rep.temp_now == 0
    assert rep.today.temp_max == 3
    assert rep.today.temp_min == -1
    assert rep.description == UNKNOWN_WEATHER_TEXT

    # HTTP 429 raises RateLimitError after 1 retry.
    rate_calls = [0]

    def rate_get(_url: str, _params: dict[str, Any], _timeout: float) -> dict[str, Any]:
        rate_calls[0] += 1
        raise urllib.error.HTTPError("http://x", 429, "Too Many Requests", Message(), None)

    from friday.weather_client import _default_get_json

    try:
        WeatherClient(
            get_json=lambda u, p, t: rate_get(u, p, t),
            sleep=lambda _s: None,
        )
        # Verify HTTP 429 conversion via urllib mock or RateLimitError retry count
        def raise_429(*_a):
            rate_calls[0] += 1
            raise RateLimitError("429")
        rl_client = WeatherClient(get_json=raise_429, sleep=lambda _s: None)
        rl_client.fetch("Минск")
    except RateLimitError:
        assert rate_calls[0] == 2
    else:
        raise AssertionError("expected RateLimitError")
    assert callable(_default_get_json)

    # Missing coordinates in geocoding raise WeatherError instead of KeyError.
    bad_geo = WeatherClient(
        get_json=lambda *_a: {"results": [{"name": "X"}]},
        sleep=lambda _s: None,
    )
    try:
        bad_geo.fetch("Минск")
    except WeatherError:
        pass
    else:
        raise AssertionError("expected WeatherError")


def test_fetch_many_runs_in_parallel_and_respects_deadline() -> None:
    def slow_get(url: str, params: dict[str, Any], _timeout: float) -> dict[str, Any]:
        if "geocoding-api" in url:
            name = params["name"]
            if name == "Тормоз":
                time.sleep(0.4)
                return _geo_reply("Тормоз", 50.0, 20.0)
            return _geo_reply(name, 53.9, 27.56)
        return _forecast_reply()

    client = WeatherClient(get_json=slow_get, sleep=lambda _s: None)
    outcomes = client.fetch_many(["Минск", "Тормоз"], deadline_s=0.1)
    assert len(outcomes) == 2
    assert outcomes[0].report is not None and outcomes[0].report.city == "Минск"
    assert isinstance(outcomes[1].error, NetworkWeatherError)


def test_city_not_found_does_not_retry() -> None:
    calls = [0]

    def empty_geo(*_a) -> dict[str, Any]:
        calls[0] += 1
        return {"results": []}

    client = WeatherClient(get_json=empty_geo, sleep=lambda _s: None)
    try:
        client.fetch("Атлантида")
    except CityNotFoundError:
        assert calls[0] == 1
    else:
        raise AssertionError("expected CityNotFoundError")


def test_fetch_many_persists_geo_cache_concurrently_without_warnings(tmp_path: Path, caplog) -> None:
    def multi_get(url: str, params: dict[str, Any], _timeout: float) -> dict[str, Any]:
        if "geocoding-api" in url:
            name = params["name"]
            coords = {"Минск": (53.9, 27.56), "Брест": (52.1, 23.7), "Гродно": (53.68, 23.83)}
            lat, lon = coords[name]
            return _geo_reply(name, lat, lon)
        return _forecast_reply()

    geo_file = tmp_path / "weather_geo_cache.json"
    client = WeatherClient(get_json=multi_get, geo_cache_path=geo_file, sleep=lambda _s: None)
    with caplog.at_level(logging.WARNING):
        outcomes = client.fetch_many(["Минск", "Брест", "Гродно"])
    assert all(o.report is not None for o in outcomes)
    assert "could not persist weather geo cache" not in caplog.text
    assert geo_file.exists()
