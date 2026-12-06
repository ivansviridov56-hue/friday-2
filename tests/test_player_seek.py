"""44e-4b-2: a click on the progress bar becomes a seek of the Yandex Music session."""

from __future__ import annotations

import logging
import threading

from friday.music import NO_ANSWER, NOT_FOUND, SOUGHT, MusicController
from friday.player_control import MAX_WAITING, PlayerControl


class Session:
    def __init__(self, app_id: str, accepted: bool = True) -> None:
        self.app_id = app_id
        self.accepted = accepted
        self.seeks: list[float] = []

    async def seek(self, seconds: float) -> bool:
        self.seeks.append(seconds)
        return self.accepted


def controller(*sessions: Session) -> MusicController:
    async def lister() -> list[Session]:
        return list(sessions)

    return MusicController(lister)  # type: ignore[arg-type]


def test_the_seek_goes_only_to_the_music_session() -> None:
    music, browser = Session("ru.yandex.desktop.music"), Session("Yandex")
    assert controller(browser, music).seek(87.9) == SOUGHT
    assert music.seeks == [87.9]
    assert browser.seeks == []


def test_a_refused_seek_and_a_missing_player_have_their_own_answers() -> None:
    assert controller(Session("yandexmusic", accepted=False)).seek(5.0) == NO_ANSWER
    assert controller(Session("Yandex")).seek(5.0) == NOT_FOUND


class Music:
    def __init__(self, result: str = SOUGHT) -> None:
        self.seeks: list[float] = []
        self.result = result

    def seek(self, seconds: float) -> str:
        self.seeks.append(seconds)
        return self.result

    def toggle(self) -> str:
        return "x"

    def skip_next(self) -> str:
        return "x"

    def skip_previous(self) -> str:
        return "x"


def test_run_one_seeks_and_refreshes() -> None:
    music, refreshed = Music(), []
    control = PlayerControl(music, lambda: refreshed.append(True))
    control.run_one("seek", 42.5)
    assert music.seeks == [42.5]
    assert refreshed == [True]


def test_a_failed_seek_is_only_logged(caplog) -> None:
    control = PlayerControl(Music(NOT_FOUND), lambda: None)
    with caplog.at_level(logging.WARNING, logger="friday.player_control"):
        control.run_one("seek", 1.0)
    assert "seek failed" in caplog.text


def test_a_seek_runs_on_the_control_thread() -> None:
    done = threading.Event()
    music, threads = Music(), []

    def refresh() -> None:
        threads.append(threading.current_thread().name)
        done.set()

    control = PlayerControl(music, refresh)
    control.start()
    control.seek(30.0)
    assert done.wait(2.0)
    control.close()
    assert music.seeks == [30.0]
    assert threads == ["player-control"]


def test_extra_seeks_are_dropped_and_a_closed_control_takes_none(caplog) -> None:
    control = PlayerControl(Music(), lambda: None)  # not started: nothing is taken
    with caplog.at_level(logging.WARNING, logger="friday.player_control"):
        for _ in range(MAX_WAITING + 1):
            control.seek(10.0)
    assert caplog.text.count("dropped") == 1
    control.close()
    control.seek(10.0)  # closed: ignored without a new warning
    assert caplog.text.count("dropped") == 1
