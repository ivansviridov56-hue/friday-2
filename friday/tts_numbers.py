"""Convert numbers, units, dates, time, fractions and symbols into Russian speech."""

from __future__ import annotations

import logging
import re

from friday.translit import latin_to_cyrillic
from friday.tts_acronyms_ru import normalize_cyrillic_acronyms, normalize_word_dash_numbers
from friday.tts_numbers_spans import normalize_bare_years, normalize_from_to
from friday.tts_numbers_patterns import (
    normalize_ips_and_versions,
    normalize_prefixed_versions,
    normalize_models_and_acronyms,
    normalize_numeric_dates,
    normalize_ordinal_suffixes,
    normalize_phones,
    normalize_roman,
    normalize_spaced_numbers,
    normalize_times,
    normalize_years,
)
from friday.tts_numbers_ru import (
    cardinal,
    decimal_phrase,
    digit_words,
    noun_agreement,
    ordinal,
    plural_form,
    preposition_case,
)
from friday.tts_units_data import MONTH_WORDS, PREP_CASE
from friday.tts_units_format import (
    OBLIQUE_SYMBOL_PREPS,
    normalize_currencies,
    normalize_temperatures,
    normalize_units,
)

log = logging.getLogger(__name__)

_NON_NOUN_AFTER = frozenset(PREP_CASE) | {
    "и", "или", "а", "но", "да", "ли", "же",
    "равно", "равна", "равны", "будет", "будут", "было", "получится", "получается",
    "выходит", "составит", "составляет", "это", "не", "тоже", "плюс", "минус",
    "умножить", "разделить", "делить",
}

_DATE_RANGE_RE = re.compile(
    r"\b(с|со|от)\s+(\d{1,2})\s+(по|до)\s+(\d{1,2})\s+("
    + "|".join(MONTH_WORDS)
    + r")(?![А-Яа-яЁё])",
    re.IGNORECASE,
)
_DATE_NOM_PREV = frozenset({
    "сегодня", "завтра", "послезавтра", "вчера", "позавчера",
    "понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье",
    "это", "будет", "было", "станет", "есть", "наступит", "наступило", "пришло",
    "и", "или", "а", "но", "да", "ли", "же",
})
_TEXT_DATE_RE = re.compile(
    r"(?:(?:\b(до|с|со|по|от|к|ко|на|около)\s+)|(?:\b([А-Яа-яЁё][А-Яа-яЁё-]*)\s+))?\b(\d{1,2})\s+("
    + "|".join(MONTH_WORDS)
    + r")(?:\s+(\d{4})\s*(?:года|году|год|г\.))?(?![А-Яа-яЁё])",
    re.IGNORECASE,
)
_MIXED_FRAC_RE = re.compile(r"(?<!\d)(\d+)\s+(\d+)/(\d+)(?!\d)")
_FRACTION_RE = re.compile(r"(?<![\d./])(\d{1,4})/(\d{1,4})(?![\d./])")
_RANGE_RE = re.compile(
    r"(?:\b(от|до|с|со|по)\s+)?(?<![A-Za-zА-Яа-яЁё\d])([+-]?\d{1,6})"
    r"(?:-|(?:\s*[–—…]\s*))([+-]?\d{1,6})(?![\d.,])"
    r"(?=(?:\s+([А-Яа-яЁё][А-Яа-яЁё-]*))?)"
)
_MATH_SPACED_MINUS_RE = re.compile(r"(?<=\d)\s+-\s+(?=\d)")
_DECIMAL_RE = re.compile(r"(?<![A-Za-zА-Яа-яЁё0-9])([+-]?)(\d+)[.,](\d+)(?!\d)")
_SIGNED_INT_RE = re.compile(
    r"(?:\b(" + "|".join(sorted(OBLIQUE_SYMBOL_PREPS, key=len, reverse=True)) + r")\s+)?"
    r"(?:(минус|плюс)\s+|(?<![A-Za-zА-Яа-яЁё0-9])([+-]))(\d+)"
    r"(?=\s+([А-Яа-яЁё][А-Яа-яЁё-]*))?",
    re.IGNORECASE,
)
_CARDINAL_NOUN_RE = re.compile(
    r"(?:\b(" + "|".join(sorted(PREP_CASE, key=len, reverse=True)) + r")\s+)?"
    r"(?<![\d.,+-])(\d{1,12})(?=\s+([А-Яа-яЁё][А-Яа-яЁё-]*))",
    re.IGNORECASE,
)
_NUMBER_SIGN_RE = re.compile(r"№\s*(\d+)")
_SLASH_BETWEEN_WORDS_RE = re.compile(r"(?<=[А-Яа-яЁёA-Za-z])\s*/\s*(?=[А-Яа-яЁёA-Za-z])")
_INT_RE = re.compile(r"\d+")


def int_to_words(n: int, *, feminine: bool = False) -> str:
    """Convert an integer into Russian cardinal words."""
    return cardinal(n, gender="f" if feminine else "m")


