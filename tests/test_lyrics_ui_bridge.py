from friday.ui_bridge import UiBridge
from friday.ui_events import LyricsFrameChanged


def test_window_ignores_lyrics_quietly(caplog) -> None:
    scripts: list[str] = []
    bridge = UiBridge(scripts.append)
    bridge.mark_ready()
    with caplog.at_level("WARNING"):
        bridge.on_event(LyricsFrameChanged(0, "a", "b"))
    assert scripts == []
    assert "unknown UI event" not in caplog.text
