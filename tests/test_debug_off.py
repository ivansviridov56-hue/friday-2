"""FRIDAY_OFF: parts of the app can be switched off to find a slowdown."""

from __future__ import annotations

import logging

from friday.debug_off import ENV_NAME, parse_off, switched_off


def test_nothing_is_off_by_default() -> None:
    assert switched_off({}) == frozenset()
    assert parse_off(None) == frozenset()
    assert parse_off("") == frozenset()


def test_names_are_split_by_commas_ignoring_case_and_spaces() -> None:
    assert parse_off(" Island , POLLERS ") == {"island", "pollers"}


def test_known_names_are_returned() -> None:
    assert switched_off({ENV_NAME: "island,music,assistant,pollers"}) == {
        "island",
        "music",
        "assistant",
        "pollers",
    }


def test_an_unknown_name_is_reported_and_ignored(caplog) -> None:
    with caplog.at_level(logging.WARNING):
        assert switched_off({ENV_NAME: "island,isalnd"}) == {"island"}
    assert "isalnd" in caplog.text


def test_voice_checks_the_switches_before_starting_each_part() -> None:
    from pathlib import Path

    text = (Path(__file__).resolve().parent.parent / "friday" / "voice.py").read_text(
        encoding="utf-8"
    )
    assert '"island" not in off and island.start()' in text
    assert text.count('"pollers" not in off') == 3
    assert '"assistant" not in off' in text


def test_music_off_skips_only_the_feeders_and_keeps_the_island_process() -> None:
    from pathlib import Path

    text = (Path(__file__).resolve().parent.parent / "friday" / "voice.py").read_text(
        encoding="utf-8"
    )
    head, tail = text.split('if "music" not in off:', 1)
    assert "island_bridge = IslandBridge(bus, island)" in head  # the process and bridge stay
    assert head.rstrip().endswith("island_bridge.start()")
    for feeder in ("LyricsSwitch(", "TrackPublisher(", "PlayerControl(", "YandexAudioWatcher("):
        assert feeder in tail and feeder not in head


def test_each_music_feeder_has_its_own_switch() -> None:
    from pathlib import Path

    assert {"lyrics", "track", "notif", "audio"} <= switched_off(
        {ENV_NAME: "lyrics,track,notif,audio"}
    )
    text = (Path(__file__).resolve().parent.parent / "friday" / "voice.py").read_text(
        encoding="utf-8"
    )
    for name, feeder in (
        ("lyrics", "LyricsSwitch("),
        ("track", "TrackPublisher("),
        ("notif", "NotifPublisher("),
        ("audio", "YandexAudioWatcher("),
    ):
        guard = f'if "{name}" not in off:'
        assert guard in text
        assert text.index(guard) < text.index(feeder, text.index(guard))
