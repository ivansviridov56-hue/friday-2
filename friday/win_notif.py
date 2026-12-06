"""Pure parsing and helpers for Windows toast notifications (no winsdk import at top level)."""

from __future__ import annotations

from typing import Iterable, NamedTuple

MAX_APP_CHARS = 48
MAX_TITLE_CHARS = 120
MAX_BODY_CHARS = 240


class WinNotification(NamedTuple):
    """One Windows toast notification extracted from UserNotificationListener."""

    notif_id: int
    app_name: str
    aumid: str
    title: str
    body: str
    created_ts: float


def _squash(text: str, limit: int) -> str:
    clean = " ".join(text.split())
    if len(clean) <= limit:
        return clean
    return clean[: limit - 1].rstrip() + "…"


def extract_toast_texts(lines: Iterable[str]) -> tuple[str, str]:
    """Turn ToastGeneric text lines into (title, body)."""
    non_empty = [s.strip() for s in lines if isinstance(s, str) and s.strip()]
    if not non_empty:
        return "", ""
    title = _squash(non_empty[0], MAX_TITLE_CHARS)
    body = _squash(" · ".join(non_empty[1:]), MAX_BODY_CHARS) if len(non_empty) > 1 else ""
    return title, body


def build_notification(
    notif_id: int,
    app_name: str,
    aumid: str,
    lines: Iterable[str],
    created_ts: float = 0.0,
) -> WinNotification | None:
    """Build a normalized WinNotification, or None if both title and body are empty."""
    title, body = extract_toast_texts(lines)
    if not title and not body:
        return None
    clean_app = _squash(app_name or "Windows", MAX_APP_CHARS) or "Windows"
    clean_aumid = (aumid or "").strip()
    return WinNotification(
        notif_id=int(notif_id),
        app_name=clean_app,
        aumid=clean_aumid,
        title=title,
        body=body,
        created_ts=float(created_ts),
    )
