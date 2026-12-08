"""Open-Meteo weather client with Russian city-name normalization (no API key)."""

from __future__ import annotations

import json
import logging
import re
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

log = logging.getLogger(__name__)

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
DEFAULT_TIMEOUT_S = 6.0
GetJson = Callable[[str, dict[str, Any], float], dict[str, Any]]

_CITY_ALIASES: dict[str, str] = {
    "питер": "Санкт-Петербург", "питере": "Санкт-Петербург",
    "спб": "Санкт-Петербург", "санкт петербург": "Санкт-Петербург",
    "санкт петербурге": "Санкт-Петербург",
    "мск": "Москва", "москва": "Москва", "москве": "Москва", "москву": "Москва",
    "екб": "Екатеринбург", "екатеринбурге": "Екатеринбург",
    "нск": "Новосибирск", "новосибирске": "Новосибирск",
    "нижний новгород": "Нижний Новгород", "нижнем новгороде": "Нижний Новгород",
    "ростов на дону": "Ростов-на-Дону", "ростове на дону": "Ростов-на-Дону",
    "давыд городок": "Давид-Городок", "давыд городке": "Давид-Городок",
}

_WMO_DESCRIPTIONS: dict[int, str] = {
    0: "ясно", 1: "преимущественно ясно", 2: "переменная облачность", 3: "пасмурно",
    45: "туман", 48: "туман",
    51: "морось", 53: "морось", 55: "сильная морось",
    56: "ледяная морось", 57: "ледяная морось",
    61: "небольшой дождь", 63: "дождь", 65: "сильный дождь",
    66: "ледяной дождь", 67: "ледяной дождь",
    71: "небольшой снег", 73: "снег", 75: "сильный снег", 77: "снежная крупа",
    80: "небольшой ливень", 81: "ливень", 82: "сильный ливень",
    85: "снегопад", 86: "сильный снегопад",
    95: "гроза", 96: "гроза с градом", 99: "сильная гроза с градом",
}

_PUNCT_RE = re.compile(r"[^\w\s-]+", re.UNICODE)
_SPACE_RE = re.compile(r"\s+")


class WeatherError(RuntimeError):
    """Raised when weather data cannot be fetched or parsed."""


class CityNotFoundError(WeatherError):
    """Raised when geocoding finds no matching place."""


@dataclass(frozen=True)
class GeoPlace:
    name: str
    latitude: float
    longitude: float
    country: str = ""


@dataclass(frozen=True)
class DayForecast:
    date: str
    weather_code: int
    description: str
    temp_min: int
    temp_max: int
    precip_prob: int | None
    wind_max_ms: int | None


@dataclass(frozen=True)
class WeatherReport:
    city: str
    temp_now: int
    feels_like: int
    weather_code: int
    description: str
    wind_ms: int
    today: DayForecast
    tomorrow: DayForecast | None


def describe_weather_code(code: int) -> str:
    """Return a concise Russian description for an Open-Meteo WMO code."""
    return _WMO_DESCRIPTIONS.get(int(code), "облачно")


def _clean_city_text(raw: str) -> str:
    text = _SPACE_RE.sub(" ", _PUNCT_RE.sub(" ", raw or "")).strip(" -")
    low = text.lower()
    for prefix in ("во ", "в "):
        if low.startswith(prefix):
            return text[len(prefix) :].strip()
    return text


def _stem(word: str) -> str:
    low = word.lower().replace("ё", "е")
    for suffix in ("е", "и", "у", "ю", "а", "я", "ом", "ем", "ой", "ей"):
        if len(low) > 4 and low.endswith(suffix):
            return low[: -len(suffix)]
    return low


def _inflection_candidates(city: str) -> list[str]:
    out: list[str] = []
    words = city.split()
    if len(words) == 1:
        w = words[0]
        low = w.lower()
        if len(w) > 3 and low.endswith("е"):
            stem = w[:-1]
            out.extend([stem, stem + "а", stem + "ь", stem + "я"])
        elif len(w) > 3 and low.endswith("и"):
            stem = w[:-1]
            out.extend([stem + "ь", stem + "а", stem])
        elif len(w) > 4 and low.endswith(("ом", "ем")):
            out.append(w[:-2])
    out.append(city)
    return out


def city_candidates(raw_city: str, saved_cities: Sequence[str] = ()) -> list[str]:
    """Build ordered city-name candidates, handling Russian cases and aliases."""
    cleaned = _clean_city_text(raw_city)
    if not cleaned:
        return []
    key = cleaned.lower().replace("ё", "е").replace("-", " ")
    candidates: list[str] = []

    def add(item: str) -> None:
        item = item.strip()
        if item and item not in candidates:
            candidates.append(item)

    if key in _CITY_ALIASES:
        add(_CITY_ALIASES[key])
    q_stem = _stem(cleaned)
    for saved in saved_cities:
        s_clean = saved.strip()
        if not s_clean:
            continue
        s_stem = _stem(s_clean)
        if len(q_stem) >= 4 and (
            s_stem == q_stem or s_stem.startswith(q_stem) or q_stem.startswith(s_stem)
        ):
            add(s_clean)
    for variant in _inflection_candidates(cleaned):
        add(variant)
    return candidates


