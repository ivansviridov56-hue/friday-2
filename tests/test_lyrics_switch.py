"""The lyrics publisher follows the setting."""

from __future__ import annotations

import io

import pytest

from friday.island_bridge import IslandBridge
from friday.island_process import IslandProcess
from friday.lyrics_publisher import EMPTY_FRAME, LyricsPublisher
from friday.lyrics_switch import LyricsSwitch, build_publisher
from friday.settings_service import SettingsService
from friday.settings_store import SettingsStore
from friday.ui_events import LyricsModeChanged, UiEvent, UiEventBus


class FakePublisher:
    def __init__(self) -> None:
        self.started = 0
        self.closed = 0

    def start(self) -> None:
        self.started += 1

    def close(self) -> None:
        self.closed += 1


def make() -> tuple[UiEventBus, LyricsSwitch, list[FakePublisher], list[UiEvent]]:
    bus = UiEventBus()
    built: list[FakePublisher] = []
    seen: list[UiEvent] = []

    def build() -> FakePublisher:
        built.append(FakePublisher())
        return built[-1]

    switch = LyricsSwitch(bus, build)
    switch.start()
    bus.subscribe(seen.append)
    return bus, switch, built, seen


def test_off_builds_nothing() -> None:
    bus, _, built, seen = make()
    bus.publish(LyricsModeChanged("off"))
    assert built == []
    assert EMPTY_FRAME not in seen


def test_one_publisher_for_both_views() -> None:
    bus, _, built, _ = make()
    bus.publish(LyricsModeChanged("one"))
    bus.publish(LyricsModeChanged("two"))
    assert len(built) == 1
    assert built[0].started == 1


def test_off_closes_it_and_clears_the_island() -> None:
    bus, _, built, seen = make()
    bus.publish(LyricsModeChanged("two"))
    bus.publish(LyricsModeChanged("off"))
    assert built[0].closed == 1
    assert EMPTY_FRAME in seen
    bus.publish(LyricsModeChanged("one"))
    assert len(built) == 2


def test_close_stops_and_ignores_later_changes() -> None:
    bus, switch, built, _ = make()
    bus.publish(LyricsModeChanged("one"))
    switch.close()
    bus.publish(LyricsModeChanged("two"))
    assert len(built) == 1
    assert built[0].closed == 1


def test_a_mode_chosen_before_the_start_is_not_lost() -> None:
    bus = UiEventBus()
    bus.publish(LyricsModeChanged("one"))
    fake = FakePublisher()
    LyricsSwitch(bus, lambda: fake).start()
    assert fake.started == 1


def test_real_publisher_is_built_without_starting() -> None:
    assert isinstance(build_publisher(UiEventBus(), None), LyricsPublisher)


def test_choice_is_saved_and_wins_over_env(tmp_path) -> None:
    store = SettingsStore(tmp_path / "settings.json")
    env = {"FRIDAY_ISLAND_LYRICS": "two"}
    first = SettingsService(UiEventBus(), store, env)
    assert first.snapshot()["current"]["lyrics"] == "two"
    assert first.snapshot()["lyrics_modes"] == ["off", "one", "two"]
    assert first.set_lyrics("one") is True
    assert first.set_lyrics("three") is False
    second = SettingsService(UiEventBus(), store, env)
    assert second.snapshot()["current"]["lyrics"] == "one"


@pytest.mark.parametrize("mode", ["off", "one", "two"])
def test_mode_reaches_the_island_process(mode: str) -> None:
    class Proc:
        stdin = io.StringIO()
        stdout = io.StringIO("ready\n")

        def poll(self) -> None:
            return None

        def wait(self, timeout: float | None = None) -> int:
            return 0

        def kill(self) -> None:
            pass

    proc = Proc()
    island = IslandProcess(lambda: proc)
    assert island.start()
    bus = UiEventBus()
    bridge = IslandBridge(bus, island)
    bridge.start()
    bus.publish(LyricsModeChanged(mode))
    assert f"lyricmode {mode}\n" in proc.stdin.getvalue()
    bridge.close()
