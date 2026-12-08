"""Glue: weather / daily-summary phrase -> Open-Meteo -> spoken CommandReply."""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from datetime import datetime
from typing import Protocol

from friday.assistant import CommandReply
from friday.weather_client import CityNotFoundError, WeatherError, WeatherReport
from friday.weather_format import format_summary, format_summary_head, format_weather
from friday.weather_request import WeatherQuery, parse_weather_request

log = logging.getLogger(__name__)

Handler = Callable[[str], CommandReply | None]

_FETCH_FAILED = "Не получилось узнать погоду, попробуй чуть позже."
_SUMMARY_FETCH_FAILED = "Не получилось загрузить погоду."
_CITIES_NOT_FOUND = "Не нашла указанные города в прогнозе."


class WeatherFetcher(Protocol):
    def fetch(
        self, raw_city: str, saved_cities: Sequence[str] = ()
    ) -> WeatherReport: ...


def _fetch_all(
    client: WeatherFetcher,
    targets: Sequence[str],
    saved: Sequence[str],
) -> tuple[list[WeatherReport], list[str], bool]:
    reports: list[WeatherReport] = []
    not_found: list[str] = []
    had_error = False
    for target in targets:
        try:
            reports.append(client.fetch(target, saved_cities=saved))
        except CityNotFoundError:
            log.warning("weather city not found: %s", target)
            not_found.append(target)
        except WeatherError as exc:
            log.warning("weather fetch failed for %s: %s", target, exc)
            had_error = True
        except Exception:
            log.exception("unexpected weather error for %s", target)
            had_error = True
    return reports, not_found, had_error


def _answer_summary(
    client: WeatherFetcher,
    query: WeatherQuery,
    cities: tuple[str, ...],
    now_dt: datetime | None,
) -> CommandReply:
    if not cities:
        text = format_summary(
            (), now=now_dt, explicit_morning=query.explicit_morning
        )
        return CommandReply(text, spoken=True)
    reports, _not_found, _had_error = _fetch_all(client, cities, cities)
    if reports:
        text = format_summary(
            reports, now=now_dt, explicit_morning=query.explicit_morning
        )
        return CommandReply(text, spoken=True)
    head = format_summary_head(now=now_dt, explicit_morning=query.explicit_morning)
    return CommandReply(f"{head} {_SUMMARY_FETCH_FAILED}", spoken=True)


def _answer_weather(
    client: WeatherFetcher,
    query: WeatherQuery,
    cities: tuple[str, ...],
) -> CommandReply:
    targets = (query.city,) if query.city else cities
    if not targets:
        return CommandReply(format_weather((), query.horizon), spoken=True)
    reports, not_found, had_error = _fetch_all(client, targets, cities)
    if reports:
        return CommandReply(format_weather(reports, query.horizon), spoken=True)
    if len(targets) == 1 and not_found:
        return CommandReply(f"Не нашла город {targets[0]}.", spoken=True)
    if not_found and not had_error:
        return CommandReply(_CITIES_NOT_FOUND, spoken=True)
    return CommandReply(_FETCH_FAILED, spoken=True)


def make_weather_handler(
    client: WeatherFetcher,
    saved_cities: Callable[[], Sequence[str]] = lambda: (),
    now: Callable[[], datetime] | None = None,
) -> Handler:
    """Create a command-chain handler for weather and daily summary requests."""

    def handle(text: str) -> CommandReply | None:
        query = parse_weather_request(text)
        if query is None:
            return None
        cities = tuple(saved_cities())
        if query.kind == "summary":
            now_dt = now() if now is not None else None
            return _answer_summary(client, query, cities, now_dt)
        return _answer_weather(client, query, cities)

    return handle
