"""Pattern-based normalizers (dates, IPs, phones, time, years, models, Roman)."""

from __future__ import annotations

import re

from friday.tts_numbers_ru import (
    cardinal,
    digit_words,
    noun_agreement,
    ordinal,
    ordinal_from_suffix,
    plural_form,
    preposition_case,
    roman_to_int,
    spell_acronym,
)
from friday.tts_units_data import (
    MONTHS_BY_NUMBER,
    ROMAN_CONTEXT_NOUNS,
    ROMAN_RULERS,
    TECH_ACRONYMS,
    VERSION_PREFIXES,
)

_NUMERIC_DATE_RE = re.compile(
    r"(?:(?<=^)|(?<=[\s(\[«\"']))"
    r"(?:(до|с|со|по|от|к|ко|на|после|около|в|во)\s+)?"
    r"(\d{1,2})[./](\d{2})[./](\d{4}|\d{2})(?:\s*(?:года|году|год|г\.))?(?![.\d])",
    re.IGNORECASE,
)
_IPV4_RE = re.compile(r"(?<!\d)(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})(?!\d)")
_MULTI_VERSION_RE = re.compile(
    r"(?<![A-Za-zА-Яа-яЁё\d])(?:(v)\.?\s*)?(\d+(?:\.\d+){2,})(?![A-Za-zА-Яа-яЁё\d])",
    re.IGNORECASE,
)
_VERSION_PREFIX_RE = re.compile(
    r"\b(" + "|".join(sorted(VERSION_PREFIXES, key=len, reverse=True))
    + r")\.?\s+(\d+)\.(\d+(?:\.\d+)?)\b(?![.\d])",
    re.IGNORECASE,
)
_V_VERSION_RE = re.compile(r"(?<![A-Za-zА-Яа-яЁё])v\.?(\d+)\.(\d+(?:\.\d+)?)\b(?![.\d])", re.IGNORECASE)
_PHONE_PARENS_RE = re.compile(
    r"(?:(?<=^)|(?<=[\s,:;(\[]))(\+\d{1,3}|8)[\s\-]?\((\d{2,5})\)[\s\-]?(\d{2,4})"
    r"(?:[\s\-]?(\d{2}))(?:[\s\-]?(\d{2}))?(?![\d\-])"
)
_PHONE_DASHES_RE = re.compile(
    r"(?:(?<=^)|(?<=[\s,:;(\[]))(\+\d{1,3}|8)[\s\-](\d{2,4})[\s\-](\d{2,3})"
    r"[\s\-](\d{2})[\s\-](\d{2})(?![\d\-])"
)
_TIME_RE = re.compile(r"(?<!\d)(\d{1,2}):(\d{2})(?!\d)")
_MODEL_NUM_RE = re.compile(r"(?<![A-Za-zА-Яа-яЁё0-9])([A-Za-z]{2,5})[\s\-]?(\d{3,4})\b(?![.,]\d)")
_ACRONYM_RE = re.compile(r"\b(" + "|".join(sorted(TECH_ACRONYMS, key=len, reverse=True)) + r")\b")
_LATIN_DASH_NUM_RE = re.compile(r"\b([A-Za-z]{2,})-(\d+)\b")
_SPACED_THOUSANDS_RE = re.compile(r"(?<![\d.,])\d{1,3}(?:[ \u00a0\u202f]\d{3})+(?![\d])")
_YEAR_RANGE_RE = re.compile(
    r"(?:\b(до|с|со|по|от|в|во|на|к|ко|около|между)\s+)?"
    r"(\d{4}|\d{2})\s*[-–—]\s*(\d{4}|\d{2})\s+"
    r"(года|году|годы|годах|годов|годам|годами|год|гг\.?|г\.?)(?![А-Яа-яЁё])",
    re.IGNORECASE,
)
_YEAR_SINGLE_RE = re.compile(
    r"(?:\b(до|с|со|по|от|в|во|на|к|ко|около|после)\s+)?"
    r"(\d{4})\s+(года|году|годом|годе|год|г\.?)(?![А-Яа-яЁё])",
    re.IGNORECASE,
)
_SHORT_YEAR_PREP_RE = re.compile(
    r"\b(в|во|до|с|со|к|ко)\s+(\d{2})\s+(году|года)(?![А-Яа-яЁё])",
    re.IGNORECASE,
)
_ORDINAL_SFX_RE = re.compile(
    r"(?:\b(до|с|со|по|от|в|во|на|о|об|обо|к|ко|при|за|из|без|около|после)\s+)?"
    r"(?<!\d)(\d{1,6})-(го|му|ми|ой|ая|ое|ее|ую|ых|их|й|я|е|м|х|ю)\b"
    r"(?:\s+([А-Яа-яЁё][А-Яа-яЁё-]*))?",
    re.IGNORECASE,
)
_ROMAN_RANGE_RE = re.compile(
    r"(?:\b(до|с|со|по|от|в|во|на|к|ко|между)\s+)?\b([IVXLCDM]{1,7})\s*[-–—]\s*"
    r"([IVXLCDM]{1,7})\s+(века|веке|веков|веках|век)\b"
)
_ROMAN_BEFORE_RE = re.compile(
    r"(?:\b(до|с|со|по|от|в|во|на|о|об|при|к|ко)\s+)?\b([IVXLCDM]{1,7})\s+([а-яё-]+)\b"
)
_ROMAN_AFTER_RE = re.compile(r"\b([А-ЯЁа-яё][а-яё-]+)\s+([IVXLCDM]{1,7})\b(?![A-Za-z])")


