"""Weather tool adapter exposing Open-Meteo forecasts to the LLM."""

from __future__ import annotations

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


def _parse_cities_arg(args: Mapping[str, Any]) -> list[str]:
    raw_cities = args.get("cities")
    if isinstance(raw_cities, str):
        items = [part.strip() for part in raw_cities.split(",") if part.strip()]
        if items:
            return items
    elif isinstance(raw_cities, list):
        items = [str(item).strip() for item in raw_cities if str(item).strip()]
        if items:
            return items
    single = args.get("city")
    if isinstance(single, str) and single.strip():
        return [single.strip()]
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
            "for one or more cities. Use for any weather question, umbrella/clothing "
            "advice, or comparing weather between cities."
        ),
        parameters={
            "type": "object",
            "properties": {
                "cities": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": (
                        "City names to check (e.g. ['Москва', 'Казань']). "
                        "Omit or leave empty to check the user's saved cities."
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
