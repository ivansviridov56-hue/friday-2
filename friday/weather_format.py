"""Concise Russian text/TTS formatting for weather reports, horizons and summary."""
from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime

from friday.weather_client import DayForecast, WeatherReport
from friday.weather_morph import city_prepositional, prep_in

MAX_FORECAST_HORIZON_DAYS = 7

_WEEKDAYS = ("понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье")
_WEEKDAYS_ACC = ("в понедельник", "во вторник", "в среду", "в четверг", "в пятницу", "в субботу", "в воскресенье")
_MONTHS_GEN = (
    "", "января", "февраля", "марта", "апреля", "мая", "июня",
    "июля", "августа", "сентября", "октября", "ноября", "декабря",
)
_PRECIP_CODES = frozenset(range(51, 100))


def _where(city: str) -> str:
    return f"{prep_in(city)} {city_prepositional(city)}"


def _cap(text: str) -> str:
    return text[:1].upper() + text[1:]


def _signed(temp: int) -> str:
    if temp == 0:
        return "0"
    return f"+{temp}" if temp > 0 else str(temp)


def _greeting(hour: int, explicit_morning: bool) -> str:
    if explicit_morning:
        return "Доброе утро!"
    if 5 <= hour < 12:
        return "Доброе утро!"
    if 12 <= hour < 17:
        return "Добрый день!"
    if 17 <= hour < 23:
        return "Добрый вечер!"
    return "Доброй ночи!"


def _has_precip(day: DayForecast) -> bool:
    if day.weather_code in _PRECIP_CODES:
        return True
    return day.precip_prob is not None and day.precip_prob >= 40


def _day_by_offset(rep: WeatherReport, offset: int) -> DayForecast | None:
    if rep.days and 0 <= offset < len(rep.days):
        return rep.days[offset]
    if offset == 0:
        return rep.today
    if offset == 1:
        return rep.tomorrow
    return None


def _parse_iso_date(raw: str) -> date | None:
    try:
        return datetime.strptime(raw, "%Y-%m-%d").date()
    except ValueError:
        return None


def _day_label(day: DayForecast, offset: int | None) -> str:
    if offset == 1:
        return "Завтра"
    if offset == 2:
        return "Послезавтра"
    parsed = _parse_iso_date(day.date)
    if parsed is not None:
        return _cap(_WEEKDAYS_ACC[parsed.weekday()])
    return f"Через {offset} дн." if offset else "Сегодня"


def _format_one_now(rep: WeatherReport, *, compact: bool) -> str:
    where = _where(rep.city)
    feels = "" if rep.feels_like == rep.temp_now else f", ощущается как {_signed(rep.feels_like)}"
    if compact:
        precip = (
            f", вероятность осадков {rep.today.precip_prob}%"
            if _has_precip(rep.today) and rep.today.precip_prob is not None
            else ""
        )
        return (
            f"{_cap(where)} {_signed(rep.temp_now)}, {rep.description}{feels}, "
            f"ветер {rep.wind_ms} м/с{precip}."
        )
    return (
        f"{_cap(where)} сейчас {_signed(rep.temp_now)}, {rep.description}{feels}, "
        f"ветер {rep.wind_ms} м/с. "
        f"Сегодня от {_signed(rep.today.temp_min)} до {_signed(rep.today.temp_max)}."
    )


def _format_one_day(
    rep: WeatherReport, day: DayForecast, label: str, *, compact: bool
) -> str:
    where = _where(rep.city)
    base = (
        f"{label} {where} {day.description}, "
        f"от {_signed(day.temp_min)} до {_signed(day.temp_max)}"
    )
    if day.wind_max_ms is not None and (not compact or day.wind_max_ms >= 5):
        base += f", ветер до {day.wind_max_ms} м/с"
    if day.precip_prob is not None and day.precip_prob >= 40:
        base += f", вероятность осадков {day.precip_prob}%"
    return base + "."


def _weekend_days(rep: WeatherReport) -> list[DayForecast]:
    days = rep.days or tuple(d for d in (rep.today, rep.tomorrow) if d is not None)
    picked: list[DayForecast] = []
    for d in days:
        parsed = _parse_iso_date(d.date)
        if parsed is None:
            continue
        if parsed.weekday() in (5, 6):
            picked.append(d)
            if parsed.weekday() == 6:
                break
    return picked


def _format_one_weekend(rep: WeatherReport, *, precip_only: bool) -> str:
    days = _weekend_days(rep)
    if not days:
        return _format_one_day(rep, rep.today, "Сегодня", compact=True)
    where = _where(rep.city)
    parts: list[str] = []
    for d in days:
        parsed = _parse_iso_date(d.date)
        wday = _WEEKDAYS_ACC[parsed.weekday()] if parsed is not None else "в выходные"
        if precip_only:
            if _has_precip(d):
                prob = f" ({d.precip_prob}%)" if d.precip_prob is not None else ""
                parts.append(f"{wday} {d.description}{prob}")
            else:
                parts.append(f"{wday} без существенных осадков")
        else:
            parts.append(f"{wday} {d.description}, от {_signed(d.temp_min)} до {_signed(d.temp_max)}")
    return f"{_cap(where)} на выходных: {'; '.join(parts)}."