def _segment_spoken(seg: str) -> str:
    if len(seg) > 1 and seg.startswith("0"):
        zeros = len(seg) - len(seg.lstrip("0"))
        rest = seg[zeros:]
        head = " ".join(["ноль"] * zeros)
        return f"{head} {cardinal(int(rest))}" if rest else head
    return cardinal(int(seg))


def _expand_short_year(year_s: str) -> int:
    val = int(year_s)
    if len(year_s) == 2:
        return 2000 + val if val <= 49 else 1900 + val
    return val


def normalize_numeric_dates(text: str) -> str:
    def repl(m: re.Match[str]) -> str:
        prep = m.group(1) or ""
        day, month, year_s = int(m.group(2)), int(m.group(3)), m.group(4)
        year = _expand_short_year(year_s)
        month_word = MONTHS_BY_NUMBER.get(month)
        if not (1 <= day <= 31 and month_word and 1000 <= year <= 2999):
            return m.group(0)
        p_low = prep.lower()
        day_case = (
            "g" if p_low in ("до", "с", "со", "от", "после", "около")
            else ("d" if p_low in ("к", "ко")
                  else ("a" if p_low in ("по", "на", "в", "во") else "n"))
        )
        day_word = ordinal(day, case=day_case, gender="n", animate=False)
        year_word = ordinal(year, case="g", gender="m")
        return f"{prep + ' ' if prep else ''}{day_word} {month_word} {year_word} года"

    return _NUMERIC_DATE_RE.sub(repl, text)


def normalize_prefixed_versions(text: str) -> str:
    def repl_ver(m: re.Match[str]) -> str:
        tail = " точка ".join(_segment_spoken(p) for p in m.group(3).split("."))
        return f"{m.group(1)} {_segment_spoken(m.group(2))} точка {tail}"

    def repl_v(m: re.Match[str]) -> str:
        tail = " точка ".join(_segment_spoken(p) for p in m.group(2).split("."))
        return f"версия {_segment_spoken(m.group(1))} точка {tail}"

    return _VERSION_PREFIX_RE.sub(repl_ver, _V_VERSION_RE.sub(repl_v, text))


def normalize_ips_and_versions(text: str) -> str:
    def repl_ip(m: re.Match[str]) -> str:
        octets = [int(g) for g in m.groups()]
        if all(0 <= o <= 255 for o in octets):
            return " точка ".join(cardinal(o) for o in octets)
        return m.group(0)

    out = _IPV4_RE.sub(repl_ip, text)
    return _MULTI_VERSION_RE.sub(
        lambda m: " точка ".join(_segment_spoken(p) for p in m.group(2).split(".")), out
    )


def normalize_phones(text: str) -> str:
    def repl(m: re.Match[str]) -> str:
        parts = []
        for idx, grp in enumerate(g for g in m.groups() if g):
            if idx == 0 and grp.startswith("+"):
                parts.append(f"плюс {_segment_spoken(grp[1:])}")
            else:
                parts.append(_segment_spoken(grp))
        return ", ".join(parts)

    return _PHONE_DASHES_RE.sub(repl, _PHONE_PARENS_RE.sub(repl, text))


def normalize_times(text: str) -> str:
    def repl(m: re.Match[str]) -> str:
        hour, minute = int(m.group(1)), int(m.group(2))
        if hour > 23 or minute > 59:
            return m.group(0)
        h_word = cardinal(hour)
        if minute == 0:
            return f"{h_word} ноль-ноль"
        h_unit = plural_form(hour, "час", "часа", "часов")
        m_word = cardinal(minute, gender="f")
        m_unit = plural_form(minute, "минута", "минуты", "минут")
        return f"{h_word} {h_unit} {m_word} {m_unit}"

    return _TIME_RE.sub(repl, text)


def normalize_models_and_acronyms(text: str) -> str:
    def repl_model(m: re.Match[str]) -> str:
        code, num_s = m.group(1), m.group(2)
        if code.upper() not in TECH_ACRONYMS:
            return m.group(0)
        return f"{spell_acronym(code)} {digit_words(num_s)}"

    out = _MODEL_NUM_RE.sub(repl_model, text)
    out = _ACRONYM_RE.sub(lambda m: spell_acronym(m.group(1)), out)
    return _LATIN_DASH_NUM_RE.sub(lambda m: f"{m.group(1)} {m.group(2)}", out)


