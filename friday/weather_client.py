"""Open-Meteo weather client with caching, retries and parallel fetching."""
from __future__ import annotations

import concurrent.futures
import json
import logging
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from friday.weather_morph import city_candidates
from friday.weather_types import (
    UNKNOWN_WEATHER_TEXT,
    CityFetchOutcome,
    CityNotFoundError,
    DayForecast,
    GeoPlace,
    NetworkWeatherError,
    RateLimitError,
    WeatherError,
    WeatherReport,
    describe_weather_code,
    load_geo_cache,
    parse_day_forecast,
    round_half_away,
    safe_float,
    safe_int,
    save_geo_cache,
)

log = logging.getLogger(__name__)

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
DEFAULT_TIMEOUT_S = 6.0
DEFAULT_DEADLINE_S = 8.0
FORECAST_CACHE_TTL_S = 600.0
FORECAST_DAYS = 8
DEFAULT_GEO_CACHE_PATH = (
    Path(__file__).resolve().parent.parent / "data" / "weather_geo_cache.json"
)
GetJson = Callable[[str, dict[str, Any], float], dict[str, Any]]

__all__ = [
    "CityFetchOutcome", "CityNotFoundError", "DEFAULT_DEADLINE_S",
    "DEFAULT_GEO_CACHE_PATH", "DEFAULT_TIMEOUT_S", "DayForecast",
    "FORECAST_CACHE_TTL_S", "FORECAST_DAYS", "FORECAST_URL", "GEOCODING_URL",
    "GeoPlace", "GetJson", "NetworkWeatherError", "RateLimitError",
    "UNKNOWN_WEATHER_TEXT", "WeatherClient", "WeatherError", "WeatherReport",
    "city_candidates", "describe_weather_code",
]


