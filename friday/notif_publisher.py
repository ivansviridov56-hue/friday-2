"""Watches Windows 11 toast notifications via winsdk and publishes new arrivals."""

from __future__ import annotations

import asyncio
import logging
import threading
import time
from collections import deque
from typing import Callable, Protocol

from friday.app_opener import open_notification_app
from friday.notif_icon import NotifIconCache
from friday.ui_events import (
    IslandNotificationsChanged,
    UiEvent,
    UiEventBus,
    WinNotificationArrived,
)
from friday.win_notif import WinNotification, build_notification

log = logging.getLogger(__name__)

POLL_SECONDS = 0.5
MAX_META_HISTORY = 128
MAX_SEEN_IDS = 1024
MAX_LOGO_TRIES = 5
ACCESS_RETRY_SECONDS = 60.0
SLOW_READ_SECONDS = 0.15


class LogoCache:
    """Remembers app logos; an empty read is retried a few times, then given up."""

    def __init__(self, max_tries: int = MAX_LOGO_TRIES) -> None:
        self._max_tries = max_tries
        self._logos: dict[str, bytes] = {}
        self._misses: dict[str, int] = {}

    def lookup(self, key: str) -> bytes | None:
        """Cached bytes, b"" when we gave up, or None when a read should be tried."""
        if key in self._logos:
            return self._logos[key]
        if self._misses.get(key, 0) >= self._max_tries:
            return b""
        return None

    def store(self, key: str, data: bytes) -> None:
        if not key:
            return
        if data:
            self._logos[key] = data
            self._misses.pop(key, None)
        else:
            self._misses[key] = self._misses.get(key, 0) + 1

    def clear(self) -> None:
        self._logos.clear()
        self._misses.clear()


class ParsedCache:
    """Parsed notifications by id, so each toast is decoded through Windows only once.

    Decoding (app info, text bindings) is many Windows calls per toast; doing it for
    every toast on every poll made the whole desktop jerky. An entry is kept only when
    it can no longer change: a toast without text, or one whose logo is read (or given up).
    """

    def __init__(self) -> None:
        self._items: dict[int, tuple[WinNotification | None, bytes]] = {}

    def get(self, notif_id: int) -> tuple[WinNotification | None, bytes] | None:
        return self._items.get(notif_id)

    def put(
        self,
        notif_id: int,
        parsed: WinNotification | None,
        logo: bytes,
        logo_final: bool,
    ) -> None:
        if parsed is None or logo or logo_final:
            self._items[notif_id] = (parsed, logo)

    def prune(self, live: set[int]) -> None:
        for gone in [nid for nid in self._items if nid not in live]:
            del self._items[gone]

    def clear(self) -> None:
        self._items.clear()


class NotifSource(Protocol):
    def start(self) -> bool:
        """Prepare notification access; False if denied or unavailable."""

    def retry_access(self) -> bool:
        """Quietly re-check access after start() said no (no prompt); True if now allowed."""

    def read_all(self) -> list[tuple[WinNotification, bytes]] | None:
        """Return current toast notifications with raw logo bytes, or None on error."""

    def remove(self, notif_id: int) -> None:
        """Best-effort removal of a handled notification from Action Center."""

    def close(self) -> None:
        """Release any resources."""


async def _read_logo_bytes(app_info: object) -> bytes:
    try:
        from winsdk.windows.foundation import Size
        from winsdk.windows.storage.streams import Buffer, DataReader, InputStreamOptions

        display = getattr(app_info, "display_info", None)
        if display is None:
            return b""
        ref = display.get_logo(Size(64, 64))
        stream = await ref.open_read_async()
        size = int(stream.size)
        if size <= 0:
            stream.close()
            return b""
        buffer = Buffer(size)
        await stream.read_async(buffer, size, InputStreamOptions.READ_AHEAD)  # type: ignore[attr-defined]
        data = bytearray(buffer.length)
        DataReader.from_buffer(buffer).read_bytes(data)  # type: ignore[attr-defined]
        stream.close()
        return bytes(data)
    except Exception:
        return b""


async def _parse_raw_notification(
    item: object, logo_cache: LogoCache
) -> tuple[WinNotification | None, bytes]:
    from winsdk.windows.ui.notifications import KnownNotificationBindings

    notif_id = int(getattr(item, "id", 0))
    app_info = getattr(item, "app_info", None)
    app_name = ""
    aumid = ""
    if app_info is not None:
        aumid = str(getattr(app_info, "app_user_model_id", "") or "")
        display = getattr(app_info, "display_info", None)
        if display is not None:
            app_name = str(getattr(display, "display_name", "") or "")
    lines: list[str] = []
    notification = getattr(item, "notification", None)
    visual = getattr(notification, "visual", None) if notification is not None else None
    if visual is not None:
        binding = visual.get_binding(KnownNotificationBindings.toast_generic)
        if binding is not None:
            for elem in binding.get_text_elements():
                text = getattr(elem, "text", "")
                if text:
                    lines.append(str(text))
    created = getattr(item, "creation_time", None)
    ts = created.timestamp() if hasattr(created, "timestamp") else 0.0
    parsed = build_notification(notif_id, app_name, aumid, lines, ts)
    if parsed is None:
        return None, b""
    key = parsed.aumid or parsed.app_name
    cached = logo_cache.lookup(key)
    if cached is not None:
        return parsed, cached
    logo = await _read_logo_bytes(app_info) if app_info is not None else b""
    logo_cache.store(key, logo)
    return parsed, logo


