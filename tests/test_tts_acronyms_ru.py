import pytest

from friday.tts_numbers import normalize_for_speech


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("МКС и США", "эм-ка-эс и сэ-шэ-а"),
        ("ВВС, ФСБ, МГУ", "вэ-вэ-эс, эф-эс-бэ, эм-гэ-у"),
        ("НАСА запустила ракету", "НАСА запустила ракету"),
        ("16 ГБ памяти", "шестнадцать гигабайтов памяти"),
        ("Спутник-1 запущен", "Спутник один запущен"),
        ("Союз-11", "Союз одиннадцать"),
    ],
)
def test_cyrillic_acronyms_and_dash_numbers(text: str, expected: str) -> None:
    assert normalize_for_speech(text) == expected