def normalize_spaced_numbers(text: str) -> str:
    return _SPACED_THOUSANDS_RE.sub(
        lambda m: re.sub(r"[ \u00a0\u202f]+", "", m.group(0)), text
    )


def _year_case(prep: str, noun: str) -> str:
    n_low, p_low = noun.lower(), prep.lower()
    if n_low in ("года", "годов"):
        return "g"
    if n_low in ("году", "годах"):
        return "d" if p_low in ("к", "ко") else "p"
    if n_low == "годе":
        return "p"
    if n_low == "годом":
        return "i"
    if n_low in ("г.", "г", "гг.", "гг"):
        if p_low in ("в", "во", "на", "о", "об", "при"):
            return "p"
        if p_low in ("к", "ко"):
            return "d"
        if p_low in ("до", "с", "со", "от", "около", "после"):
            return "g"
    return preposition_case(prep, n_low) if prep else "n"


def normalize_years(text: str) -> str:
    def repl_range(m: re.Match[str]) -> str:
        prep, y1, y2, noun = m.group(1) or "", int(m.group(2)), int(m.group(3)), m.group(4)
        valid_4 = 1000 <= y1 <= 2999 and 1000 <= y2 <= 2999
        valid_2 = 0 <= y1 <= 99 and 0 <= y2 <= 99
        valid_mix = 1000 <= y1 <= 2999 and 0 <= y2 <= 99
        if not (valid_4 or valid_2 or valid_mix):
            return m.group(0)
        case = _year_case(prep, noun)
        tail = "годах" if noun.lower().startswith("гг") and case == "p" else (
            "годов" if noun.lower().startswith("гг") else noun
        )
        return f"{prep + ' ' if prep else ''}{ordinal(y1, case=case)}, {ordinal(y2, case=case)} {tail}"

    def repl_single(m: re.Match[str]) -> str:
        prep, year, noun = m.group(1) or "", int(m.group(2)), m.group(3)
        if not (1000 <= year <= 2999):
            return m.group(0)
        case = _year_case(prep, noun)
        tail = ("году" if case == "p" else ("года" if case == "g" else "год")) if noun.lower() in ("г.", "г") else noun
        return f"{prep + ' ' if prep else ''}{ordinal(year, case=case)} {tail}"

    def repl_short(m: re.Match[str]) -> str:
        prep, yy, noun = m.group(1), int(m.group(2)), m.group(3)
        case = _year_case(prep, noun)
        return f"{prep} {ordinal(yy, case=case)} {noun}"

    out = _YEAR_RANGE_RE.sub(repl_range, text)
    out = _YEAR_SINGLE_RE.sub(repl_single, out)
    return _SHORT_YEAR_PREP_RE.sub(repl_short, out)


def normalize_ordinal_suffixes(text: str) -> str:
    def repl(m: re.Match[str]) -> str:
        prep, num, sfx, nxt = m.group(1) or "", int(m.group(2)), m.group(3), m.group(4) or ""
        word = ordinal_from_suffix(num, sfx, nxt, prep)
        return f"{prep + ' ' if prep else ''}{word}{' ' + nxt if nxt else ''}"

    return _ORDINAL_SFX_RE.sub(repl, text)


def normalize_roman(text: str) -> str:
    def repl_range(m: re.Match[str]) -> str:
        prep, v1, v2, noun = m.group(1) or "", roman_to_int(m.group(2)), roman_to_int(m.group(3)), m.group(4)
        if v1 is None or v2 is None:
            return m.group(0)
        _, case, _ = noun_agreement(noun, prep or None)
        if case == "n" and noun.lower() == "веках":
            case = "p"
        elif case == "n" and noun.lower() == "веков":
            case = "g"
        return f"{prep + ' ' if prep else ''}{ordinal(v1, case=case)}, {ordinal(v2, case=case)} {noun}"

    def repl_before(m: re.Match[str]) -> str:
        prep, val, noun = m.group(1) or "", roman_to_int(m.group(2)), m.group(3)
        if val is None or noun.lower() not in ROMAN_CONTEXT_NOUNS:
            return m.group(0)
        gender, case, _ = noun_agreement(noun, prep or None)
        if noun.lower() == "века" and not prep:
            gender, case = "m", "g"
        return f"{prep + ' ' if prep else ''}{ordinal(val, case=case, gender=gender)} {noun}"

    def repl_after(m: re.Match[str]) -> str:
        left, val = m.group(1), roman_to_int(m.group(2))
        low = left.lower()
        if val is None or (low not in ROMAN_CONTEXT_NOUNS and low not in ROMAN_RULERS):
            return m.group(0)
        gender, case, _ = noun_agreement(left, None)
        if low in ROMAN_RULERS:
            gender = "f" if low in ("екатерина", "елизавета", "анна") else "m"
        elif low.startswith("глав"):
            gender = "f"
        return f"{left} {ordinal(val, case=case, gender=gender)}"

    out = _ROMAN_RANGE_RE.sub(repl_range, text)
    return _ROMAN_AFTER_RE.sub(repl_after, _ROMAN_BEFORE_RE.sub(repl_before, out))
