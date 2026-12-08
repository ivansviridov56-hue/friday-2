"""Convert digits, signs, dates, time and units into Russian words for Silero TTS."""

from __future__ import annotations

import re

_UNITS_M = (
    "ноль", "один", "два", "три", "четыре",
    "пять", "шесть", "семь", "восемь", "девять",
)
_UNITS_F = (
    "ноль", "одна", "две", "три", "четыре",
    "пять", "шесть", "семь", "восемь", "девять",
)
_TEENS = (
    "десять", "одиннадцать", "двенадцать", "тринадцать", "четырнадцать",
    "пятнадцать", "шестнадцать", "семнадцать", "восемнадцать", "девятнадцать",
)
_TENS = (
    "", "", "двадцать", "тридцать", "сорок",
    "пятьдесят", "шестьдесят", "семьдесят", "восемьдесят", "девяносто",
)
_HUNDREDS = (
    "", "сто", "двести", "триста", "четыреста",
    "пятьсот", "шестьсот", "семьсот", "восемьсот", "девятьсот",
)
_ORDINAL_UNITS_N = {
    1: "первое", 2: "второе", 3: "третье", 4: "четвёртое", 5: "пятое",
    6: "шестое", 7: "седьмое", 8: "восьмое", 9: "девятое",
    10: "десятое", 11: "одиннадцатое", 12: "двенадцатое",
    13: "тринадцатое", 14: "четырнадцатое", 15: "пятнадцатое",
    16: "шестнадцатое", 17: "семнадцатое", 18: "восемнадцатое",
    19: "девятнадцатое", 20: "двадцатое", 30: "тридцатое",
}

_MONTHS_GEN = (
    "января|февраля|марта|апреля|мая|июня|"
    "июля|августа|сентября|октября|ноября|декабря"
)
_WIND_RE = re.compile(r"(?<![A-Za-zА-Яа-яЁё0-9])(\d+)\s*м/с(?![A-Za-zА-Яа-яЁё0-9])", re.IGNORECASE)
_PERCENT_RE = re.compile(r"(?<![A-Za-zА-Яа-яЁё0-9])([+-]?\d+)\s*%")
_TIME_RE = re.compile(r"(?<!\d)(\d{1,2}):(\d{2})(?!\d)")
_DATE_RE = re.compile(rf"\b(\d{{1,2}})\s+({_MONTHS_GEN})\b", re.IGNORECASE)
_DECIMAL_RE = re.compile(r"(?<![A-Za-zА-Яа-яЁё0-9])([+-]?)(\d+)[.,](\d+)(?!\d)")
_SIGNED_INT_RE = re.compile(r"(?<![A-Za-zА-Яа-яЁё0-9])([+-])(\d+)")
_INT_RE = re.compile(r"\d+")


def _plural(n: int, one: str, few: str, many: str) -> str:
    m100 = abs(n) % 100
    m10 = abs(n) % 10
    if 11 <= m100 <= 19:
        return many
    if m10 == 1:
        return one
    if 2 <= m10 <= 4:
        return few
    return many


def _under_thousand(n: int, *, feminine: bool = False) -> str:
    if n == 0:
        return "ноль"
    parts: list[str] = []
    h, rem = divmod(n, 100)
    if h:
        parts.append(_HUNDREDS[h])
    if 10 <= rem <= 19:
        parts.append(_TEENS[rem - 10])
    else:
        t, u = divmod(rem, 10)
        if t:
            parts.append(_TENS[t])
        if u:
            parts.append((_UNITS_F if feminine else _UNITS_M)[u])
    return " ".join(parts)


