"""Windows toast notification queue, layout, slide transitions, and mouse state. No Qt here."""

from __future__ import annotations

import base64
import binascii
from collections import deque
from typing import NamedTuple

from friday.island_logic import ease_width, smoothstep, step_toward

CAP_W = 150.0
CAP_H = 34.0

STYLE_CARD = "card"
STYLE_COMPACT = "compact"
STYLES = (STYLE_CARD, STYLE_COMPACT)
DEFAULT_STYLE = STYLE_CARD

CARD_W = 424.0
CARD_H = 76.0
COMPACT_W = 396.0
COMPACT_H = 58.0

NOTIF_EYE_Y = 21.0
NOTIF_CARD_ICON_X = 28.0
NOTIF_COMPACT_ICON_X = 26.0
NOTIF_EYE_SCALE = 0.75

NOTIF_TTL_S = 5.0
BUSY_COOLDOWN_S = 2.0
OPEN_S = 0.28
CLOSE_S = 0.28
SLIDE_S = 0.34
SLIDE_PX = 34.0
SIZE_EASE_RATE = 14.0
MAX_QUEUE = 12

MAX_APP_CHARS = 48
MAX_TITLE_CHARS = 120
MAX_BODY_CHARS = 240
MAX_PATH_CHARS = 512
MAX_PAYLOAD_CHARS = 2048

ACTION_OPEN = "open"
ACTION_DISMISS = "dismiss"
_ACTION_PREFIX = "notif "
_VALID_ACTIONS = (ACTION_OPEN, ACTION_DISMISS)


class NotifItem(NamedTuple):
    """One notification displayed inside the island."""

    notif_id: int
    app_name: str
    title: str
    body: str
    icon_path: str = ""


def style_or_default(value: object) -> str:
    return value if isinstance(value, str) and value in STYLES else DEFAULT_STYLE


def _target_size(style: str) -> tuple[float, float]:
    if style == STYLE_COMPACT:
        return COMPACT_W, COMPACT_H
    return CARD_W, CARD_H


def _b64_or_dash(text: str, limit: int) -> str:
    clean = text.strip()[:limit]
    if not clean:
        return "-"
    return base64.b64encode(clean.encode("utf-8")).decode("ascii")


def _unb64_or_empty(payload: str, limit: int) -> str | None:
    if payload == "-":
        return ""
    if not payload or len(payload) > MAX_PAYLOAD_CHARS:
        return None
    try:
        text = base64.b64decode(payload, validate=True).decode("utf-8").strip()
    except (binascii.Error, UnicodeDecodeError):
        return None
    return text[:limit]


def format_notif_arg(item: NotifItem) -> str:
    """Encode a notification for the `notif` stdin command (no raw text logged)."""
    return " ".join(
        (
            str(int(item.notif_id)),
            _b64_or_dash(item.app_name, MAX_APP_CHARS),
            _b64_or_dash(item.title, MAX_TITLE_CHARS),
            _b64_or_dash(item.body, MAX_BODY_CHARS),
            _b64_or_dash(item.icon_path, MAX_PATH_CHARS),
        )
    )


def parse_notif_arg(arg: str) -> NotifItem | None:
    """Decode the `notif` stdin argument, or None if invalid."""
    parts = arg.split()
    if len(parts) != 5:
        return None
    raw_id, app_b64, title_b64, body_b64, icon_b64 = parts
    try:
        notif_id = int(raw_id)
    except ValueError:
        return None
    if notif_id < 0:
        return None
    app_name = _unb64_or_empty(app_b64, MAX_APP_CHARS)
    title = _unb64_or_empty(title_b64, MAX_TITLE_CHARS)
    body = _unb64_or_empty(body_b64, MAX_BODY_CHARS)
    icon_path = _unb64_or_empty(icon_b64, MAX_PATH_CHARS)
    if None in (app_name, title, body, icon_path):
        return None
    if not title and not body:
        return None
    return NotifItem(
        notif_id=notif_id,
        app_name=app_name or "Windows",
        title=title or "",
        body=body or "",
        icon_path=icon_path or "",
    )


