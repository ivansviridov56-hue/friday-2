"""Privacy checks for the desktop assistant's INFO and WARNING logs."""
import asyncio
import logging

import pytest

from friday.assistant import Turn
from friday.launcher_catalog import LauncherCatalog
from friday.launcher_commands import parse_launcher_command
from friday.llm import Reply
from friday.music_commands import parse_music_command
from friday.screen_request import is_screen_request
from friday.tts import speak_async
from friday.wave_cards import parse_wave_card_request
from friday.wave_request import is_wave_request, parse_wave_mood
from friday.windows_commands import parse_windows_command


@pytest.mark.parametrize("flag", [None, "0", "true", "typo", "1"])
def test_only_explicit_opt_in_logs_turns(monkeypatch, caplog, flag):
    from friday.turn_log import log_turn

    if flag is None:
        monkeypatch.delenv("LOG_DIALOGUE", raising=False)
    else:
        monkeypatch.setenv("LOG_DIALOGUE", flag)
    with caplog.at_level(logging.INFO):
        log_turn(None)
        assert not caplog.records
        log_turn(Turn("private input", Reply("private answer", "provider-a", 371)))
        log_turn(Turn("private command", None, "private confirmation"))
        log_turn(Turn("private retry", None))
    for value in ("private input", "private answer", "private command",
                  "private confirmation", "private retry"):
        assert (value in caplog.text) == (flag == "1")
    assert "provider-a" in caplog.text and "371" in caplog.text
    assert "local" in caplog.text and "unavailable" in caplog.text


@pytest.mark.parametrize("parse,phrase", [
    (parse_music_command, "выключи музыку"),
    (parse_windows_command, "выключи звук"),
    (is_screen_request, "что на экране"),
    (is_wave_request, "включи мою волну"),
    (parse_wave_mood, "включи мою спокойную волну"),
    (parse_wave_card_request, "включи волну для работы"),
    (lambda phrase: parse_launcher_command(phrase, LauncherCatalog()), "открой браузер"),
])
def test_local_match_does_not_repeat_input(parse, phrase, caplog):
    with caplog.at_level(logging.INFO):
        assert parse(phrase)
    assert phrase not in caplog.text


def test_speech_error_does_not_quote_reply(caplog):
    def fail(text):
        raise ValueError(text)

    assert asyncio.run(speak_async("Секретная фраза", bytes, engine=fail)) == 0
    assert "ValueError" in caplog.text
    assert "Секретная" not in caplog.text
