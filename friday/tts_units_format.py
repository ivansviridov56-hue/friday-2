"""Format temperatures, currencies and physical units into Russian words."""

from __future__ import annotations

import re

from friday.tts_numbers_ru import (
    cardinal,
    decimal_phrase,
    plural_form,
    preposition_case,
    unit_noun_form,
)
from friday.tts_units_data import CURRENCIES, UNITS

OBLIQUE_SYMBOL_PREPS = frozenset(
    {"до", "от", "около", "без", "кроме", "более", "менее", "свыше", "после", "к", "ко", "ниже", "выше"}
)

_TEMP_RE = re.compile(
    r"(?:\b(до|от|около|к|ко|ниже|выше)\s+)?"
    r"(?:(минус|плюс)\s+)?"
    r"(?<![A-Za-zА-Яа-яЁё0-9])([+-]?)(\d+(?:[.,]\d+)?)\s*°\s*([CСFKК])?"
    r"(?![А-Яа-яЁёA-Za-z])",
    re.IGNORECASE,
)
_CURR_PREFIX_RE = re.compile(
    r"(?:\b(до|от|около|без|к|ко)\s+)?"
    r"(?<![A-Za-zА-Яа-яЁё0-9])(?:([+-])\s*)?([$€£¥₽₴])\s*(\d+(?:[.,]\d+)?)(?!\d)"
)
_CURR_SUFFIX_RE = re.compile(
    r"(?:\b(до|от|около|без|к|ко)\s+)?"
    r"(?<![A-Za-zА-Яа-яЁё0-9])([+-]?)(\d+(?:[.,]\d+)?)\s*"
    r"(USD|EUR|RUB|BYN|руб\.?|[$€£¥₽₴])(?![A-Za-zА-Яа-яЁё])",
    re.IGNORECASE,
)
_UNIT_ALT = "|".join(re.escape(k) for k in sorted(UNITS, key=len, reverse=True))
_SCALE_UNITS = frozenset({"тыс", "млн", "млрд", "трлн"})
_SCALE_CURRENCY_GEN_PL = {
    "₽": "рублей", "руб": "рублей", "$": "долларов",
    "€": "евро", "£": "фунтов", "¥": "иен",
}
_UNIT_RE = re.compile(
    r"(?:\b(до|от|около|без|более|менее|свыше|после|к|ко)\s+)?"
    r"(?<![A-Za-zА-Яа-яЁё0-9])([+-]?)(\d+(?:[.,]\d+)?)\s*("
    + _UNIT_ALT
    + r")(?:\.(?=(?-i:\s*[a-zа-яё,\d$€₽£¥])))?(?:\s*(₽|руб\.?|\$|€|£|¥))?(?![A-Za-zА-Яа-яЁё])",
    re.IGNORECASE,
)
_UNIT_LOOKUP = {k.lower(): v for k, v in UNITS.items()}
_CURR_LOOKUP = {k.lower(): v for k, v in CURRENCIES.items()}


def normalize_temperatures(text: str) -> str:
    def repl(m: re.Match[str]) -> str:
        prep, word_sign, sym_sign, num_s, scale = (
            m.group(1) or "",
            (m.group(2) or "").lower(),
            m.group(3),
            m.group(4),
            (m.group(5) or "").upper(),
        )
        sign = "-" if word_sign == "минус" else ("+" if word_sign == "плюс" else sym_sign)
        case = (
            preposition_case(prep)
            if prep and prep.lower() in OBLIQUE_SYMBOL_PREPS
            else "n"
        )
        scale_word = {
            "C": " Цельсия",
            "С": " Цельсия",
            "F": " Фаренгейта",
            "K": " Кельвина",
            "К": " Кельвина",
        }.get(scale, "")
        if "." in num_s or "," in num_s:
            whole_s, frac_s = re.split(r"[.,]", num_s, maxsplit=1)
            spoken = decimal_phrase(sign, whole_s, frac_s)
            return f"{prep + ' ' if prep else ''}{spoken} градуса{scale_word}"
        val = int(num_s)
        if val == 0:
            sign = ""
        prefix = "минус " if sign == "-" else ("плюс " if sign == "+" else "")
        n_word = cardinal(val, case=case, gender="m")
        deg = unit_noun_form(val, "градус", "градуса", "градусов", case=case) + scale_word
        return f"{prep + ' ' if prep else ''}{prefix}{n_word} {deg}"

    return _TEMP_RE.sub(repl, text)


