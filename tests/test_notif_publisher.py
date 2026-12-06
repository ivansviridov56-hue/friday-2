"""Tests for NotifPublisher baseline suppression, toggle, and click actions."""

from __future__ import annotations

from pathlib import Path

from friday.notif_icon import NotifIconCache
from friday.notif_publisher import NotifPublisher
from friday.ui_events import IslandNotificationsChanged, UiEventBus, WinNotificationArrived
from friday.win_notif import WinNotification


class FakeNotifSource:
    def __init__(self, initial: list[tuple[WinNotification, bytes]]) -> None:
        self.items = list(initial)
        self.removed: list[int] = []

    def start(self) -> bool:
        return True

    def read_all(self) -> list[tuple[WinNotification, bytes]] | None:
        return list(self.items)

    def remove(self, notif_id: int) -> None:
        self.removed.append(notif_id)

    def close(self) -> None:
        pass


def _notif(nid: int, app: str = "Claude", aumid: str = "Anthropic!Claude", title: str = "Ping") -> WinNotification:
    return WinNotification(nid, app, aumid, title, "Body", 100.0)


def test_first_poll_seeds_all_existing_ids_without_publishing(tmp_path: Path) -> None:
    bus = UiEventBus()
    seen: list[object] = []
    bus.subscribe(seen.append)
    source = FakeNotifSource([(_notif(1), b""), (_notif(2), b"")])
    pub = NotifPublisher(bus, source, NotifIconCache(tmp_path), opener=lambda _a, _n: True)

    pub.poll_once()
    assert seen == []

    source.items.append((_notif(3, title="New"), b""))
    pub.poll_once()
    assert seen == [
        WinNotificationArrived(3, "Claude", "Anthropic!Claude", "New", "Body", "")
    ]

    # Polling again does not duplicate already-seen id
    pub.poll_once()
    assert len(seen) == 1


def test_disabled_still_marks_seen_so_reenable_does_not_replay_old(tmp_path: Path) -> None:
    bus = UiEventBus()
    seen: list[object] = []
    bus.subscribe(seen.append)
    source = FakeNotifSource([(_notif(1), b"")])
    pub = NotifPublisher(bus, source, NotifIconCache(tmp_path), enabled=False)

    pub.poll_once()
    source.items.append((_notif(2, title="During off"), b""))
    pub.poll_once()
    assert seen == []

    pub.set_enabled(True)
    pub.poll_once()
    assert seen == []

    source.items.append((_notif(3, title="After on"), b""))
    pub.poll_once()
    assert len(seen) == 1 and isinstance(seen[0], WinNotificationArrived) and seen[0].notif_id == 3


def test_action_open_launches_app_and_removes_from_listener(tmp_path: Path) -> None:
    bus = UiEventBus()
    launched: list[tuple[str, str]] = []
    source = FakeNotifSource([])
    pub = NotifPublisher(
        bus,
        source,
        NotifIconCache(tmp_path),
        opener=lambda aumid, app: launched.append((aumid, app)) or True,
    )
    pub.poll_once()
    source.items.append((_notif(42, "Unigram", "38833FF26BA1D.UnigramPreview!App"), b""))
    pub.poll_once()

    pub.handle_action("open", 42)
    # Drain pending removal on next poll and give tiny launch thread a moment
    import time

    for _ in range(20):
        if launched:
            break
        time.sleep(0.01)
    pub.poll_once()

    assert launched == [("38833FF26BA1D.UnigramPreview!App", "Unigram")]
    assert source.removed == [42]


def test_on_event_toggles_notifications_enabled(tmp_path: Path) -> None:
    bus = UiEventBus()
    seen: list[object] = []
    bus.subscribe(seen.append)
    source = FakeNotifSource([(_notif(1), b"")])
    pub = NotifPublisher(bus, source, NotifIconCache(tmp_path), enabled=False)
    pub.poll_once()
    source.items.append((_notif(2, title="Skipped"), b""))
    pub.poll_once()
    assert seen == []
    pub.on_event(IslandNotificationsChanged(True))
    source.items.append((_notif(3, title="Shown"), b""))
    pub.poll_once()
    assert len(seen) == 1 and isinstance(seen[0], WinNotificationArrived) and seen[0].notif_id == 3
