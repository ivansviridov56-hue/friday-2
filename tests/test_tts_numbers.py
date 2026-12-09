"""Tests for Russian number/unit/date/time verbalization for Silero TTS."""

from __future__ import annotations

import pytest

from friday.tts_numbers import int_to_words, normalize_for_speech, numbers_to_words
from tests.datasets.tts_numbers_table import TTS_SPEECH_CASES


def test_int_to_words_covers_basics_and_thousands() -> None:
    assert int_to_words(0) == "ноль"
    assert int_to_words(1) == "один"
    assert int_to_words(1, feminine=True) == "одна"
    assert int_to_words(2, feminine=True) == "две"
    assert int_to_words(14) == "четырнадцать"
    assert int_to_words(23) == "двадцать три"
    assert int_to_words(105) == "сто пять"
    assert int_to_words(2026) == "две тысячи двадцать шесть"


def test_weather_temperatures_wind_and_percent() -> None:
    text = "В Мозыре сейчас 0, пасмурно, ощущается как -6, ветер 7 м/с. Сегодня от -3 до +1."
    spoken = numbers_to_words(text)
    assert spoken == (
        "В Мозыре сейчас ноль, пасмурно, ощущается как минус шесть, "
        "ветер семь метров в секунду. Сегодня от минус три до плюс один."
    )
    assert numbers_to_words("ветер 1 м/с, 2 м/с, 21 м/с") == (
        "ветер один метр в секунду, два метра в секунду, двадцать один метр в секунду"
    )
    assert numbers_to_words("вероятность осадков 23%, 1%, 5%") == (
        "вероятность осадков двадцать три процента, один процент, пять процентов"
    )


def test_dates_times_and_decimals() -> None:
    assert numbers_to_words("Сегодня среда, 9 декабря, 01:30.") == (
        "Сегодня среда, девятое декабря, один час тридцать минут."
    )
    assert numbers_to_words("В 21:01 и 09:05, 31 января") == (
        "В двадцать один час одна минута и девять часов пять минут, тридцать первое января"
    )
    assert numbers_to_words("Температура 3.5 градуса") == (
        "Температура три целых пять десятых градуса"
    )


def test_keeps_plain_words_and_hyphenated_names_intact() -> None:
    assert numbers_to_words("Привет, Ростов-на-Дону!") == "Привет, Ростов-на-Дону!"
    assert numbers_to_words("") == ""


def test_reference_table_has_at_least_200_cases() -> None:
    assert len(TTS_SPEECH_CASES) >= 200


@pytest.mark.parametrize(("raw", "expected"), TTS_SPEECH_CASES)
def test_reference_speech_table(raw: str, expected: str) -> None:
    assert normalize_for_speech(raw) == expected
