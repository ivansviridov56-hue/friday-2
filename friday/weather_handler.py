"""Glue: weather / daily-summary / follow-up phrase -> Open-Meteo -> spoken CommandReply."""
from __future__ import annotations

import logging
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from friday.assistant import CommandReply
from friday.weather_client import (
    CityFetchOutcome,
    CityNotFoundError,
    NetworkWeatherError,
    RateLimitError,
    WeatherError,
    WeatherReport,
)
from friday.weather_format import (
    MAX_FORECAST_HORIZON_DAYS,
    format_summary,
    format_summary_head,
    format_weather,
)
from friday.weather_request import (
    WeatherFollowup,
    WeatherQuery,
    parse_weather_followup,
    parse_weather_request,
)

log = logging.getLogger(__name__)

Handler = Callable[[str], CommandReply | None]

FOLLOWUP_TTL_S = 150.0
_FETCH_FAILED = "Не получилось узнать погоду, попробуй чуть позже."
_NETWORK_FAILED = "Не получилось связаться со службой погоды, проверь интернет."
_RATE_LIMITED = "Сервис погоды временно ограничил запросы, попробуй чуть позже."
_SUMMARY_FETCH_FAILED = "Не получилось загрузить погоду."
_CITIES_NOT_FOUND = "Не нашла указанные города в прогнозе."


class WeatherFetcher(Protocol):
    def fetch(
        self, raw_city: str, saved_cities: Sequence[str] = ()
    ) -> WeatherReport: ...


@dataclass(frozen=True)
class _WeatherContext:
    city: str | None
    horizon: str
    day_offset: int | None
    updated_at: float


def _fetch_outcomes(
    client: WeatherFetcher,
    targets: Sequence[str],
    saved: Sequence[str],
    aliases: Mapping[str, str],
) -> list[CityFetchOutcome]:
    fetch_many = getattr(client, "fetch_many", None)
    if callable(fetch_many):
        try:
            return list(fetch_many(targets, saved_cities=saved, aliases=aliases))
        except TypeError:
            return list(fetch_many(targets, saved_cities=saved))
    outcomes: list[CityFetchOutcome] = []
    for target in targets:
        try:
            try:
                rep = client.fetch(target, saved_cities=saved, aliases=aliases)  # type: ignore[call-arg]
            except TypeError:
                rep = client.fetch(target, saved_cities=saved)
            outcomes.append(CityFetchOutcome(target, report=rep))
        except WeatherError as exc:
            outcomes.append(CityFetchOutcome(target, error=exc))
        except Exception as exc:
            log.error("unexpected weather error: %s", type(exc).__name__)
            outcomes.append(CityFetchOutcome(target, error=WeatherError(str(exc))))
    return outcomes


def _partial_miss_note(misses: Sequence[str]) -> str:
    if not misses:
        return ""
    if len(misses) == 1:
        city = misses[0]
        return f" По городу {city} данные не получила."
    joined = ", ".join(misses)
    return f" По следующим городам данные не получила: {joined}."


def _error_reply(outcomes: Sequence[CityFetchOutcome], targets: Sequence[str]) -> str:
    errors = [o.error for o in outcomes if o.error is not None]
    if any(isinstance(e, RateLimitError) for e in errors):
        return _RATE_LIMITED
    not_found = [o.target for o in outcomes if isinstance(o.error, CityNotFoundError)]
    if len(targets) == 1 and not_found:
        return f"Не нашла город {targets[0]}."
    if not_found and len(not_found) == len(errors):
        return _CITIES_NOT_FOUND
    if any(isinstance(e, NetworkWeatherError) for e in errors):
        return _NETWORK_FAILED
    return _FETCH_FAILED