def _normalize_textual_dates(text: str) -> str:
    def repl_range(m: re.Match[str]) -> str:
        p1, d1, p2, d2, month = m.group(1), int(m.group(2)), m.group(3), int(m.group(4)), m.group(5)
        if not (1 <= d1 <= 31 and 1 <= d2 <= 31):
            return m.group(0)
        w1 = ordinal(d1, case="g", gender="n", animate=False)
        c2 = "a" if p2.lower() == "по" else "g"
        w2 = ordinal(d2, case=c2, gender="n", animate=False)
        return f"{p1} {w1} {p2} {w2} {month}"

    def repl(m: re.Match[str]) -> str:
        prep, prev = m.group(1) or "", m.group(2) or ""
        day, month, year_s = int(m.group(3)), m.group(4), m.group(5)
        if not (1 <= day <= 31):
            return m.group(0)
        p_low = prep.lower()
        if p_low in ("до", "с", "со", "от", "около"):
            case = "g"
        elif p_low in ("к", "ко"):
            case = "d"
        elif p_low in ("по", "на"):
            case = "a"
        elif prev and prev.lower() not in _DATE_NOM_PREV:
            case = "g"
        else:
            case = "n"
        lead = f"{prep} " if prep else (f"{prev} " if prev else "")
        out = f"{lead}{ordinal(day, case=case, gender='n', animate=False)} {month}"
        if year_s and 1000 <= int(year_s) <= 2999:
            out += f" {ordinal(int(year_s), case='g', gender='m')} года"
        return out

    return _TEXT_DATE_RE.sub(repl, _DATE_RANGE_RE.sub(repl_range, text))


def _fraction_words(num: int, den: int) -> str:
    n_word = cardinal(num, gender="f")
    is_sg = num % 10 == 1 and num % 100 != 11
    d_word = ordinal(den, case="n" if is_sg else "g", gender="f", plural=not is_sg)
    return f"{n_word} {d_word}"


def _normalize_fractions(text: str) -> str:
    out = _MIXED_FRAC_RE.sub(
        lambda m: (
            f"{cardinal(int(m.group(1)), gender='f')} "
            f"{plural_form(int(m.group(1)), 'целая', 'целых', 'целых')} "
            f"{_fraction_words(int(m.group(2)), int(m.group(3)))}"
            if int(m.group(3)) >= 2 else m.group(0)
        ),
        text,
    )
    return _FRACTION_RE.sub(
        lambda m: _fraction_words(int(m.group(1)), int(m.group(2))) if int(m.group(2)) >= 2 else m.group(0),
        out,
    )


def _normalize_ranges(text: str) -> str:
    def repl(m: re.Match[str]) -> str:
        prep, s1, s2, nxt = m.group(1) or "", m.group(2), m.group(3), m.group(4) or ""
        n1, n2 = int(s1), int(s2)
        signed = s1.startswith(("+", "-")) or s2.startswith(("+", "-"))
        if nxt and nxt.lower() not in _NON_NOUN_AFTER and not signed:
            gender, case, _ = noun_agreement(nxt, prep or None)
        else:
            gender, case = "m", preposition_case(prep) if prep and not signed else "n"
        if not prep:
            case = "n"
        return f"{prep + ' ' if prep else ''}{cardinal(n1, case=case, gender=gender)}, {cardinal(n2, case=case, gender=gender)}"

    return _RANGE_RE.sub(repl, text)


def _normalize_math(text: str) -> str:
    out = _MATH_SPACED_MINUS_RE.sub(" минус ", text)
    out = re.sub(r"\s*\+\s*", " плюс ", out)
    out = re.sub(r"\s*=\s*", " равно ", out)
    out = re.sub(r"\s*×\s*", " умножить на ", out)
    out = re.sub(r"(?<=\d)\s*\*\s*(?=\d)", " умножить на ", out)
    out = re.sub(r"(?<=\d)\s*/\s*(?=\d)", " разделить на ", out)
    return re.sub(r"\s*÷\s*", " разделить на ", out)


def _normalize_decimals(text: str) -> str:
    return _DECIMAL_RE.sub(lambda m: decimal_phrase(m.group(1), m.group(2), m.group(3)), text)