class WinNotifSource:
    """Windows 11 UserNotificationListener wrapper owning its private asyncio loop."""

    def __init__(self) -> None:
        self._loop: asyncio.AbstractEventLoop | None = None
        self._listener: object | None = None
        self._pending_listener: object | None = None
        self._logo_cache = LogoCache()
        self._parsed = ParsedCache()
        self._slow_reported = False

    def _run(self, coro):
        if self._loop is None:
            self._loop = asyncio.new_event_loop()
        return self._loop.run_until_complete(coro)

    def start(self) -> bool:
        try:
            from winsdk.windows.ui.notifications.management import (
                UserNotificationListener,
                UserNotificationListenerAccessStatus,
            )

            listener = UserNotificationListener.current
            status = self._run(listener.request_access_async())
            if status != UserNotificationListenerAccessStatus.ALLOWED:
                log.info("notifications: Windows access status is %s (disabled)", status)
                self._pending_listener = listener
                return False
            self._listener = listener
            return True
        except Exception:
            log.debug("notifications: winsdk listener unavailable", exc_info=True)
            return False

    def retry_access(self) -> bool:
        """Read the access status without asking Windows again (no prompt)."""
        pending = self._pending_listener
        if pending is None:
            return False
        try:
            from winsdk.windows.ui.notifications.management import (
                UserNotificationListenerAccessStatus,
            )

            status = pending.get_access_status()  # type: ignore[attr-defined]
        except Exception:
            log.debug("notifications: access re-check failed", exc_info=True)
            return False
        if status != UserNotificationListenerAccessStatus.ALLOWED:
            return False
        self._listener = pending
        self._pending_listener = None
        return True

    def read_all(self) -> list[tuple[WinNotification, bytes]] | None:
        if self._listener is None:
            return None
        started = time.perf_counter()
        try:
            items = self._run(self._read_async())
        except Exception:
            return None
        took = time.perf_counter() - started
        if took > SLOW_READ_SECONDS and not self._slow_reported:
            self._slow_reported = True  # once, so the log does not fill up
            log.info("notifications: a read took %.0f ms (%d items)", took * 1000, len(items))
        return items

    async def _read_async(self) -> list[tuple[WinNotification, bytes]]:
        from winsdk.windows.ui.notifications import NotificationKinds

        assert self._listener is not None
        raw_items = list(
            await self._listener.get_notifications_async(NotificationKinds.TOAST)  # type: ignore[attr-defined]
        )
        results: list[tuple[WinNotification, bytes]] = []
        live: set[int] = set()
        for raw in raw_items:
            notif_id = int(getattr(raw, "id", 0))
            live.add(notif_id)
            entry = self._parsed.get(notif_id)
            if entry is None:
                parsed, logo = await _parse_raw_notification(raw, self._logo_cache)
                final = parsed is not None and (
                    self._logo_cache.lookup(parsed.aumid or parsed.app_name) == b""
                )
                self._parsed.put(notif_id, parsed, logo, final)
            else:
                parsed, logo = entry
            if parsed is not None:
                results.append((parsed, logo))
        self._parsed.prune(live)
        return results

    def remove(self, notif_id: int) -> None:
        listener = self._listener
        if listener is None:
            return
        try:
            listener.remove_notification(int(notif_id))  # type: ignore[attr-defined]
        except Exception:
            log.debug("notifications: remove_notification(%s) failed", notif_id)

    def close(self) -> None:
        loop, self._loop = self._loop, None
        self._listener = None
        self._logo_cache.clear()
        self._parsed.clear()
        if loop is not None:
            try:
                loop.close()
            except Exception:
                pass