def _answer_summary(
    client: WeatherFetcher,
    query: WeatherQuery,
    cities: tuple[str, ...],
    aliases: Mapping[str, str],
    now_dt: datetime | None,
) -> CommandReply:
    if not cities:
        text = format_summary((), now=now_dt, explicit_morning=query.explicit_morning)
        return CommandReply(text, spoken=True)
    outcomes = _fetch_outcomes(client, cities, cities, aliases)
    reports = [o.report for o in outcomes if o.report is not None]
    if reports:
        text = format_summary(reports, now=now_dt, explicit_morning=query.explicit_morning)
        misses = [o.target for o in outcomes if o.report is None]
        return CommandReply(text + _partial_miss_note(misses), spoken=True)
    head = format_summary_head(now=now_dt, explicit_morning=query.explicit_morning)
    errors = [o.error for o in outcomes if o.error is not None]
    tail = _RATE_LIMITED if any(isinstance(e, RateLimitError) for e in errors) else _SUMMARY_FETCH_FAILED
    return CommandReply(f"{head} {tail}", spoken=True)


def _answer_weather(
    client: WeatherFetcher,
    query: WeatherQuery,
    cities: tuple[str, ...],
    aliases: Mapping[str, str],
) -> CommandReply:
    if query.day_offset is not None and query.day_offset > MAX_FORECAST_HORIZON_DAYS:
        return CommandReply(
            format_weather((), query.horizon, day_offset=query.day_offset),
            spoken=True,
        )
    targets = (query.city,) if query.city else cities
    if not targets:
        return CommandReply(format_weather((), query.horizon), spoken=True)
    outcomes = _fetch_outcomes(client, targets, cities, aliases)
    reports = [o.report for o in outcomes if o.report is not None]
    if reports:
        text = format_weather(reports, query.horizon, day_offset=query.day_offset)
        misses = [o.target for o in outcomes if o.report is None]
        if misses:
            text += _partial_miss_note(misses)
        return CommandReply(text, spoken=True)
    for o in outcomes:
        if o.error is not None:
            log.warning("weather failed: %s", type(o.error).__name__)
    return CommandReply(_error_reply(outcomes, targets), spoken=True)


def _apply_followup(
    followup: WeatherFollowup, ctx: _WeatherContext
) -> WeatherQuery:
    city = followup.city if followup.city is not None else ctx.city
    horizon = followup.horizon if followup.horizon is not None else ctx.horizon
    day_offset = (
        followup.day_offset
        if followup.horizon is not None
        else ctx.day_offset
    )
    return WeatherQuery(
        kind="weather",
        horizon=horizon,
        city=city,
        explicit_morning=False,
        day_offset=day_offset,
        is_followup=True,
    )


def make_weather_handler(
    client: WeatherFetcher,
    saved_cities: Callable[[], Sequence[str]] = lambda: (),
    now: Callable[[], datetime] | None = None,
    *,
    aliases: Callable[[], Mapping[str, str]] = lambda: {},
    clock: Callable[[], float] = time.monotonic,
    followup_ttl_s: float = FOLLOWUP_TTL_S,
) -> Handler:
    """Create a command-chain handler for weather, follow-ups and daily summary."""
    last_ctx: list[_WeatherContext | None] = [None]

    def handle(text: str) -> CommandReply | None:
        ts = clock()
        query = parse_weather_request(text)
        if query is None:
            ctx = last_ctx[0]
            if ctx is None or (ts - ctx.updated_at) > followup_ttl_s:
                return None
            followup = parse_weather_followup(text)
            if followup is None:
                return None
            query = _apply_followup(followup, ctx)
            log.info("weather follow-up matched (horizon=%s)", query.horizon)

        cities = tuple(saved_cities())
        alias_map = dict(aliases())
        if query.kind == "summary":
            now_dt = now() if now is not None else None
            last_ctx[0] = _WeatherContext(
                city=None, horizon="now", day_offset=None, updated_at=ts
            )
            return _answer_summary(client, query, cities, alias_map, now_dt)

        last_ctx[0] = _WeatherContext(
            city=query.city,
            horizon=query.horizon,
            day_offset=query.day_offset,
            updated_at=ts,
        )
        return _answer_weather(client, query, cities, alias_map)

    return handle
