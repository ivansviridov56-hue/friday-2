from friday.ui_events import LyricsFrameChanged, UiEventBus


def test_lyrics_frame_is_immutable() -> None:
    frame = LyricsFrameChanged(0, "a", "b")
    try:
        frame.current = "x"  # type: ignore[misc]
    except AttributeError:
        return
    raise AssertionError("LyricsFrameChanged must be frozen")


def test_lyrics_frame_is_not_replayed_to_a_late_subscriber() -> None:
    bus = UiEventBus()
    bus.publish(LyricsFrameChanged(0, "a", "b"))
    got: list[object] = []
    bus.subscribe(got.append)
    assert got == []
