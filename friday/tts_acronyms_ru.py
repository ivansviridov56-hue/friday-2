"""Spoken form of Russian acronyms (МКС, США) and 'Спутник-1' style names."""
from __future__ import annotations

import re

_LETTER_NAMES = {
    "А": "а", "Б": "бэ", "В": "вэ", "Г": "гэ", "Д": "дэ", "Е": "е", "Ж": "жэ",
    "З": "зэ", "И": "и", "Й": "и-краткое", "К": "ка", "Л": "эл", "М": "эм",
    "Н": "эн", "О": "о", "П": "пэ", "Р": "эр", "С": "эс", "Т": "тэ", "У": "у",
    "Ф": "эф", "Х": "ха", "Ц": "цэ", "Ч": "че", "Ш": "ша", "Щ": "ща", "Ы": "ы",
    "Э": "э", "Ю": "ю", "Я": "я",
}
_VOWELS = frozenset("АЕЁИОУЫЭЮЯ")
# Acronyms with vowels that people still say letter by letter.
SPELLED_WITH_VOWELS = frozenset(
    {"США", "ОАЭ", "ЕГЭ", "ОГЭ", "МГУ", "ИИ", "АЭС", "ГЭС", "СМИ", "ЦРУ", "ЕС", "ИП", "ЕАЭС", "ГИА"}
)
_OVERRIDES = {"США": "сэ-шэ-а"}
_ACRONYM_RE = re.compile(r"(?<![А-Яа-яЁёA-Za-z0-9-])([А-ЯЁ]{2,6})(?![А-Яа-яЁёA-Za-z0-9])")
_WORD_DASH_NUM_RE = re.compile(r"(?<=[А-Яа-яЁё])-(?=\d)")
_LATIN_DASH_NUM_RE = re.compile(r"\b([A-Za-z]{2,})-(\d+)\b")


def _spell(token: str) -> str:
    return "-".join(_LETTER_NAMES[ch] for ch in token if ch in _LETTER_NAMES)


def _repl(m: re.Match[str]) -> str:
    token = m.group(1)
    if token in _OVERRIDES:
        return _OVERRIDES[token]
    if token in SPELLED_WITH_VOWELS or not any(ch in _VOWELS for ch in token):
        return _spell(token)
    return token


def normalize_cyrillic_acronyms(text: str) -> str:
    """'МКС и США' -> 'эм-ка-эс и сэ-шэ-а'; vowel-less caps and a short list are spelled."""
    return _ACRONYM_RE.sub(_repl, text)


def normalize_word_dash_numbers(text: str) -> str:
    """Detach word-dash-number hyphens ('Спутник-1', 'Blink-182') after case agreement."""
    out = _WORD_DASH_NUM_RE.sub(" ", text)
    return _LATIN_DASH_NUM_RE.sub(lambda m: f"{m.group(1)} {m.group(2)}", out)
