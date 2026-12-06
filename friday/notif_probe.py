"""Probe for stage 45d: can Friday read Windows 11 toast notifications via winsdk?

Run: python -m friday.notif_probe

Checks UserNotificationListener access, prints existing toasts (id, app, AUMID, title,
body, logo size), and waits 10 seconds for any new notifications to arrive.
Nothing is saved to disk.
"""

from __future__ import annotations

import asyncio
import logging
import time

from friday.win_notif import WinNotification, build_notification

log = logging.getLogger(__name__)
WAIT_SECONDS = 10.0
POLL_STEP = 0.25


async def _logo_size(app_info: object) -> int:
    try:
        from winsdk.windows.foundation import Size
        from winsdk.windows.storage.streams import DataReader

        display = getattr(app_info, "display_info", None)
        if display is None:
            return 0
        ref = display.get_logo(Size(64, 64))
        stream = await ref.open_read_async()
        size = int(stream.size)
        if size <= 0:
            return 0
        reader = DataReader(stream.get_input_stream_at(0))
        await reader.load_async(size)
        reader.close()
        stream.close()
        return size
    except Exception:
        return 0


async def _parse_user_notification(item: object) -> tuple[WinNotification | None, int]:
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
    ts = created.timestamp() if hasattr(created, "timestamp") else time.time()
    parsed = build_notification(notif_id, app_name, aumid, lines, ts)
    logo_bytes = await _logo_size(app_info) if app_info is not None else 0
    return parsed, logo_bytes


async def main() -> None:
    from winsdk.windows.ui.notifications import NotificationKinds
    from winsdk.windows.ui.notifications.management import (
        UserNotificationListener,
        UserNotificationListenerAccessStatus,
    )

    listener = UserNotificationListener.current
    status = await listener.request_access_async()
    log.info("Access status: %s", status)
    if status != UserNotificationListenerAccessStatus.ALLOWED:
        log.info(
            "Permission is not ALLOWED. Check Windows Settings -> Privacy & security -> Notifications."
        )
        return

    existing = list(await listener.get_notifications_async(NotificationKinds.TOAST))
    seen_ids: set[int] = {int(getattr(raw, "id", 0)) for raw in existing}
    log.info("Existing toast notifications: %d", len(existing))
    for raw in existing[-5:]:
        parsed, logo_bytes = await _parse_user_notification(raw)
        if parsed is None:
            continue
        seen_ids.add(parsed.notif_id)
        log.info(
            "  #%d [%s | aumid=%s | logo=%d B] %s — %s",
            parsed.notif_id,
            parsed.app_name,
            parsed.aumid or "-",
            logo_bytes,
            parsed.title,
            parsed.body,
        )

    log.info("Waiting %.0f s for new notifications (trigger any toast now)...", WAIT_SECONDS)
    deadline = time.monotonic() + WAIT_SECONDS
    while time.monotonic() < deadline:
        await asyncio.sleep(POLL_STEP)
        current = list(await listener.get_notifications_async(NotificationKinds.TOAST))
        for raw in current:
            nid = int(getattr(raw, "id", 0))
            if nid in seen_ids:
                continue
            seen_ids.add(nid)
            parsed, logo_bytes = await _parse_user_notification(raw)
            if parsed is None:
                log.info("  NEW #%d (no ToastGeneric text)", nid)
                continue
            log.info(
                "  NEW #%d [%s | aumid=%s | logo=%d B] %s — %s",
                parsed.notif_id,
                parsed.app_name,
                parsed.aumid or "-",
                logo_bytes,
                parsed.title,
                parsed.body,
            )
    log.info("Probe finished.")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    asyncio.run(main())
