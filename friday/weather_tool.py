"""Weather tool adapter exposing Open-Meteo forecasts to the LLM."""

from __future__ import annotations

import logging
import re
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from friday.llm_tools import ToolSpec
from friday.weather_client import (
    CityNotFoundError,
    NetworkWeatherError,
    RateLimitError,
    WeatherClient,
    WeatherError,
)
from friday.weather_format import MAX_FORECAST_HORIZON_DAYS, format_weather

log = logging.getLogger(__name__)
_CITY_SPLIT_RE = re.compile(r"\s*,\s*|\s+и\s+")

_VALID_HORIZONS = frozenset(
    {
        "now",
        "today",
        "tomorrow",
        "day_after",
        "in_days",
        "weekend",
        "week",
        "precip",
        "precip_tomorrow",
        "precip_day_after",
        "precip_in_days",
        "precip_weekend",
        "precip_week",
    }
)


def _split_city_text(raw: str) -> list[str]:
    return [part.strip() for part in _CITY_SPLIT_RE.split(raw.strip()) if part.strip()]


def _parse_cities_arg(args: Mapping[str, Any]) -> list[str]:
    raw_cities = args.get("cities")
    if isinstance(raw_cities, str):
        items = _split_city_text(raw_cities)
        if items:
            return items
    elif isinstance(raw_cities, list):
        items: list[str] = []
        for item in raw_cities:
            items.extend(_split_city_text(str(item)))
        if items:
            return items
    single = args.get("city")
    if isinstance(single, str) and single.strip():
        return _split_city_text(single)
    return []


def _normalize_horizon(raw_horizon: Any, raw_offset: Any) -> tuple[str, int | None]:
    day_offset: int | None = None
    if isinstance(raw_offset, int) and not isinstance(raw_offset, bool):
        day_offset = raw_offset
    elif isinstance(raw_offset, str) and raw_offset.strip().isdigit():
        day_offset = int(raw_offset.strip())

    horizon = str(raw_horizon).strip() if raw_horizon is not None else "today"
    if horizon not in _VALID_HORIZONS:
        horizon = "today"

    if day_offset is not None:
        if day_offset < 0:
            day_offset = 0
        elif day_offset > MAX_FORECAST_HORIZON_DAYS:
            return "in_days", day_offset
        elif horizon in ("today", "now") and day_offset > 0:
            if day_offset == 1:
                horizon = "tomorrow"
            elif day_offset == 2:
                horizon = "day_after"
            else:
                horizon = "in_days"
    return horizon, day_offset


def make_weather_tool(
    client: WeatherClient,
    *,
    saved_cities: Callable[[], Sequence[str]] = lambda: (),
    aliases: Callable[[], Mapping[str, str]] = lambda: {},
) -> ToolSpec:
    """Create the `get_weather` tool backed by the shared WeatherClient."""

    def handle(args: dict[str, Any]) -> str:
        horizon, day_offset = _normalize_horizon(args.get("horizon"), args.get("day_offset"))
        if day_offset is not None and day_offset > MAX_FORECAST_HORIZON_DAYS:
            return format_weather((), "in_days", day_offset=day_offset)

        saved = tuple(saved_cities())
        requested = _parse_cities_arg(args)
        targets = tuple(requested) if requested else saved
        if not targets:
            return "Не указан город и нет сохранённых городов. Спроси у пользователя город."

        alias_map = dict(aliases())
        try:
            outcomes = list(
                client.fetch_many(targets, saved_cities=saved, aliases=alias_map)
            )
        except WeatherError as exc:
            return f"Не удалось получить погоду: {exc}"

        reports = [o.report for o in outcomes if o.report is not None]
        log.info("weather_tool: %d target(s), %d report(s)", len(targets), len(reports))
        if reports:
            text = format_weather(reports, horizon, day_offset=day_offset)
            misses = [o.target for o in outcomes if o.report is None]
            if misses:
                text += f" По городам без ответа: {', '.join(misses)}."
            return text

        errors = [o.error for o in outcomes if o.error is not None]
        if any(isinstance(e, RateLimitError) for e in errors):
            return "Сервис погоды временно ограничил запросы."
        not_found = [o.target for o in outcomes if isinstance(o.error, CityNotFoundError)]
        if len(targets) == 1 and not_found:
            return f"Не удалось найти город {targets[0]}."
        if not_found and len(not_found) == len(errors):
            return f"Не удалось найти города: {', '.join(not_found)}."
        if any(isinstance(e, NetworkWeatherError) for e in errors):
            return "Не удалось связаться со службой погоды."
        return "Не удалось получить прогноз погоды."

    return ToolSpec(
        name="get_weather",
        description=(
            "Get real weather data (current conditions and up to 7-day forecast) "
            "for one or more cities. Use it only when the user asks about the actual "
            "weather now or in the next days (including umbrella/clothing advice or "
            "comparing cities). Do NOT use it for general knowledge, climate or "
            "typical-temperature questions (for example, how cold it can get in winter): "
            "answer those yourself."
        ),
        parameters={
            "type": "object",
            "properties": {
                "cities": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": (
                        "Nominative city names in Russian or English, one city per item "
                        "(e.g. ['Москва', 'Санкт-Петербург']). Omit or leave empty for saved cities."
                    ),
                },
                "horizon": {
                    "type": "string",
                    "enum": ["now", "today", "tomorrow", "day_after", "in_days", "weekend", "week"],
                    "description": "Forecast horizon. Defaults to 'today'.",
                },
                "day_offset": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 7,
                    "description": "Days from today (0=today, 1=tomorrow, up to 7).",
                },
            },
        },
        handler=handle,
    )
