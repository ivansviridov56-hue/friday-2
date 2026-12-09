"""Data models, exceptions, WMO descriptions and safe numeric parsers for weather."""
from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from typing import Any

log = logging.getLogger(__name__)

UNKNOWN_WEATHER_TEXT = "без точных данных о явлении"

_WMO_DESCRIPTIONS: dict[int, str] = {
    0: "ясно",
    1: "преимущественно ясно",
    2: "переменная облачность",
    3: "пасмурно",
    45: "туман",
    48: "туман",
    51: "морось",
    53: "морось",
    55: "сильная морось",
    56: "ледяная морось",
    57: "ледяная морось",
    61: "небольшой дождь",
    63: "дождь",
    65: "сильный дождь",
    66: "ледяной дождь",
    67: "ледяной дождь",
    71: "небольшой снег",
    73: "снег",
    75: "сильный снег",
    77: "снежная крупа",
    80: "небольшой ливень",
    81: "ливень",
    82: "сильный ливень",
    85: "снегопад",
    86: "сильный снегопад",
    95: "гроза",
    96: "гроза с градом",
    99: "сильная гроза с градом",
}


class WeatherError(RuntimeError):
    """Raised when weather data cannot be fetched or parsed."""


class CityNotFoundError(WeatherError):
    """Raised when geocoding finds no matching place."""


class RateLimitError(WeatherError):
    """Raised when Open-Meteo responds with HTTP 429."""


class NetworkWeatherError(WeatherError):
    """Raised on transient network, timeout, or 5xx HTTP errors."""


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
    days: tuple[DayForecast, ...] = ()


@dataclass(frozen=True)
class CityFetchOutcome:
    target: str
    report: WeatherReport | None = None
    error: WeatherError | None = None


def describe_weather_code(code: int) -> str:
    """Return a concise Russian description for an Open-Meteo WMO code."""
    desc = _WMO_DESCRIPTIONS.get(int(code))
    if desc is None:
        log.warning("unknown WMO weather code: %s", code)
        return UNKNOWN_WEATHER_TEXT
    return desc


def round_half_away(value: Any, default: int = 0) -> int:
    """Round floats half-away-from-zero and normalize -0 to 0."""
    if value is None or isinstance(value, bool):
        return default
    try:
        x = float(value)
    except (TypeError, ValueError):
        return default
    if math.isnan(x) or math.isinf(x):
        return default
    rounded = int(math.floor(x + 0.5)) if x >= 0 else -int(math.floor(-x + 0.5))
    return 0 if rounded == 0 else rounded


def opt_round_int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        x = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(x) or math.isinf(x):
        return None
    return round_half_away(x)


def safe_int(value: Any, default: int) -> int:
    if value is None or isinstance(value, bool):
        return default
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def safe_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        x = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(x) or math.isinf(x):
        return None
    return x


def parse_day_forecast(daily: dict[str, Any], index: int) -> DayForecast | None:
    dates = daily.get("time") or []
    t_max = daily.get("temperature_2m_max") or []
    t_min = daily.get("temperature_2m_min") or []
    if not all(isinstance(seq, list) for seq in (dates, t_max, t_min)):
        return None
    if index >= min(len(dates), len(t_max), len(t_min)):
        return None
    codes = daily.get("weather_code") or []
    precip = daily.get("precipitation_probability_max") or []
    wind = daily.get("wind_speed_10m_max") or []
    raw_code = codes[index] if isinstance(codes, list) and index < len(codes) else None
    code = safe_int(raw_code, -1)
    desc = (
        describe_weather_code(code)
        if raw_code is not None and code >= 0
        else UNKNOWN_WEATHER_TEXT
    )
    return DayForecast(
        date=str(dates[index]),
        weather_code=code if code >= 0 else 2,
        description=desc,
        temp_min=round_half_away(t_min[index]),
        temp_max=round_half_away(t_max[index]),
        precip_prob=(
            opt_round_int(precip[index])
            if isinstance(precip, list) and index < len(precip)
            else None
        ),
        wind_max_ms=(
            opt_round_int(wind[index])
            if isinstance(wind, list) and index < len(wind)
            else None
        ),
    )

import json
import os
import threading
from pathlib import Path

_GEO_SAVE_LOCK = threading.Lock()

MAX_GEO_CACHE_ENTRIES = 500


def load_geo_cache(path: Path | None) -> dict[str, GeoPlace]:
    if path is None:
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, OSError, ValueError):
        return {}
    if not isinstance(raw, dict):
        return {}
    loaded: dict[str, GeoPlace] = {}
    for key, item in raw.items():
        if not isinstance(key, str) or not isinstance(item, dict):
            continue
        lat, lon, name = safe_float(item.get("latitude")), safe_float(item.get("longitude")), item.get("name")
        if lat is None or lon is None or not isinstance(name, str) or not name:
            continue
        loaded[key] = GeoPlace(name, lat, lon, str(item.get("country") or ""))
    return loaded


def save_geo_cache(path: Path | None, snapshot: dict[str, GeoPlace]) -> None:
    if path is None:
        return
    try:
        items = list(snapshot.items())[-MAX_GEO_CACHE_ENTRIES:]
        payload = {
            k: {"name": v.name, "latitude": v.latitude, "longitude": v.longitude, "country": v.country}
            for k, v in items
        }
        body = json.dumps(payload, ensure_ascii=False, indent=2)
        with _GEO_SAVE_LOCK:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_name(f"{path.stem}.{threading.get_ident()}.tmp")
            tmp.write_text(body, encoding="utf-8")
            os.replace(tmp, path)
    except OSError as exc:
        log.warning("could not persist weather geo cache: %s", exc)
