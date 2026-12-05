"""The panel keeps the last track: while Music shows nothing and after a restart."""

from __future__ import annotations

from pathlib import Path

from friday.cover_publisher import CoverPublisher
from friday.island_buttons import OFF_ALPHA, button_center
from friday.island_model import CAP_H, IslandModel
from friday.island_panel import PANEL_W
from friday.island_track import TrackInfo, format_track_arg, parse_track_arg
from friday.panel_cover import PanelCoverWriter, safe_cover_path
from friday.track_memory import TrackMemory
from friday.track_publisher import TrackPublisher
from friday.ui_events import CoverChanged, TrackChanged, UiEventBus
from tests.test_panel_cover import data_url, png_bytes

KEPT = TrackInfo("Song", "Artist", False, 5.0, 100.0, live=False)
ORIGIN = (960.0, CAP_H / 2)


def run(model: IslandModel, seconds: float = 1.0) -> None:
    for step in range(int(seconds / 0.02)):
        model.tick(0.02, step * 0.02)


def open_panel(track: TrackInfo) -> IslandModel:
    model = IslandModel(lambda text: (len(text) * 7.0, 16.0), 16.0, eye_seed=1)
    model.set_track(track, 0.0)
    model.set_panel(True)
    run(model)
    return model


def test_a_not_live_track_survives_the_island_line() -> None:
    assert parse_track_arg(format_track_arg(KEPT)) == KEPT


def test_the_eyes_stay_on_top_with_a_kept_track() -> None:
    assert open_panel(KEPT).eye_y == CAP_H / 2


def test_the_buttons_of_a_kept_track_are_dimmed_and_dead() -> None:
    model = open_panel(KEPT)
    x, y = button_center(1)
    model.point_buttons(ORIGIN[0] - PANEL_W / 2 + x, y, *ORIGIN)
    assert model.press_buttons(True) is None
    run(model, 0.5)
    assert model.press_buttons(False) is None
    assert model.button_hover == [0.0, 0.0, 0.0]
    assert model.button_opacity == OFF_ALPHA


def test_the_buttons_come_back_with_a_live_track() -> None:
    model = open_panel(KEPT)
    model.set_track(TrackInfo("Song", "Artist", True, 5.0, 100.0), 0.0)
    run(model, 0.5)
    assert model.button_opacity == 1.0


def test_the_track_is_kept_for_the_next_run(tmp_path: Path) -> None:
    memory = TrackMemory(tmp_path / "data" / "last_track.json")
    assert memory.load() is None
    memory.save(TrackChanged("Песня", "Artist", True, 12.4, 100.0))
    assert TrackMemory(tmp_path / "data" / "last_track.json").load() == TrackChanged(
        "Песня", "Artist", False, 12.0, 100.0, live=False
    )


def test_a_broken_memory_file_is_ignored(tmp_path: Path) -> None:
    path = tmp_path / "last_track.json"
    for text in ("not json", "[1]", '{"title": 5, "artist": ""}'):
        path.write_text(text, encoding="utf-8")
        assert TrackMemory(path).load() is None


def test_after_a_restart_without_music_the_kept_track_is_published(tmp_path: Path) -> None:
    class Silent:
        def sample(self) -> None:
            return None

    memory = TrackMemory(tmp_path / "last_track.json")
    memory.save(TrackChanged("Song", "Artist", True, 5.0, 100.0))
    bus = UiEventBus()
    events: list[object] = []
    bus.subscribe(events.append)
    TrackPublisher(bus, Silent(), memory=memory).poll_once()
    assert events == [TrackChanged("Song", "Artist", False, 5.0, 100.0, live=False)]


def test_the_cover_publisher_says_when_there_is_no_track_at_all() -> None:
    class Source:
        track: tuple[str, str] | None = ("Song", "Artist")

        def key(self) -> tuple[str, str] | None:
            return self.track

        def cover(self) -> None:
            return None

    bus = UiEventBus()
    events: list[CoverChanged] = []
    bus.subscribe(events.append)
    source = Source()
    publisher = CoverPublisher(bus, source)
    publisher.poll_once()
    source.track = None
    publisher.poll_once()
    assert [event.idle for event in events] == [False, True]


def test_the_panel_cover_stays_without_a_track_and_returns_after_a_restart(
    tmp_path: Path,
) -> None:
    keep, cache = tmp_path / "last_cover.png", tmp_path / "cache"
    sent: list[str] = []
    writer = PanelCoverWriter(sent.append, cache, keep=keep)
    writer.on_event(CoverChanged(data_url(png_bytes())))
    writer.on_event(CoverChanged(None, idle=True))
    assert len(sent) == 1
    writer.close()
    again: list[str] = []
    restarted = PanelCoverWriter(again.append, cache, keep=keep)
    restarted.restore()
    assert safe_cover_path(again[0], cache) is not None
    restarted.on_event(CoverChanged(None))  # a track that has no cover
    assert again[-1] == ""
    assert not keep.exists()
