"""Russian linguistic helpers (num2words + pymorphy3) for TTS normalization."""

from __future__ import annotations

from functools import lru_cache
from num2words import num2words

from friday.tts_units_data import (
    LETTER_SPELLING,
    PREP_CASE,
    UNIT_GEN_PLURAL_OVERRIDES,
)

MAX_FULL_CARDINAL = 999_999_999_999

_DIGIT_WORDS = (
    "ноль", "один", "два", "три", "четыре",
    "пять", "шесть", "семь", "восемь", "девять",
)
_CYR_TO_NW_CASE = {
    "nomn": "n", "gent": "g", "datv": "d",
    "accs": "a", "ablt": "i", "loct": "p",
}
_NW_TO_CYR_CASE = {v: k for k, v in _CYR_TO_NW_CASE.items()}
_GENDER_MAP = {"masc": "m", "femn": "f", "neut": "n"}


@lru_cache(maxsize=1)
def _morph():
    import pymorphy3

    return pymorphy3.MorphAnalyzer(lang="ru")


@lru_cache(maxsize=4096)
def _analyze(word: str):
    return _morph().parse(word)


def _best_noun_parse(word: str):
    parses = _analyze(word.lower())
    for p in parses:
        if p.tag.POS in ("NOUN", "NPRO"):
            return p
    return parses[0] if parses else None


def plural_form(n: int, one: str, few: str, many: str) -> str:
    m100 = abs(n) % 100
    m10 = abs(n) % 10
    if 11 <= m100 <= 19:
        return many
    if m10 == 1:
        return one
    if 2 <= m10 <= 4:
        return few
    return many


def digit_words(digits: str) -> str:
    return " ".join(_DIGIT_WORDS[int(ch)] for ch in digits if ch.isdigit())


def cardinal(
    n: int,
    *,
    case: str = "n",
    gender: str = "m",
    animate: bool = False,
    bare_thousand: bool = False,
) -> str:
    """Convert an integer to Russian cardinal words in the requested case/gender."""
    if n < 0:
        return f"минус {cardinal(-n, case=case, gender=gender, animate=animate, bare_thousand=bare_thousand)}"
    if n > MAX_FULL_CARDINAL:
        return digit_words(str(n))
    # Work around num2words gender quirk for exact million/billion ("одна миллиард").
    eff_gender = gender
    if n >= 1000 and (n % 10 not in (1, 2) or n % 100 in (11, 12)):
        eff_gender = "m"
    if n >= 1_000_000 and n % 1000 == 0:
        eff_gender = "m"
    word = str(num2words(n, lang="ru", case=case, gender=eff_gender, animate=animate))
    if bare_thousand and 1000 <= n < 2000 and case in ("n", "g", "d", "a", "i", "p"):
        for prefix in ("одна ", "одной ", "одну "):
            if word.startswith(prefix):
                return word[len(prefix):]
    return word


def ordinal(
    n: int,
    *,
    case: str = "n",
    gender: str = "m",
    plural: bool = False,
    animate: bool = False,
) -> str:
    """Convert an integer to Russian ordinal words in the requested case/gender."""
    if n < 0:
        return f"минус {ordinal(-n, case=case, gender=gender, plural=plural, animate=animate)}"
    if n > MAX_FULL_CARDINAL:
        return digit_words(str(n))
    return str(
        num2words(
            n,
            lang="ru",
            to="ordinal",
            case=case,
            gender=gender,
            plural=plural,
            animate=animate,
        )
    )


def decimal_phrase(
    sign: str,
    whole_s: str,
    frac_s: str,
    *,
    bare_thousand: bool = False,
) -> str:
    """Format a signed or unsigned decimal number into natural Russian."""
    whole_n = int(whole_s)
    frac_n = int(frac_s)
    if whole_n == 0 and frac_n == 0:
        return "ноль"
    prefix = "минус " if sign == "-" else ("плюс " if sign == "+" else "")
    if len(whole_s) > 12 or len(frac_s) > 3:
        frac_spoken = digit_words(frac_s) if frac_s.startswith("0") else cardinal(frac_n, bare_thousand=True)
        return f"{prefix}{cardinal(whole_n)} точка {frac_spoken}"
    whole_unit = plural_form(whole_n, "целая", "целых", "целых")
    whole_word = cardinal(whole_n, gender="f", bare_thousand=bare_thousand)
    if len(frac_s) == 1:
        frac_unit = plural_form(frac_n, "десятая", "десятых", "десятых")
    elif len(frac_s) == 2:
        frac_unit = plural_form(frac_n, "сотая", "сотых", "сотых")
    else:
        frac_unit = plural_form(frac_n, "тысячная", "тысячных", "тысячных")
    frac_word = cardinal(frac_n, gender="f")
    return f"{prefix}{whole_word} {whole_unit} {frac_word} {frac_unit}"


@lru_cache(maxsize=2048)
def inflect_noun(lemma_or_word: str, case: str, *, plural: bool = False) -> str:
    """Inflect a simple noun (first word if phrase) into `case` (`g`,`d`,...)."""
    if case == "n" and not plural:
        return lemma_or_word
    parts = lemma_or_word.split(" ", 1)
    head = parts[0]
    p = _best_noun_parse(head)
    if p is None:
        return lemma_or_word
    cyr_case = _NW_TO_CYR_CASE.get(case, "nomn")
    grammemes = {cyr_case, "plur" if plural else "sing"}
    inflected = p.inflect(grammemes)
    if inflected is None:
        inflected = p.inflect({cyr_case})
    new_head = inflected.word if inflected else head
    return new_head if len(parts) == 1 else f"{new_head} {parts[1]}"