class NotifPublisher:
    """Polls Windows notifications, caches app logos, and handles island clicks."""

    def __init__(
        self,
        bus: UiEventBus,
        source: NotifSource,
        icons: NotifIconCache,
        interval: float = POLL_SECONDS,
        *,
        access_retry: float = ACCESS_RETRY_SECONDS,
        enabled: bool = True,
        opener: Callable[[str, str], bool] = open_notification_app,
    ) -> None:
        self._bus = bus
        self._source = source
        self._icons = icons
        self._interval = interval
        self._access_retry = access_retry
        self._enabled = enabled
        self._opener = opener
        self._initialized = False
        self._seen_ids: set[int] = set()
        self._seen_order: deque[int] = deque()
        self._meta: dict[int, tuple[str, str]] = {}
        self._meta_order: list[int] = []
        self._pending_removes: deque[int] = deque()
        self._failing = False
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._thread: threading.Thread | None = None

    def set_enabled(self, enabled: bool) -> None:
        with self._lock:
            switched_on = bool(enabled) and not self._enabled
            self._enabled = bool(enabled)
        if switched_on:
            self._wake.set()  # read at once: the first read after the switch-on only seeds

    def on_event(self, event: UiEvent) -> None:
        if isinstance(event, IslandNotificationsChanged):
            self.set_enabled(event.enabled)

    def poll_once(self) -> None:
        try:
            self._drain_removals()
            self._poll()
            self._failing = False
        except Exception:
            if not self._failing:
                log.exception("notification polling failed")
            self._failing = True

    def _drain_removals(self) -> None:
        while True:
            with self._lock:
                if not self._pending_removes:
                    return
                nid = self._pending_removes.popleft()
            self._source.remove(nid)

    def _poll(self) -> None:
        with self._lock:
            if not self._enabled:
                # Reading the notifications (with their logos) is heavy and it made the
                # window jerky while it was moved, so nothing is read while the setting is
                # off. After the switch-on the first read only seeds the seen ids.
                self._initialized = False
                return
        items = self._source.read_all()
        if items is None:
            return
        to_publish: list[WinNotificationArrived] = []
        with self._lock:
            if not self._initialized:
                self._initialized = True
                for notif, _logo in items:
                    self._mark_seen(notif.notif_id)
                return
            for notif, logo in items:
                if notif.notif_id in self._seen_ids:
                    continue
                self._mark_seen(notif.notif_id)
                if not self._enabled:
                    continue
                icon_key = notif.aumid or notif.app_name
                icon_path = self._icons.put(icon_key, logo) if logo else ""
                self._remember_meta(notif.notif_id, notif.aumid, notif.app_name)
                to_publish.append(
                    WinNotificationArrived(
                        notif_id=notif.notif_id,
                        app_name=notif.app_name,
                        aumid=notif.aumid,
                        title=notif.title,
                        body=notif.body,
                        icon_path=icon_path,
                    )
                )
            self._trim_seen({notif.notif_id for notif, _logo in items})
        for event in to_publish:
            self._bus.publish(event)

    def _mark_seen(self, notif_id: int) -> None:
        if notif_id in self._seen_ids:
            return
        self._seen_ids.add(notif_id)
        self._seen_order.append(notif_id)

    def _trim_seen(self, live: set[int]) -> None:
        """Forget the oldest ids that are gone from Windows; ids still listed stay."""
        excess = len(self._seen_order) - MAX_SEEN_IDS
        if excess <= 0:
            return
        kept: deque[int] = deque()
        for nid in self._seen_order:
            if excess > 0 and nid not in live:
                self._seen_ids.discard(nid)
                excess -= 1
            else:
                kept.append(nid)
        self._seen_order = kept

    def _remember_meta(self, notif_id: int, aumid: str, app_name: str) -> None:
        self._meta[notif_id] = (aumid, app_name)
        self._meta_order.append(notif_id)
        while len(self._meta_order) > MAX_META_HISTORY:
            old = self._meta_order.pop(0)
            self._meta.pop(old, None)

    def handle_action(self, action: str, notif_id: int) -> None:
        """Called from the island reader thread when user clicks or dismisses a notification."""
        with self._lock:
            meta = self._meta.get(notif_id, ("", ""))
            if action in ("open", "dismiss"):
                self._pending_removes.append(notif_id)
        if action == "open":
            aumid, app_name = meta
            threading.Thread(
                target=self._safe_open,
                args=(aumid, app_name),
                name="notif-open",
                daemon=True,
            ).start()
        if action in ("open", "dismiss"):
            self._wake.set()

    def _safe_open(self, aumid: str, app_name: str) -> None:
        try:
            self._opener(aumid, app_name)
        except Exception:
            log.exception("notification app launch failed")

    def start(self) -> None:
        self._thread = threading.Thread(
            target=self._run, name="notif-publisher", daemon=True
        )
        self._thread.start()

    def _wait_for_access(self) -> bool:
        """Re-check access every minute while notifications are on; False if stopped."""
        log.info("notifications: no Windows access yet, will re-check quietly")
        while not self._stop.wait(self._access_retry):
            with self._lock:
                enabled = self._enabled
            if enabled and self._source.retry_access():
                log.info("notifications: Windows access granted")
                return True
        return False

    def _run(self) -> None:
        if not self._source.start() and not self._wait_for_access():
            return
        self.poll_once()
        while not self._stop.is_set():
            self._wake.wait(self._interval)
            self._wake.clear()
            if self._stop.is_set():
                break
            self.poll_once()

    def close(self) -> None:
        self._stop.set()
        self._wake.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
        self._source.close()
        self._icons.close()