def _format_currency(prep: str, sign: str, num_s: str, sym: str) -> str:
    spec_pair = _CURR_LOOKUP.get(sym.rstrip(".").lower()) or _CURR_LOOKUP.get(sym.lower())
    if spec_pair is None:
        return num_s
    main_spec, sub_spec = spec_pair
    one, few, many, dec_sg, gender = main_spec
    case = (
        preposition_case(prep)
        if prep and not sign and prep.lower() in OBLIQUE_SYMBOL_PREPS
        else "n"
    )
    lead = f"{prep} " if prep else ""
    if "." in num_s or "," in num_s:
        whole_s, frac_s = re.split(r"[.,]", num_s, maxsplit=1)
        if len(frac_s) == 2 and sub_spec is not None and case == "n" and not sign:
            w_val, f_val = int(whole_s), int(frac_s)
            w_part = (
                f"{cardinal(w_val, gender=gender, bare_thousand=True)} "
                f"{plural_form(w_val, one, few, many)}"
            )
            if f_val == 0:
                return f"{lead}{w_part}"
            s_one, s_few, s_many, _, s_gen = sub_spec
            f_part = (
                f"{cardinal(f_val, gender=s_gen)} {plural_form(f_val, s_one, s_few, s_many)}"
            )
            return f"{lead}{w_part} {f_part}"
        return f"{lead}{decimal_phrase(sign, whole_s, frac_s, bare_thousand=True)} {dec_sg}"
    val = int(num_s)
    prefix = "минус " if (sign == "-" and val > 0) else ("плюс " if (sign == "+" and val > 0) else "")
    word = cardinal(val, case=case, gender=gender, bare_thousand=True)
    noun = unit_noun_form(val, one, few, many, case=case)
    return f"{lead}{prefix}{word} {noun}"


def normalize_currencies(text: str) -> str:
    out = _CURR_PREFIX_RE.sub(
        lambda m: _format_currency(m.group(1) or "", m.group(2) or "", m.group(4), m.group(3)),
        text,
    )
    return _CURR_SUFFIX_RE.sub(
        lambda m: _format_currency(m.group(1) or "", m.group(2), m.group(3), m.group(4)),
        out,
    )


def normalize_units(text: str) -> str:
    def repl(m: re.Match[str]) -> str:
        prep, sign, num_s, unit_raw, tail_curr = (
            m.group(1) or "",
            m.group(2),
            m.group(3),
            m.group(4),
            m.group(5) or "",
        )
        u_low = unit_raw.lower()
        one, few, many, dec_sg, gender = _UNIT_LOOKUP[u_low]
        curr_word = _SCALE_CURRENCY_GEN_PL.get(tail_curr.rstrip(".").lower()) if u_low in _SCALE_UNITS else None
        curr_tail = f" {curr_word}" if curr_word else (f" {tail_curr}" if tail_curr else "")
        case = (
            preposition_case(prep)
            if prep and not sign and prep.lower() in OBLIQUE_SYMBOL_PREPS
            else "n"
        )
        lead = f"{prep} " if prep else ""
        if "." in num_s or "," in num_s:
            whole_s, frac_s = re.split(r"[.,]", num_s, maxsplit=1)
            return f"{lead}{decimal_phrase(sign, whole_s, frac_s, bare_thousand=True)} {dec_sg}{curr_tail}"
        val = int(num_s)
        prefix = "минус " if (sign == "-" and val > 0) else ("плюс " if (sign == "+" and val > 0) else "")
        word = cardinal(val, case=case, gender=gender, bare_thousand=True)
        noun = unit_noun_form(val, one, few, many, case=case)
        return f"{lead}{prefix}{word} {noun}{curr_tail}"

    return _UNIT_RE.sub(repl, text)
