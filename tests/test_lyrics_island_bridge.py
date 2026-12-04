from friday.island_bridge import IslandBridge
from friday.ui_events import LyricsFrameChanged, UiEventBus


class FakeIsland:
    """Records every call as (method name, *arguments)."""

    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def __getattr__(self, name: str):
        def record(*args) -> None:
            self.calls.append((name, *args))

        return record


def _start() -> tuple[UiEventBus, FakeIsland, IslandBridge]:
    bus = UiEventBus()
    island = FakeIsland()
    bridge = IslandBridge(bus, island)  # type: ignore[arg-type]
    bridge.start()
    return bus, island, bridge


def test_lyrics_frame_goes_to_the_island() -> None:
    bus, island, _ = _start()
    bus.publish(LyricsFrameChanged(2, "now", "later"))
    assert island.calls == [("set_lyrics", 2, "now", "later")]


def test_an_empty_frame_is_forwarded_too() -> None:
    bus, island, _ = _start()
    bus.publish(LyricsFrameChanged(-1, "", ""))
    assert island.calls == [("set_lyrics", -1, "", "")]


def test_nothing_is_forwarded_after_close() -> None:
    bus, island, bridge = _start()
    bridge.close()
    bus.publish(LyricsFrameChanged(0, "a", "b"))
    assert island.calls == []