def _format_one_week(rep: WeatherReport, *, precip_only: bool) -> str:
    days = (rep.days or (rep.today,))[:MAX_FORECAST_HORIZON_DAYS]
    where = _where(rep.city)
    t_min = min(d.temp_min for d in days)
    t_max = max(d.temp_max for d in days)
    rainy = sum(1 for d in days if _has_precip(d))
    winds = [d.wind_max_ms for d in days if d.wind_max_ms is not None]
    wind_note = f", ветер до {max(winds)} м/с" if winds else ""
    if precip_only:
        if rainy == 0:
            return f"{_cap(where)} на неделе существенных осадков не ожидается, от {_signed(t_min)} до {_signed(t_max)}."
        return f"{_cap(where)} на неделе осадки возможны в {rainy} из {len(days)} дней, от {_signed(t_min)} до {_signed(t_max)}."
    precip_note = "возможны осадки" if rainy > 0 else "преимущественно без осадков"
    return f"На неделю {where} от {_signed(t_min)} до {_signed(t_max)}, {precip_note}{wind_note}."


def _format_one_precip(rep: WeatherReport, day: DayForecast, when: str) -> str:
    where = _where(rep.city)
    if _has_precip(day):
        prob = f", вероятность осадков {day.precip_prob}%" if day.precip_prob is not None else ""
        return (
            f"{_cap(where)} {when} {day.description}{prob}, "
            f"от {_signed(day.temp_min)} до {_signed(day.temp_max)}."
        )
    return (
        f"{_cap(where)} {when} без существенных осадков, {day.description}, "
        f"от {_signed(day.temp_min)} до {_signed(day.temp_max)}."
    )


def format_weather(
    reports: Sequence[WeatherReport],
    horizon: str,
    *,
    day_offset: int | None = None,
) -> str:
    """Format weather for 1 or more cities cleanly for both display and TTS."""
    if day_offset is not None and day_offset > MAX_FORECAST_HORIZON_DAYS:
        return "Могу рассказать погоду максимум на семь дней."
    if not reports:
        return "Укажи город в настройках или назови его в вопросе."
    compact = len(reports) > 1
    parts: list[str] = []
    for rep in reports:
        if horizon == "today":
            parts.append(_format_one_day(rep, rep.today, "Сегодня", compact=compact))
        elif horizon == "tomorrow":
            day = _day_by_offset(rep, 1)
            parts.append(
                _format_one_day(rep, day, "Завтра", compact=compact)
                if day
                else _format_one_now(rep, compact=compact)
            )
        elif horizon == "day_after":
            day = _day_by_offset(rep, 2)
            parts.append(
                _format_one_day(rep, day, "Послезавтра", compact=compact)
                if day
                else "На послезавтра данных прогноза нет."
            )
        elif horizon == "in_days":
            offset = 0 if day_offset is None else day_offset
            day = _day_by_offset(rep, offset)
            parts.append(
                _format_one_day(rep, day, _day_label(day, offset), compact=compact)
                if day
                else "Не хватает данных прогноза на этот день."
            )
        elif horizon == "weekend":
            parts.append(_format_one_weekend(rep, precip_only=False))
        elif horizon == "week":
            parts.append(_format_one_week(rep, precip_only=False))
        elif horizon == "precip":
            parts.append(_format_one_precip(rep, rep.today, "сегодня"))
        elif horizon == "precip_tomorrow":
            day = _day_by_offset(rep, 1) or rep.today
            parts.append(_format_one_precip(rep, day, "завтра"))
        elif horizon == "precip_day_after":
            day = _day_by_offset(rep, 2) or rep.today
            parts.append(_format_one_precip(rep, day, "послезавтра"))
        elif horizon == "precip_in_days":
            offset = 1 if day_offset is None else day_offset
            day = _day_by_offset(rep, offset)
            parts.append(
                _format_one_precip(rep, day, _day_label(day, offset).lower())
                if day
                else "Не хватает данных прогноза на этот день."
            )
        elif horizon == "precip_weekend":
            parts.append(_format_one_weekend(rep, precip_only=True))
        elif horizon == "precip_week":
            parts.append(_format_one_week(rep, precip_only=True))
        else:
            parts.append(_format_one_now(rep, compact=compact))
    return " ".join(parts)


def format_summary_head(
    *,
    now: datetime | None = None,
    explicit_morning: bool = False,
) -> str:
    """Format greeting + date, weekday and current time."""
    dt = now or datetime.now()
    weekday = _WEEKDAYS[dt.weekday()]
    month = _MONTHS_GEN[dt.month]
    return (
        f"{_greeting(dt.hour, explicit_morning)} "
        f"Сегодня {weekday}, {dt.day} {month}, {dt:%H:%M}."
    )


def format_summary(
    reports: Sequence[WeatherReport],
    *,
    now: datetime | None = None,
    explicit_morning: bool = False,
) -> str:
    """Format greeting + date/weekday/time + today & tomorrow weather for saved cities."""
    head = format_summary_head(now=now, explicit_morning=explicit_morning)
    if not reports:
        return f"{head} Чтобы я рассказывала о погоде, укажи город в настройках."
    city_parts: list[str] = []
    for rep in reports:
        where = _where(rep.city)
        line = (
            f"{_cap(where)} сейчас {_signed(rep.temp_now)}, {rep.description}, "
            f"сегодня от {_signed(rep.today.temp_min)} до {_signed(rep.today.temp_max)}"
        )
        if rep.tomorrow is not None:
            line += (
                f", завтра от {_signed(rep.tomorrow.temp_min)} до "
                f"{_signed(rep.tomorrow.temp_max)}, {rep.tomorrow.description}"
            )
        city_parts.append(line + ".")
    return f"{head} {' '.join(city_parts)}"