def int_to_words(n: int, *, feminine: bool = False) -> str:
    """Convert a non-negative integer into Russian cardinal words."""
    if n < 0:
        return f"минус {int_to_words(-n, feminine=feminine)}"
    if n == 0:
        return "ноль"
    if n >= 1_000_000:
        return " ".join(_UNITS_M[int(d)] for d in str(n))
    thousands, rest = divmod(n, 1000)
    parts: list[str] = []
    if thousands:
        parts.append(_under_thousand(thousands, feminine=True))
        parts.append(_plural(thousands, "тысяча", "тысячи", "тысяч"))
    if rest:
        parts.append(_under_thousand(rest, feminine=feminine))
    return " ".join(parts)


def _day_ordinal_neuter(day: int) -> str:
    if day in _ORDINAL_UNITS_N:
        return _ORDINAL_UNITS_N[day]
    if 21 <= day <= 29:
        return f"двадцать {_ORDINAL_UNITS_N[day - 20]}"
    if day == 31:
        return "тридцать первое"
    return int_to_words(day)


def _replace_wind(match: re.Match[str]) -> str:
    n = int(match.group(1))
    unit = _plural(n, "метр в секунду", "метра в секунду", "метров в секунду")
    return f"{int_to_words(n)} {unit}"


def _replace_percent(match: re.Match[str]) -> str:
    raw = match.group(1)
    sign = "минус " if raw.startswith("-") else ("плюс " if raw.startswith("+") else "")
    n = abs(int(raw))
    unit = _plural(n, "процент", "процента", "процентов")
    return f"{sign}{int_to_words(n)} {unit}"


def _replace_time(match: re.Match[str]) -> str:
    hour = int(match.group(1))
    minute = int(match.group(2))
    if hour > 23 or minute > 59:
        return match.group(0)
    h_word = int_to_words(hour)
    h_unit = _plural(hour, "час", "часа", "часов")
    m_word = int_to_words(minute, feminine=True)
    m_unit = _plural(minute, "минута", "минуты", "минут")
    return f"{h_word} {h_unit} {m_word} {m_unit}"


def _replace_date(match: re.Match[str]) -> str:
    day = int(match.group(1))
    month = match.group(2)
    if not (1 <= day <= 31):
        return match.group(0)
    return f"{_day_ordinal_neuter(day)} {month}"


def _replace_decimal(match: re.Match[str]) -> str:
    sign_ch, whole_s, frac_s = match.group(1), match.group(2), match.group(3)
    sign = "минус " if sign_ch == "-" else ("плюс " if sign_ch == "+" else "")
    whole = int(whole_s)
    frac = int(frac_s)
    whole_unit = _plural(whole, "целая", "целых", "целых")
    if len(frac_s) == 1:
        frac_unit = _plural(frac, "десятая", "десятых", "десятых")
        return f"{sign}{int_to_words(whole, feminine=True)} {whole_unit} {int_to_words(frac, feminine=True)} {frac_unit}"
    if len(frac_s) == 2:
        frac_unit = _plural(frac, "сотая", "сотых", "сотых")
        return f"{sign}{int_to_words(whole, feminine=True)} {whole_unit} {int_to_words(frac, feminine=True)} {frac_unit}"
    return f"{sign}{int_to_words(whole)} точка {int_to_words(frac)}"


def _replace_signed_int(match: re.Match[str]) -> str:
    sign = "плюс" if match.group(1) == "+" else "минус"
    return f"{sign} {int_to_words(int(match.group(2)))}"


def numbers_to_words(text: str) -> str:
    """Replace numbers, signs, percentages, wind units, dates and time with Russian words."""
    if not text or not any(ch.isdigit() for ch in text):
        return text
    out = _WIND_RE.sub(_replace_wind, text)
    out = _PERCENT_RE.sub(_replace_percent, out)
    out = _TIME_RE.sub(_replace_time, out)
    out = _DATE_RE.sub(_replace_date, out)
    out = _DECIMAL_RE.sub(_replace_decimal, out)
    out = _SIGNED_INT_RE.sub(_replace_signed_int, out)
    out = _INT_RE.sub(lambda m: int_to_words(int(m.group(0))), out)
    return out
