"""Tests for Open-Meteo weather client and Russian city normalization."""

from __future__ import annotations

from typing import Any

from friday.weather_client import (
    CityNotFoundError,
    WeatherClient,
    WeatherError,
    city_candidates,
    describe_weather_code,
)


def _geo_reply(name: str, lat: float = 53.9, lon: float = 27.56) -> dict[str, Any]:
    return {
        "results": [
            {"name": name, "latitude": lat, "longitude": lon, "country": "Беларусь"}
        ]
    }


def _forecast_reply() -> dict[str, Any]:
    return {
        "current": {
            "temperature_2m": 1.4,
            "apparent_temperature": -2.6,
            "weather_code": 71,
            "wind_speed_10m": 4.3,
        },
        "daily": {
            "time": ["2026-12-08", "2026-12-09"],
            "weather_code": [73, 2],
            "temperature_2m_max": [1.7, 0.4],
            "temperature_2m_min": [-0.0, -3.6],
            "precipitation_probability_max": [95, 20],
            "wind_speed_10m_max": [5.4, 3.1],
        },
    }


def test_describe_weather_code_covers_common_and_unknown() -> None:
    assert describe_weather_code(0) == "ясно"
    assert describe_weather_code(3) == "пасмурно"
    assert describe_weather_code(61) == "небольшой дождь"
    assert describe_weather_code(71) == "небольшой снег"
    assert describe_weather_code(95) == "гроза"
    assert describe_weather_code(999) == "облачно"


def test_city_candidates_handles_aliases_saved_cities_and_cases() -> None:
    assert city_candidates("Питере")[0] == "Санкт-Петербург"
    assert city_candidates("спб")[0] == "Санкт-Петербург"
    assert city_candidates("в Москве?")[0] == "Москва"
    assert city_candidates("Минске", saved_cities=("Москва", "Минск"))[0] == "Минск"
    assert city_candidates("Мозыре", saved_cities=("Мозырь",))[0] == "Мозырь"
    assert "Казань" in city_candidates("Казани")
    assert "Брест" in city_candidates("Бресте")
    assert "Сочи" in city_candidates("Сочи")
    assert city_candidates("   ") == []


def test_weather_client_fetches_parses_and_caches_geocode() -> None:
    calls: list[tuple[str, dict[str, Any]]] = []

    def fake_get(url: str, params: dict[str, Any], _timeout: float) -> dict[str, Any]:
        calls.append((url, params))
        if "geocoding-api" in url:
            if params["name"] == "Минске":
                return {"results": []}
            if params["name"] == "Минск":
                return _geo_reply("Минск")
            return {"results": []}
        return _forecast_reply()

    client = WeatherClient(get_json=fake_get)
    report = client.fetch("в Минске")
    assert report.city == "Минск"
    assert report.temp_now == 1
    assert report.feels_like == -3
    assert report.description == "небольшой снег"
    assert report.wind_ms == 4
    assert report.today.temp_min == 0
    assert report.today.temp_max == 2
    assert report.today.precip_prob == 95
    assert report.today.description == "снег"
    assert report.tomorrow is not None
    assert report.tomorrow.temp_min == -4
    assert report.tomorrow.temp_max == 0
    assert report.tomorrow.description == "переменная облачность"

    geo_calls_first = sum(1 for u, _ in calls if "geocoding-api" in u)
    client.fetch("Минск")
    geo_calls_second = sum(1 for u, _ in calls if "geocoding-api" in u)
    assert geo_calls_second == geo_calls_first  # cached by resolved city


def test_weather_client_raises_city_not_found_and_weather_error() -> None:
    def empty_geo(url: str, _params: dict[str, Any], _timeout: float) -> dict[str, Any]:
        if "geocoding-api" in url:
            return {"results": []}
        return _forecast_reply()

    client = WeatherClient(get_json=empty_geo)
    try:
        client.fetch("НесуществующийГород")
    except CityNotFoundError:
        pass
    else:
        raise AssertionError("expected CityNotFoundError")

    def broken_net(_url: str, _params: dict[str, Any], _timeout: float) -> dict[str, Any]:
        raise OSError("network down")

    broken = WeatherClient(get_json=broken_net)
    try:
        broken.fetch("Минск")
    except WeatherError:
        pass
    else:
        raise AssertionError("expected WeatherError")


def test_city_candidates_maps_davyd_gorodok_spelling() -> None:
    assert city_candidates("Давыд-Городок")[0] == "Давид-Городок"