def _default_get_json(url: str, params: dict[str, Any], timeout: float) -> dict[str, Any]:
    full_url = f"{url}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(
        full_url,
        headers={"Accept": "application/json", "User-Agent": "Friday2-Weather/1.0"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        raise WeatherError(f"weather request failed: {exc}") from exc
    if not isinstance(data, dict):
        raise WeatherError("unexpected weather payload type")
    return data


def _round_int(value: Any, default: int = 0) -> int:
    return default if value is None else int(round(float(value)))


def _opt_int(value: Any) -> int | None:
    return None if value is None else int(round(float(value)))


def _parse_day(daily: dict[str, Any], index: int) -> DayForecast | None:
    dates = daily.get("time") or []
    t_max = daily.get("temperature_2m_max") or []
    t_min = daily.get("temperature_2m_min") or []
    if index >= min(len(dates), len(t_max), len(t_min)):
        return None
    codes = daily.get("weather_code") or []
    precip = daily.get("precipitation_probability_max") or []
    wind = daily.get("wind_speed_10m_max") or []
    code = int(codes[index]) if index < len(codes) and codes[index] is not None else 2
    return DayForecast(
        date=str(dates[index]),
        weather_code=code,
        description=describe_weather_code(code),
        temp_min=_round_int(t_min[index]),
        temp_max=_round_int(t_max[index]),
        precip_prob=_opt_int(precip[index]) if index < len(precip) else None,
        wind_max_ms=_opt_int(wind[index]) if index < len(wind) else None,
    )


class WeatherClient:
    """Fetches current weather and 2-day forecast from Open-Meteo."""

    def __init__(
        self, *, get_json: GetJson = _default_get_json, timeout: float = DEFAULT_TIMEOUT_S
    ) -> None:
        self._get_json = get_json
        self._timeout = timeout
        self._lock = threading.Lock()
        self._geo_cache: dict[str, GeoPlace] = {}

    def resolve_city(self, raw_city: str, saved_cities: Sequence[str] = ()) -> GeoPlace:
        candidates = city_candidates(raw_city, saved_cities=saved_cities)
        if not candidates:
            raise CityNotFoundError("empty city name")
        for candidate in candidates:
            cache_key = candidate.lower()
            with self._lock:
                cached = self._geo_cache.get(cache_key)
            if cached is not None:
                return cached
            data = self._call(
                GEOCODING_URL,
                {"name": candidate, "count": 3, "language": "ru", "format": "json"},
            )
            results = data.get("results") or []
            if isinstance(results, list) and results:
                best = results[0]
                place = GeoPlace(
                    name=str(best.get("name") or candidate),
                    latitude=float(best["latitude"]),
                    longitude=float(best["longitude"]),
                    country=str(best.get("country") or ""),
                )
                with self._lock:
                    self._geo_cache[cache_key] = place
                    self._geo_cache[place.name.lower()] = place
                return place
        raise CityNotFoundError(f"city not found: {raw_city}")

    def fetch(self, raw_city: str, saved_cities: Sequence[str] = ()) -> WeatherReport:
        place = self.resolve_city(raw_city, saved_cities=saved_cities)
        data = self._call(
            FORECAST_URL,
            {
                "latitude": place.latitude,
                "longitude": place.longitude,
                "current": "temperature_2m,apparent_temperature,weather_code,wind_speed_10m",
                "daily": (
                    "weather_code,temperature_2m_max,temperature_2m_min,"
                    "precipitation_probability_max,wind_speed_10m_max"
                ),
                "wind_speed_unit": "ms",
                "timezone": "auto",
                "forecast_days": 2,
            },
        )
        current, daily = data.get("current"), data.get("daily")
        if not isinstance(current, dict) or not isinstance(daily, dict):
            raise WeatherError("missing current or daily forecast")
        today = _parse_day(daily, 0)
        if today is None:
            raise WeatherError("missing today forecast")
        code = int(current.get("weather_code", today.weather_code))
        return WeatherReport(
            city=place.name,
            temp_now=_round_int(current.get("temperature_2m")),
            feels_like=_round_int(current.get("apparent_temperature")),
            weather_code=code,
            description=describe_weather_code(code),
            wind_ms=_round_int(current.get("wind_speed_10m")),
            today=today,
            tomorrow=_parse_day(daily, 1),
        )

    def _call(self, url: str, params: dict[str, Any]) -> dict[str, Any]:
        try:
            return self._get_json(url, params, self._timeout)
        except WeatherError:
            raise
        except Exception as exc:
            raise WeatherError(f"weather request failed: {exc}") from exc


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    target = " ".join(sys.argv[1:]).strip() or "Минск"
    rep = WeatherClient().fetch(target)
    log.info(
        "%s: %+d C (feels %+d C), %s, wind %d m/s | today %+d..%+d C",
        rep.city, rep.temp_now, rep.feels_like, rep.description,
        rep.wind_ms, rep.today.temp_min, rep.today.temp_max,
    )
