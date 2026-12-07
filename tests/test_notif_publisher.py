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

    def retry_access(self) -> bool:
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
    pub.poll_once()  # the first read after the switch-on only seeds the seen ids
    assert seen == []
    source.items.append((_notif(3, title="Shown"), b""))
    pub.poll_once()
    assert len(seen) == 1 and isinstance(seen[0], WinNotificationArrived) and seen[0].notif_id == 3


def test_seen_ids_trim_only_ids_gone_from_windows(tmp_path: Path) -> None:
    from friday import notif_publisher

    cap = notif_publisher.MAX_SEEN_IDS
    bus = UiEventBus()
    seen: list[object] = []
    bus.subscribe(seen.append)
    source = FakeNotifSource([])
    pub = NotifPublisher(bus, source, NotifIconCache(tmp_path), opener=lambda _a, _n: True)
    pub.poll_once()

    # Everything is still listed by Windows: nothing may be forgotten (no replays).
    total = cap + 50
    source.items = [(_notif(i), b"") for i in range(1, total + 1)]
    pub.poll_once()
    pub.poll_once()
    assert len(seen) == total
    assert len(pub._seen_ids) == total

    # Old ones disappear from Windows: the set shrinks back to the cap, newest stay.
    source.items = [(_notif(i), b"") for i in range(total - 9, total + 1)]
    pub.poll_once()
    assert len(pub._seen_ids) == cap
    assert total in pub._seen_ids and 1 not in pub._seen_ids
    assert len(seen) == total  # no replay of the survivors


def test_logo_cache_retries_empty_reads_then_gives_up() -> None:
    from friday.notif_publisher import LogoCache

    cache = LogoCache(max_tries=2)
    assert cache.lookup("app") is None
    cache.store("app", b"")
    assert cache.lookup("app") is None  # one empty read is not final
    cache.store("app", b"")
    assert cache.lookup("app") == b""  # gave up, no more reads


def test_logo_cache_keeps_real_logo_and_ignores_empty_key() -> None:
    from friday.notif_publisher import LogoCache

    cache = LogoCache(max_tries=2)
    cache.store("app", b"")
    cache.store("app", b"PNG")
    assert cache.lookup("app") == b"PNG"
    cache.store("", b"X")
    assert cache.lookup("") is None
    cache.clear()
    assert cache.lookup("app") is None


class DeniedThenAllowedSource(FakeNotifSource):
    def __init__(self, allow_after: int) -> None:
        super().__init__([])
        self.allow_after = allow_after
        self.checks = 0

    def start(self) -> bool:
        return False

    def retry_access(self) -> bool:
        self.checks += 1
        return self.checks >= self.allow_after


def _wait_until(predicate, timeout: float = 3.0) -> bool:
    import time

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return False


def test_denied_access_is_rechecked_until_granted(tmp_path: Path) -> None:
    source = DeniedThenAllowedSource(allow_after=3)
    pub = NotifPublisher(
        UiEventBus(), source, NotifIconCache(tmp_path), access_retry=0.01
    )
    pub.start()
    try:
        assert _wait_until(lambda: source.checks >= 3)
        assert _wait_until(lambda: pub._initialized)  # polling began after access
    finally:
        pub.close()


def test_access_recheck_is_skipped_while_notifications_are_off(tmp_path: Path) -> None:
    source = DeniedThenAllowedSource(allow_after=1)
    pub = NotifPublisher(
        UiEventBus(), source, NotifIconCache(tmp_path), access_retry=0.01, enabled=False
    )
    pub.start()
    try:
        import time

        time.sleep(0.15)
        assert source.checks == 0
        pub.set_enabled(True)
        assert _wait_until(lambda: source.checks >= 1)
    finally:
        pub.close()


def test_close_stops_the_access_wait_quickly(tmp_path: Path) -> None:
    source = DeniedThenAllowedSource(allow_after=10**9)
    pub = NotifPublisher(
        UiEventBus(), source, NotifIconCache(tmp_path), access_retry=60.0
    )
    pub.start()
    pub.close()
    assert pub._thread is not None and not pub._thread.is_alive()


class CountingSource(FakeNotifSource):
    def __init__(self, initial: list[tuple[WinNotification, bytes]]) -> None:
        super().__init__(initial)
        self.reads = 0

    def read_all(self) -> list[tuple[WinNotification, bytes]] | None:
        self.reads += 1
        return super().read_all()


def test_nothing_is_read_from_windows_while_notifications_are_off(tmp_path: Path) -> None:
    source = CountingSource([(_notif(1), b"")])
    pub = NotifPublisher(
        UiEventBus(), source, NotifIconCache(tmp_path), enabled=False
    )
    for _ in range(5):
        pub.poll_once()
    assert source.reads == 0


def test_switching_on_seeds_the_current_notifications_without_showing_them(
    tmp_path: Path,
) -> None:
    bus = UiEventBus()
    seen: list[object] = []
    bus.subscribe(seen.append)
    source = CountingSource([(_notif(1), b"")])
    pub = NotifPublisher(bus, source, NotifIconCache(tmp_path), enabled=False)
    pub.poll_once()
    source.items.append((_notif(2, title="while off"), b""))

    pub.set_enabled(True)
    pub.poll_once()  # seeds ids 1 and 2
    assert seen == [] and source.reads == 1

    source.items.append((_notif(3, title="after on"), b""))
    pub.poll_once()
    assert [event.notif_id for event in seen] == [3]


def test_switching_off_again_stops_the_reading(tmp_path: Path) -> None:
    source = CountingSource([])
    pub = NotifPublisher(UiEventBus(), source, NotifIconCache(tmp_path), enabled=True)
    pub.poll_once()
    pub.set_enabled(False)
    pub.poll_once()
    pub.poll_once()
    assert source.reads == 1


def test_switching_on_wakes_the_polling_thread_at_once(tmp_path: Path) -> None:
    pub = NotifPublisher(
        UiEventBus(), CountingSource([]), NotifIconCache(tmp_path), enabled=False
    )
    assert not pub._wake.is_set()
    pub.set_enabled(True)
    assert pub._wake.is_set()
    pub._wake.clear()
    pub.set_enabled(True)  # already on: nothing to wake
    assert not pub._wake.is_set()


def test_parsed_cache_keeps_final_entries_and_retries_empty_logos() -> None:
    from friday.notif_publisher import ParsedCache
    from friday.win_notif import WinNotification

    note = WinNotification(1, "App", "app.id", "Title", "", 0.0)
    cache = ParsedCache()
    cache.put(1, note, b"", logo_final=False)  # empty logo, still worth another try
    assert cache.get(1) is None
    cache.put(1, note, b"png", logo_final=False)
    assert cache.get(1) == (note, b"png")
    cache.put(2, note, b"", logo_final=True)  # logo given up: final
    assert cache.get(2) == (note, b"")
    cache.put(3, None, b"", logo_final=False)  # a toast without text never changes
    assert cache.get(3) == (None, b"")


def test_parsed_cache_forgets_toasts_that_are_gone() -> None:
    from friday.notif_publisher import ParsedCache

    cache = ParsedCache()
    cache.put(1, None, b"", logo_final=False)
    cache.put(2, None, b"", logo_final=False)
    cache.prune({2})
    assert cache.get(1) is None
    assert cache.get(2) == (None, b"")