def _default_get_json(url: str, params: dict[str, Any], timeout: float) -> dict[str, Any]:
    full_url = f"{url}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(
        full_url,
        headers={"Accept": "application/json", "User-Agent": "Friday2-Weather/1.1"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 429:
            raise RateLimitError("weather API rate limited (429)") from exc
        if 500 <= exc.code < 600:
            raise NetworkWeatherError(f"weather server error: HTTP {exc.code}") from exc
        raise WeatherError(f"weather HTTP error: {exc.code}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise NetworkWeatherError(f"weather network failed: {exc}") from exc
    except ValueError as exc:
        raise WeatherError(f"invalid weather JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise WeatherError("unexpected weather payload type")
    return data


class WeatherClient:
    """Fetches current weather and multi-day forecast from Open-Meteo."""

    def __init__(
        self,
        *,
        get_json: GetJson = _default_get_json,
        timeout: float = DEFAULT_TIMEOUT_S,
        geo_cache_path: Path | None = None,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        retry_delay_s: float = 0.25,
    ) -> None:
        self._get_json = get_json
        self._timeout = timeout
        self._geo_cache_path = geo_cache_path
        self._clock = clock
        self._sleep = sleep
        self._retry_delay_s = retry_delay_s
        self._lock = threading.Lock()
        self._geo_cache: dict[str, GeoPlace] = load_geo_cache(geo_cache_path)
        self._forecast_cache: dict[tuple[float, float], tuple[float, WeatherReport]] = {}

    def resolve_city(
        self,
        raw_city: str,
        saved_cities: Sequence[str] = (),
        aliases: Mapping[str, str] | None = None,
    ) -> GeoPlace:
        candidates = city_candidates(raw_city, saved_cities=saved_cities, aliases=aliases)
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
                if not isinstance(best, dict):
                    raise WeatherError("invalid geocoding item")
                lat, lon = safe_float(best.get("latitude")), safe_float(best.get("longitude"))
                if lat is None or lon is None:
                    raise WeatherError("missing geocoding coordinates")
                place = GeoPlace(
                    name=str(best.get("name") or candidate),
                    latitude=lat,
                    longitude=lon,
                    country=str(best.get("country") or ""),
                )
                with self._lock:
                    self._geo_cache[cache_key] = place
                    self._geo_cache[place.name.lower()] = place
                    snapshot = dict(self._geo_cache)
                save_geo_cache(self._geo_cache_path, snapshot)
                return place
        raise CityNotFoundError(f"city not found: {raw_city}")

    def fetch(
        self,
        raw_city: str,
        saved_cities: Sequence[str] = (),
        aliases: Mapping[str, str] | None = None,
    ) -> WeatherReport:
        place = self.resolve_city(raw_city, saved_cities=saved_cities, aliases=aliases)
        coord_key = (round(place.latitude, 4), round(place.longitude, 4))
        now = self._clock()
        with self._lock:
            cached = self._forecast_cache.get(coord_key)
            if cached is not None and (now - cached[0]) <= FORECAST_CACHE_TTL_S:
                return cached[1]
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
                "forecast_days": FORECAST_DAYS,
            },
        )
        current, daily = data.get("current"), data.get("daily")
        if not isinstance(current, dict) or not isinstance(daily, dict):
            raise WeatherError("missing current or daily forecast")
        days = tuple(
            day for i in range(FORECAST_DAYS) if (day := parse_day_forecast(daily, i)) is not None
        )
        if not days:
            raise WeatherError("missing today forecast")
        today = days[0]
        raw_code = current.get("weather_code")
        code = safe_int(raw_code, today.weather_code)
        desc = describe_weather_code(code) if raw_code is not None else today.description
        report = WeatherReport(
            city=place.name,
            temp_now=round_half_away(current.get("temperature_2m")),
            feels_like=round_half_away(current.get("apparent_temperature")),
            weather_code=code,
            description=desc,
            wind_ms=round_half_away(current.get("wind_speed_10m")),
            today=today,
            tomorrow=days[1] if len(days) > 1 else None,
            days=days,
        )
        with self._lock:
            self._forecast_cache[coord_key] = (self._clock(), report)
        return report

    def fetch_many(
        self,
        targets: Sequence[str],
        saved_cities: Sequence[str] = (),
        aliases: Mapping[str, str] | None = None,
        *,
        deadline_s: float = DEFAULT_DEADLINE_S,
    ) -> list[CityFetchOutcome]:
        """Fetch multiple cities concurrently within an overall deadline."""
        if not targets:
            return []
        if len(targets) == 1:
            target = targets[0]
            try:
                return [CityFetchOutcome(target, report=self.fetch(target, saved_cities, aliases))]
            except WeatherError as exc:
                return [CityFetchOutcome(target, error=exc)]
            except Exception as exc:
                return [CityFetchOutcome(target, error=WeatherError(str(exc)))]
        pool = concurrent.futures.ThreadPoolExecutor(max_workers=min(4, len(targets)))
        futures = {
            pool.submit(self.fetch, target, saved_cities, aliases): idx
            for idx, target in enumerate(targets)
        }
        try:
            done, not_done = concurrent.futures.wait(futures, timeout=deadline_s)
        finally:
            pool.shutdown(wait=False, cancel_futures=True)
        outcomes: list[CityFetchOutcome | None] = [None] * len(targets)
        for fut in done:
            idx = futures[fut]
            try:
                outcomes[idx] = CityFetchOutcome(targets[idx], report=fut.result())
            except WeatherError as exc:
                outcomes[idx] = CityFetchOutcome(targets[idx], error=exc)
            except Exception as exc:
                outcomes[idx] = CityFetchOutcome(targets[idx], error=WeatherError(str(exc)))
        for fut in not_done:
            idx = futures[fut]
            fut.cancel()
            outcomes[idx] = CityFetchOutcome(
                targets[idx], error=NetworkWeatherError("weather deadline exceeded")
            )
        return [o for o in outcomes if o is not None]

    def _call(self, url: str, params: dict[str, Any]) -> dict[str, Any]:
        for attempt in range(2):
            try:
                return self._get_json(url, params, self._timeout)
            except (NetworkWeatherError, RateLimitError) as exc:
                if attempt == 0:
                    log.warning("weather retry after %s", type(exc).__name__)
                    if self._retry_delay_s > 0:
                        self._sleep(self._retry_delay_s)
                    continue
                raise
            except WeatherError:
                raise
            except Exception as exc:
                if attempt == 0:
                    log.warning("weather retry after unexpected error: %s", type(exc).__name__)
                    if self._retry_delay_s > 0:
                        self._sleep(self._retry_delay_s)
                    continue
                raise WeatherError(f"weather request failed: {exc}") from exc
        raise WeatherError("weather request failed")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    target = " ".join(sys.argv[1:]).strip() or "Минск"
    rep = WeatherClient().fetch(target)
    log.info(
        "%s: %+d C (feels %+d C), %s, wind %d m/s | today %+d..%+d C",
        rep.city, rep.temp_now, rep.feels_like, rep.description,
        rep.wind_ms, rep.today.temp_min, rep.today.temp_max,
    )
