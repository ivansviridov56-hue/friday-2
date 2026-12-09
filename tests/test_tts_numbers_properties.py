"""Property and robustness tests for Russian TTS text normalization."""

from __future__ import annotations

import random
import re
import time

from friday.tts_numbers import normalize_for_speech

BANNED_RAW_SYMBOLS = set("+=%№°$€/–—…")

_RANDOM_FRAGMENTS = (
    "привет", "погода", "сегодня", "завтра", "минута", "минут", "градус",
    "25 °C", "-0 °C", "+15%", "1/2", "3/4", "14:00", "09:05", "12.12.2026",
    "1 500", "1 000 000", "Python 3.12", "192.168.0.1", "$5", "5 €", "№5",
    "2 + 2 = 4", "+7 999 123-45-67", "RTX 5050", "Blink-182", "XXI век",
    "10–15", "—", "…", "/", "3-го числа", "5-й этаж",
    "123456789012345678901234567890",
)

_HOSTILE_INPUTS = (
    "",
    "   ",
    "+++ === %%% №№№ °°° $$$ €€€ /// ––– ——— ………",
    "1234567890" * 8,
    "9" * 60 + " °C",
    "+0 -0 -0.0 +0.0 0/0 0/1 1/0",
    "99.99.9999 99:99 999.999.999.999",
    "в №5 +100% = $50 / €20 – 30 — 40… °C",
    "2024–2025—2026/2027",
    "²³½¼",
)


def _assert_clean_output(text: str, out: str) -> None:
    assert isinstance(out, str)
    assert not any(ch.isdigit() for ch in out), f"digits left in {out!r} from {text!r}"
    leftover = [ch for ch in out if ch in BANNED_RAW_SYMBOLS]
    assert not leftover, f"raw symbols {leftover!r} left in {out!r} from {text!r}"


def test_hostile_inputs_never_raise_and_leave_no_digits_or_banned_symbols() -> None:
    for raw in _HOSTILE_INPUTS:
        # Superscripts ²³¼½ should either pass cleanly without digits or stay safe; ASCII digits forbidden.
        out = normalize_for_speech(raw)
        if not any(ch in raw for ch in "²³½¼"):
            _assert_clean_output(raw, out)
        else:
            assert not re.search(r"[0-9]", out)


def test_fuzz_combinations_preserve_safety_invariants() -> None:
    rng = random.Random(48_48_3)
    for _ in range(150):
        parts = [rng.choice(_RANDOM_FRAGMENTS) for _ in range(rng.randint(1, 8))]
        sep = rng.choice((" ", ", ", " — ", " / ", " "))
        sample = sep.join(parts)
        out = normalize_for_speech(sample)
        _assert_clean_output(sample, out)


def test_russian_word_order_is_preserved() -> None:
    phrases = (
        ("Сегодня в 14:00 температура 25 °C, а цена билета 1 500 ₽.", ["Сегодня", "температура", "а", "цена", "билета"]),
        ("Встреча с 5 января по 7 января в корпусе №5 в 09:05.", ["Встреча", "января", "января", "корпусе"]),
        ("Версия Python 3.12 стоит на сервере 192.168.0.1 уже 3 часа.", ["Версия", "стоит", "сервере", "уже", "часа"]),
        ("Скорость ветра 10–15 м/с, влажность 80%, давление в норме.", ["Скорость", "ветра", "влажность", "давление", "норме"]),
    )
    for src, words in phrases:
        out = normalize_for_speech(src)
        pos = 0
        for w in words:
            idx = out.find(w, pos)
            assert idx != -1, f"word {w!r} missing or reordered in {out!r}"
            pos = idx + len(w)


def test_overlong_input_finishes_quickly() -> None:
    long_text = " ".join(["12345678901234567890 25 °C +7 999 123-45-67"] * 25)
    t0 = time.perf_counter()
    out = normalize_for_speech(long_text)
    elapsed_ms = (time.perf_counter() - t0) * 1000
    _assert_clean_output(long_text, out)
    assert elapsed_ms < 500