def format_notif_action_line(action: str, notif_id: int) -> str:
    return f"{_ACTION_PREFIX}{action} {int(notif_id)}"


def parse_notif_action_line(line: str) -> tuple[str, int] | None:
    if not line.startswith(_ACTION_PREFIX):
        return None
    parts = line[len(_ACTION_PREFIX) :].split()
    if len(parts) != 2 or parts[0] not in _VALID_ACTIONS:
        return None
    try:
        notif_id = int(parts[1])
    except ValueError:
        return None
    return (parts[0], notif_id) if notif_id >= 0 else None


class IslandNotif:
    """Manages queued Windows notifications, busy cooldown, slide swaps, and clicks."""

    def __init__(self) -> None:
        self._style = DEFAULT_STYLE
        self._width, self._height = _target_size(self._style)
        self._queue: deque[NotifItem] = deque()
        self._current: NotifItem | None = None
        self._outgoing: NotifItem | None = None
        self._p = 0.0
        self._slide_p = 1.0
        self._remaining = 0.0
        self._cooldown = 0.0
        self._hovering = False
        self._close_hover = False
        self._down = False
        self._armed: str | None = None

    @property
    def style(self) -> str:
        return self._style

    @property
    def active(self) -> bool:
        return self._current is not None or self._p > 0.0

    @property
    def wanted(self) -> bool:
        return self._current is not None

    @property
    def clickable(self) -> bool:
        return self._current is not None and self.blend >= 0.45

    @property
    def blend(self) -> float:
        return smoothstep(self._p)

    @property
    def content_alpha(self) -> float:
        return min(1.0, max(0.0, (self.blend - 0.35) / 0.65))

    @property
    def slide_blend(self) -> float:
        return smoothstep(self._slide_p)

    @property
    def current(self) -> NotifItem | None:
        return self._current

    @property
    def outgoing(self) -> NotifItem | None:
        return self._outgoing

    @property
    def queue_count(self) -> int:
        return len(self._queue)

    @property
    def hovering(self) -> bool:
        return self._hovering

    @property
    def close_hover(self) -> bool:
        return self._close_hover

    @property
    def pressed(self) -> bool:
        return self._down and self._armed == "body" and self._hovering and not self._close_hover

    @property
    def progress(self) -> float:
        if self._current is None or NOTIF_TTL_S <= 0:
            return 0.0
        return min(1.0, max(0.0, self._remaining / NOTIF_TTL_S))

    @property
    def current_y_offset(self) -> float:
        if self._outgoing is None:
            return 0.0
        return (1.0 - self.slide_blend) * SLIDE_PX

    @property
    def current_alpha(self) -> float:
        if self._current is None:
            return 0.0
        if self._outgoing is None:
            return self.content_alpha
        return self.content_alpha * self.slide_blend

    @property
    def outgoing_y_offset(self) -> float:
        if self._outgoing is None:
            return 0.0
        return -self.slide_blend * SLIDE_PX

    @property
    def outgoing_alpha(self) -> float:
        if self._outgoing is None:
            return 0.0
        return self.content_alpha * (1.0 - self.slide_blend)

    @property
    def icon_x(self) -> float:
        return NOTIF_COMPACT_ICON_X if self._style == STYLE_COMPACT else NOTIF_CARD_ICON_X

    @property
    def icon_scale(self) -> float:
        return 1.0 + (NOTIF_EYE_SCALE - 1.0) * self.blend

    def eye_y(self, base: float) -> float:
        return base + (NOTIF_EYE_Y - base) * self.blend

    def body_w(self, base: float) -> float:
        target = max(base, self._width)
        return base + (target - base) * self.blend

    def body_h(self, base: float) -> float:
        target = max(base, self._height)
        return base + (target - base) * self.blend

    def set_style(self, style: object) -> None:
        new_style = style_or_default(style)
        self._style = new_style
        if not self.active:
            self._width, self._height = _target_size(new_style)

    def push(self, item: NotifItem) -> None:
        if self._current is not None and self._current.notif_id == item.notif_id:
            return
        if any(q.notif_id == item.notif_id for q in self._queue):
            return
        if len(self._queue) >= MAX_QUEUE:
            self._queue.popleft()
        self._queue.append(item)

    def point(self, rel_x: float | None, rel_y: float | None) -> None:
        if rel_x is None or rel_y is None or not self.clickable:
            self._hovering = False
            self._close_hover = False
            return
        self._hovering = 0.0 <= rel_x <= self._width and 0.0 <= rel_y <= self._height
        self._close_hover = (
            self._hovering and rel_x >= self._width - 30.0 and rel_y <= 28.0
        )

    def press(self, down: bool) -> tuple[str, int] | None:
        clicked: tuple[str, int] | None = None
        if down and not self._down:
            if self._close_hover and self.clickable:
                self._armed = ACTION_DISMISS
            elif self._hovering and self.clickable:
                self._armed = "body"
            else:
                self._armed = None
        elif not down and self._down:
            if self._current is not None:
                if self._armed == ACTION_DISMISS and self._close_hover:
                    clicked = (ACTION_DISMISS, self._current.notif_id)
                    self._advance_or_close()
                elif self._armed == "body" and self._hovering and not self._close_hover:
                    clicked = (ACTION_OPEN, self._current.notif_id)
                    self._advance_or_close()
            self._armed = None
        self._down = down
        return clicked

    def _advance_or_close(self) -> None:
        # Never transfer an unfinished press to the next notification.
        self._armed = None
        if self._queue:
            self._outgoing = self._current
            self._current = self._queue.popleft()
            self._remaining = NOTIF_TTL_S
            self._slide_p = 0.0
        else:
            self._outgoing = None
            self._current = None
            self._remaining = 0.0
            self._hovering = False
            self._close_hover = False

    def tick(
        self,
        dt: float,
        busy: bool,
        *,
        blocked: bool = False,
        close_seconds: float | None = None,
    ) -> None:
        step = max(0.0, float(dt))
        target_w, target_h = _target_size(self._style)
        if self.active:
            self._width = ease_width(self._width, target_w, step, SIZE_EASE_RATE)
            self._height = ease_width(self._height, target_h, step, SIZE_EASE_RATE)
        else:
            self._width, self._height = target_w, target_h

        if busy:
            self._cooldown = BUSY_COOLDOWN_S
            if self._current is not None:
                self._queue.appendleft(self._current)
                while len(self._queue) > MAX_QUEUE:
                    self._queue.pop()
                self._current = None
            self._outgoing = None
            self._slide_p = 1.0
            self._remaining = 0.0
            self._hovering = False
            self._close_hover = False
            self._armed = None
            self._p = step_toward(self._p, 0.0, step, CLOSE_S)
            return

        if self._cooldown > 0.0:
            self._cooldown = max(0.0, self._cooldown - step)

        if self._current is None and not blocked and self._cooldown <= 0.0 and self._queue:
            was_closed = self._p <= 0.0
            self._current = self._queue.popleft()
            self._outgoing = None
            self._slide_p = 1.0
            self._remaining = NOTIF_TTL_S
            if was_closed:
                self._width = max(float(CAP_W), target_w)
                self._height = target_h

        if self._current is not None:
            self._p = step_toward(self._p, 1.0, step, OPEN_S)
            if self._outgoing is not None:
                self._slide_p = step_toward(self._slide_p, 1.0, step, SLIDE_S)
                if self._slide_p >= 1.0:
                    self._outgoing = None
            elif self._p >= 1.0 and not self._hovering:
                self._remaining = max(0.0, self._remaining - step)
                if self._remaining <= 0.0:
                    self._advance_or_close()
        else:
            close_s = CLOSE_S if close_seconds is None else close_seconds
            self._p = step_toward(self._p, 0.0, step, close_s)
