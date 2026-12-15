"""Spoken form of "from X to Y" spans and bare years, with the right cases."""
from __future__ import annotations

import re

from friday.tts_numbers_ru import cardinal, noun_agreement, ordinal
from friday.tts_units_data import MONTH_WORDS, PREP_CASE

_FROM_TO_RE = re.compile(
    r"\b(от|с|со)\s+(?<![\d.,])([+-]?\d{1,6})\s+(до|по)\s+([+-]?\d{1,6})(?![\d.,:])"
    r"(?!\s+(?:" + "|".join(MONTH_WORDS) + r")(?![А-Яа-яЁё]))"
    r"(?:\s+([А-Яа-яЁё][А-Яа-яЁё.-]*))?",
    re.IGNORECASE,
)
_BARE_YEAR_RE = re.compile(
    r"\b(в|во|до|с|со|после|к|ко|от|около|между)\s+(1\d{3}|20\d{2})"
    r"(?=\s*(?:[,.;:!?)]|$|\s+(?:и|а|но|до|по)\b))",
    re.IGNORECASE,
)
_NOT_NOUN = frozenset(PREP_CASE) | {"и", "или", "а", "но", "да", "ли", "же"}
_YEAR_WORDS = ("год", "года", "году", "годом", "годе", "годов", "г", "г.", "гг", "гг.")


def _is_year(n: int, noun: str) -> bool:
    if noun.lower() in _YEAR_WORDS:
        return 1000 <= n <= 2999
    return not noun and 1900 <= n <= 2100


def _signed_cardinal(raw: str, *, case: str, gender: str, animate: bool) -> str:
    val = int(raw)
    if val == 0:
        return cardinal(0, case=case, gender=gender, animate=animate)
    word = cardinal(val, case=case, gender=gender, animate=animate)
    return f"плюс {word}" if raw.startswith("+") else word


def _from_to(m: re.Match[str]) -> str:
    prep1, s1, prep2, s2, noun = m.group(1), m.group(2), m.group(3), m.group(4), m.group(5) or ""
    signed = s1.startswith(("+", "-")) or s2.startswith(("+", "-"))
    if signed and (not noun or noun.lower() in _NOT_NOUN):
        return m.group(0)
    a, b = int(s1), int(s2)
    case2 = "n" if prep2.lower() == "по" else "g"
    if not signed and _is_year(a, noun) and _is_year(b, noun):
        first = ordinal(a, case="g")
        second = ordinal(b, case=case2 if case2 == "g" else "n")
        tail = f" {noun}" if noun else ""
        return f"{prep1} {first} {prep2} {second}{tail}"
    gender, animate = "m", False
    if noun and noun.lower() not in _NOT_NOUN:
        gender, _, animate = noun_agreement(noun)
    first = _signed_cardinal(s1, case="g", gender=gender, animate=animate)
    second = _signed_cardinal(s2, case="g" if case2 == "g" else "a", gender=gender, animate=animate)
    tail = f" {noun}" if noun else ""
    return f"{prep1} {first} {prep2} {second}{tail}"


def normalize_from_to(text: str) -> str:
    """'с 1990 до 2026 года' -> 'с ... девяностого до ... двадцать шестого года'."""
    return _FROM_TO_RE.sub(_from_to, text)


def normalize_bare_years(text: str) -> str:
    """'в 1969,' -> 'в ... шестьдесят девятом,' (a year without the word 'год')."""
    def repl(m: re.Match[str]) -> str:
        prep, year = m.group(1), int(m.group(2))
        case = "d" if prep.lower() in ("к", "ко") else ("p" if prep.lower() in ("в", "во") else "g")
        return f"{prep} {ordinal(year, case=case)}"
    return _BARE_YEAR_RE.sub(repl, text)
