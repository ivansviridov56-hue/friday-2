"""The panel changes the title and the cover together."""

from __future__ import annotations

from pathlib import Path

from friday.cover_publisher import FAST_FOR, CoverPublisher
from friday.island_track import NO_TRACK, TrackInfo
from friday.panel_cover import PanelCoverWriter
from friday.track_swap import WAIT_SECONDS, TrackSwap, track_tag
from friday.ui_events import CoverChanged, TrackChanged, UiEventBus
from tests.test_panel_cover import data_url, png_bytes

OLD = TrackInfo("Old", "Artist", True, 5.0, 100.0)
NEW = TrackInfo("New", "Artist", True, 0.0, 100.0)
OLD_TAG, NEW_TAG = track_tag("Old", "Artist"), track_tag("New", "Artist")
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 8
PNG2 = b"\x89PNG\r\n\x1a\n" + b"\x01" * 8


def showing_old() -> TrackSwap:
    swap = TrackSwap()
    swap.set_track(OLD, 0.0)
    swap.set_cover("old.png", OLD_TAG)
    return swap


def shown(swap: TrackSwap) -> tuple[str, str]:
    return swap.track.title, swap.cover


def test_the_first_track_and_its_cover_are_shown_at_once() -> None:
    assert shown(showing_old()) == ("Old", "old.png")


def test_a_new_track_waits_for_its_cover() -> None:
    swap = showing_old()
    swap.set_track(NEW, 1.0)
    assert shown(swap) == ("Old", "old.png")
    swap.set_cover("new.png", NEW_TAG)
    assert shown(swap) == ("New", "new.png")
    assert swap.received_at == 1.0  # the progress counts from when the track arrived


def test_a_cover_that_comes_first_waits_for_its_track() -> None:
    swap = showing_old()
    swap.set_cover("new.png", NEW_TAG)
    assert shown(swap) == ("Old", "old.png")
    swap.set_track(NEW, 1.0)
    assert shown(swap) == ("New", "new.png")


def test_a_late_cover_is_not_waited_for_forever() -> None:
    swap = showing_old()
    swap.set_track(NEW, 1.0)
    swap.set_cover("", NEW_TAG)  # "not there yet"
    swap.set_track(NEW, 2.0)  # a resend does not restart the wait
    swap.tick(1.0 + WAIT_SECONDS - 0.1)
    assert shown(swap) == ("Old", "old.png")
    swap.tick(1.0 + WAIT_SECONDS)
    assert shown(swap) == ("New", "")
    swap.set_cover("new.png", NEW_TAG)
    assert shown(swap) == ("New", "new.png")


def test_going_back_before_the_swap_keeps_the_old_track() -> None:
    swap = showing_old()
    swap.set_track(NEW, 1.0)
    swap.set_track(OLD, 1.2)
    swap.tick(10.0)
    assert shown(swap) == ("Old", "old.png")


def test_an_untagged_cover_and_no_track_apply_at_once() -> None:
    swap = showing_old()
    swap.set_cover("kept.png", "")
    assert swap.cover == "kept.png"
    swap.set_track(NO_TRACK, 1.0)
    assert swap.track == NO_TRACK


def test_the_tag_holds_no_title() -> None:
    assert "Old" not in OLD_TAG and OLD_TAG != NEW_TAG
    assert track_tag("", "Artist") == ""


def test_the_writer_tags_covers_and_repeats_a_shared_one(tmp_path: Path) -> None:
    sent: list[tuple[str, ...]] = []
    writer = PanelCoverWriter(lambda *args: sent.append(args), tmp_path)
    image = data_url(png_bytes())
    writer.on_event(CoverChanged(image, track=("Old", "Artist")))
    writer.on_event(CoverChanged(image, track=("New", "Artist")))
    assert [args[1] for args in sent] == [OLD_TAG, NEW_TAG]
    assert sent[0][0] == sent[1][0]  # the same file: the picture does not blink


class Source:
    def __init__(self) -> None:
        self.track: tuple[str, str] | None = ("Old", "Artist")
        self.data: bytes | None = PNG

    def key(self) -> tuple[str, str] | None:
        return self.track

    def cover(self) -> bytes | None:
        return self.data


def make_publisher():
    bus = UiEventBus()
    events: list[CoverChanged] = []
    bus.subscribe(lambda e: events.append(e) if isinstance(e, CoverChanged) else None)
    source, clock = Source(), [100.0]
    publisher = CoverPublisher(bus, source, clock=lambda: clock[0])
    bus.subscribe(publisher.on_event)
    return bus, publisher, source, clock, events


def test_a_new_track_makes_the_cover_publisher_look_often() -> None:
    bus, publisher, _source, clock, _events = make_publisher()
    assert publisher.next_delay() == 2.0
    bus.publish(TrackChanged("New", "Artist", True, 0.0, 100.0))
    assert publisher.next_delay() < 0.5
    clock[0] += FAST_FOR + 0.1
    bus.publish(TrackChanged("New", "Artist", False, 1.0, 100.0))  # only a pause
    assert publisher.next_delay() == 2.0


def test_a_lagging_cover_is_read_again_and_never_replaced_by_nothing() -> None:
    _bus, publisher, source, _clock, events = make_publisher()
    publisher.poll_once()
    source.track = ("New", "Artist")  # the old picture is still there
    publisher.refresh()
    publisher.poll_once()
    source.data = None
    publisher.poll_once()
    source.data = PNG2
    publisher.poll_once()
    assert len(events) == 3
    assert events[1].image == events[0].image != events[2].image
    assert events[2].track == ("New", "Artist")