def unit_noun_form(
    n_abs: int,
    one: str,
    few: str,
    many: str,
    *,
    case: str = "n",
) -> str:
    """Choose the noun form for integer `n_abs` under optional preposition case."""
    if case == "n":
        return plural_form(n_abs, one, few, many)
    if case == "g":
        if n_abs % 10 == 1 and n_abs % 100 != 11:
            return inflect_noun(one, "g", plural=False)
        return UNIT_GEN_PLURAL_OVERRIDES.get(one) or many
    use_plural = not (n_abs % 10 == 1 and n_abs % 100 != 11)
    if " " in one:
        head, tail = one.split(" ", 1)
        return f"{inflect_noun(head, case, plural=use_plural)} {tail}"
    return inflect_noun(one, case, plural=use_plural)


def preposition_case(prep: str | None, next_word: str = "") -> str:
    """Resolve grammatical case governed by `prep`, disambiguating dual prepositions."""
    if not prep:
        return "n"
    p_low = prep.lower()
    if p_low in ("в", "во", "на"):
        parse = _best_noun_parse(next_word) if next_word else None
        if parse is not None and parse.tag.case == "accs":
            return "a"
        return "p"
    if p_low in ("с", "со"):
        parse = _best_noun_parse(next_word) if next_word else None
        if parse is not None and parse.tag.case == "ablt":
            return "i"
        return "g"
    if p_low == "по":
        return "d"
    return PREP_CASE.get(p_low, "n")


def noun_agreement(next_word: str, prep: str | None = None) -> tuple[str, str, bool]:
    """Return (gender, case, animate) for a cardinal preceding `next_word`."""
    parse = _best_noun_parse(next_word)
    gender = _GENDER_MAP.get(parse.tag.gender, "m") if parse else "m"
    animate = bool(parse and parse.tag.animacy == "anim")
    case = preposition_case(prep, next_word)
    if case == "a" and gender == "m" and not animate:
        animate = False
    return gender, case, animate


def ordinal_from_suffix(
    n: int,
    suffix: str,
    next_word: str = "",
    prep: str = "",
) -> str:
    """Format `<n>-<suffix>` ordinal using Russian suffix + noun context."""
    sfx = suffix.lower()
    parse = _best_noun_parse(next_word) if next_word else None
    noun_gender = _GENDER_MAP.get(parse.tag.gender, "m") if parse else "m"
    noun_plur = bool(parse and parse.tag.number == "plur")
    prep_c = preposition_case(prep, next_word) if prep else ""

    if sfx in ("х", "ых", "их"):
        case = prep_c if prep_c in ("g", "p", "a") else "g"
        return ordinal(n, case=case, plural=True)
    if sfx == "ми":
        return ordinal(n, case="i", plural=True)
    if sfx in ("е", "ое", "ее"):
        if noun_plur or (not next_word and sfx == "е" and n >= 20 and n % 10 == 0):
            return ordinal(n, case="n", plural=True)
        return ordinal(n, case="n", gender="n")
    if sfx == "го":
        return ordinal(n, case="g", gender=noun_gender if noun_gender != "f" else "m")
    if sfx == "му":
        return ordinal(n, case="d", gender=noun_gender if noun_gender != "f" else "m")
    if sfx == "м":
        case = "p" if prep.lower() in ("в", "во", "на", "о", "об", "обо", "при") else "i"
        return ordinal(n, case=case, gender=noun_gender if noun_gender != "f" else "m")
    if sfx in ("я", "ая"):
        return ordinal(n, case="n", gender="f")
    if sfx in ("ю", "ую"):
        return ordinal(n, case="a", gender="f")
    if sfx in ("ой", "й"):
        if noun_gender == "f" and prep_c in ("g", "d", "i", "p"):
            return ordinal(n, case=prep_c, gender="f")
        if prep_c == "a" and noun_gender == "m" and sfx == "й":
            return ordinal(n, case="a", gender="m", animate=False)
        return ordinal(n, case="n", gender="m")
    return ordinal(n, case=prep_c or "n", gender=noun_gender)


def spell_acronym(token: str) -> str:
    """Spell an uppercase Latin acronym (`RTX` -> `эр-тэ-икс`)."""
    parts = [LETTER_SPELLING[ch] for ch in token.upper() if ch in LETTER_SPELLING]
    return "-".join(parts) if parts else token


def roman_to_int(token: str) -> int | None:
    """Parse standard uppercase Roman numeral 1..3999, or None if invalid."""
    if not token or not token.isupper():
        return None
    values = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
    total, prev = 0, 0
    for ch in reversed(token):
        val = values.get(ch)
        if val is None:
            return None
        total = total - val if val < prev else total + val
        prev = val
    if not (1 <= total <= 3999) or _int_to_roman(total) != token:
        return None
    return total


def _int_to_roman(num: int) -> str:
    table = (
        (1000, "M"), (900, "CM"), (500, "D"), (400, "CD"),
        (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
        (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"),
    )
    out: list[str] = []
    for val, sym in table:
        while num >= val:
            out.append(sym)
            num -= val
    return "".join(out)