def _normalize_signed_ints(text: str) -> str:
    def repl(m: re.Match[str]) -> str:
        prep = m.group(1) or ""
        word_sign = (m.group(2) or "").lower()
        sym_sign = m.group(3) or ""
        digits, nxt = m.group(4), m.group(5) or ""
        if word_sign and not prep:
            return m.group(0)
        val = int(digits)
        if val == 0:
            if prep and ((nxt and nxt.lower() not in _NON_NOUN_AFTER) or prep.lower() in ("ниже", "выше")):
                return f"{prep} {cardinal(0, case=preposition_case(prep))}"
            return f"{prep + ' ' if prep else ''}ноль"
        prefix = "плюс" if (word_sign == "плюс" or sym_sign == "+") else "минус"
        if prep and ((nxt and nxt.lower() not in _NON_NOUN_AFTER) or prep.lower() in ("ниже", "выше")):
            gender, _, animate = noun_agreement(nxt, prep) if nxt else ("m", "g", False)
            word = cardinal(val, case=preposition_case(prep), gender=gender, animate=animate, bare_thousand=True)
            return f"{prep} {prefix} {word}"
        return f"{prep + ' ' if prep else ''}{prefix} {int_to_words(val)}"

    return _SIGNED_INT_RE.sub(repl, text)


def _normalize_contextual_cardinals(text: str) -> str:
    def repl(m: re.Match[str]) -> str:
        prep, num_s, nxt = m.group(1) or "", m.group(2), m.group(3)
        val = int(num_s)
        if nxt.lower() in _NON_NOUN_AFTER:
            case = preposition_case(prep) if prep and prep.lower() in OBLIQUE_SYMBOL_PREPS else "n"
            return f"{prep + ' ' if prep else ''}{cardinal(val, case=case, bare_thousand=True)}"
        gender, case, animate = noun_agreement(nxt, prep or None)
        return f"{prep + ' ' if prep else ''}{cardinal(val, case=case, gender=gender, animate=animate, bare_thousand=True)}"

    return _CARDINAL_NOUN_RE.sub(repl, text)


def _cleanup_symbols(text: str) -> str:
    out = _NUMBER_SIGN_RE.sub(lambda m: f"номер {int_to_words(int(m.group(1)))}", text)
    out = _SLASH_BETWEEN_WORDS_RE.sub(" или ", out)
    out = re.sub(r"([.!?…:;])\s*[–—]\s*", r"\1 ", out)
    out = re.sub(r"\s*[–—]\s*", ", ", out)
    out = re.sub(r"(?<=[0-9А-Яа-яЁё])\s*…\s*(?=минус\s|плюс\s|[+-]?\d)", ", ", out)
    out = out.replace("…", "...")
    out = re.sub(r"(?m)(?:^|\s)[#>]+(?=\s)", " ", out)
    out = re.sub(r"[*`~]+", "", out)
    out = re.sub(r"(?<=\w)_(?=\w)", " ", out)
    out = out.replace("_", "")
    for ch, spoken in (
        ("&", " и "),
        ("№", " номер "), ("+", " плюс "), ("=", " равно "), ("%", " процент "),
        ("°", " градус "), ("$", " доллар "), ("€", " евро "), ("₽", " рубль "),
        ("£", " фунт "), ("¥", " иена "), ("/", " "),
    ):
        if ch in out:
            out = out.replace(ch, spoken)
    out = re.sub(r"\s+([,.;:!?])", r"\1", out)
    out = re.sub(r",\s*,+", ",", out)
    out = re.sub(r"\s{2,}", " ", out)
    return out.strip()


def numbers_to_words(text: str) -> str:
    """Replace digits, units, dates, times, phones, Roman numerals and symbols with words."""
    if not text:
        return text
    out = normalize_prefixed_versions(text)
    out = normalize_numeric_dates(out)
    out = normalize_ips_and_versions(out)
    out = normalize_phones(out)
    out = normalize_times(out)
    out = normalize_models_and_acronyms(out)
    out = normalize_spaced_numbers(out)
    out = normalize_from_to(out)
    out = normalize_years(out)
    out = normalize_bare_years(out)
    out = normalize_ordinal_suffixes(out)
    out = normalize_roman(out)
    out = _normalize_textual_dates(out)
    out = normalize_temperatures(out)
    out = normalize_currencies(out)
    out = normalize_units(out)
    out = normalize_cyrillic_acronyms(out)
    out = _normalize_fractions(out)
    out = _normalize_ranges(out)
    out = _normalize_decimals(out)
    out = _normalize_signed_ints(out)
    out = _normalize_contextual_cardinals(out)
    out = _normalize_math(out)
    out = normalize_word_dash_numbers(out)
    out = _INT_RE.sub(lambda m: cardinal(int(m.group(0)), bare_thousand=True), out)
    return _cleanup_symbols(out)


def normalize_for_speech(text: str) -> str:
    """Full Silero TTS normalization: numbers/units/symbols first, then Latin."""
    if not text or not text.strip():
        return text.strip()
    spoken = numbers_to_words(text)
    spoken = latin_to_cyrillic(spoken)
    spoken = _INT_RE.sub(lambda m: digit_words(m.group(0)), spoken)
    return _cleanup_symbols(spoken)


def safe_normalize_for_speech(text: str) -> str:
    """Run speech normalization with fallback so TTS never crashes on bad input."""
    try:
        return normalize_for_speech(text)
    except Exception as exc:
        log.warning("speech normalization failed: %s", type(exc).__name__)
        return text
