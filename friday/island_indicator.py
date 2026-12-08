"""Transient island indicators for keyboard layout and Caps Lock (pure logic, no Qt)."""

from __future__ import annotations

import base64
import binascii
from friday.island_logic import ease_width, smoothstep, step_toward

CAP_W = 150.0
LANGUAGE_W = 204.0
CAPS_W = 224.0
INDICATOR_ICON_X = 28.0
INDICATOR_TEXT_RIGHT = 16.0
INDICATOR_EYE_SCALE = 0.85
INDICATOR_OPEN_S = 0.25
INDICATOR_CLOSE_S = 0.25
LANGUAGE_TTL_S = 1.5
CAPS_TTL_S = 1.4
SIZE_EASE_RATE = 14.0
SWAP_OUT_S = 0.10
SWAP_IN_S = 0.12
COLOR_FADE_S = 0.22
BUSY_COOLDOWN_S = 2.0

KIND_LANGUAGE = "language"
KIND_CAPS = "caps"
VALID_KINDS = frozenset({KIND_LANGUAGE, KIND_CAPS})

CAPS_ON_COLOR = "#f59e0b"
CAPS_OFF_COLOR = "#94a3b8"
MAX_LABEL_CHARS = 32
MAX_PAYLOAD_CHARS = 128


def _mix_hex(a: str, b: str, t: float) -> str:
    k = min(max(t, 0.0), 1.0)
    ha, hb = a.lstrip("#"), b.lstrip("#")
    ra, ga, ba = int(ha[0:2], 16), int(ha[2:4], 16), int(ha[4:6], 16)
    rb, gb, bb = int(hb[0:2], 16), int(hb[2:4], 16), int(hb[4:6], 16)
    return "#{:02x}{:02x}{:02x}".format(
        round(ra + (rb - ra) * k),
        round(ga + (gb - ga) * k),
        round(ba + (bb - ba) * k),
    )


def _kind_accent(kind: str, active: bool, idle_color: str) -> str:
    if kind == KIND_CAPS:
        return CAPS_ON_COLOR if active else CAPS_OFF_COLOR
    return idle_color


class IslandIndicator:
    """Brief transient badge on the right side of the collapsed island."""

    def __init__(self) -> None:
        self._kind = ""
        self._label = ""
        self._active = True
        self._remaining = 0.0
        self._want = False
        self._p = 0.0
        self._width = CAP_W
        self._target_w = CAP_W
        self._swap_p = 1.0
        self._pending: tuple[str, str, bool] | None = None
        self._prev_kind = ""
        self._prev_active = True
        self._color_t = 1.0
        # Latest event of each kind, oldest first; shown once the island is calm.
        self._waiting: dict[str, tuple[str, bool]] = {}
        self._swap_now = False
        self._cooldown = 0.0

    @property
    def active(self) -> bool:
        return self._want or self._p > 0.0

    @property
    def has_pending(self) -> bool:
        return bool(self._waiting) or self._pending is not None

    @property
    def wanted(self) -> bool:
        return self._want

    @property
    def blend(self) -> float:
        return smoothstep(self._p)

    @property
    def text_alpha(self) -> float:
        base = min(1.0, max(0.0, (self.blend - 0.45) / 0.55))
        return base * smoothstep(self._swap_p)

    @property
    def kind(self) -> str:
        return self._kind

    @property
    def label(self) -> str:
        return self._label

    @property
    def is_on(self) -> bool:
        return self._active

    @property
    def icon_scale(self) -> float:
        return 1.0 + (INDICATOR_EYE_SCALE - 1.0) * self.blend

    def accent_for(self, idle_color: str) -> str:
        to_c = _kind_accent(self._kind, self._active, idle_color)
        if self._color_t >= 1.0 or not self._prev_kind:
            return to_c
        from_c = _kind_accent(self._prev_kind, self._prev_active, idle_color)
        return _mix_hex(from_c, to_c, smoothstep(self._color_t))

    def body_w(self, base: float) -> float:
        target = max(base, self._width)
        return base + (target - base) * self.blend

    def trigger(self, kind: str, label: str, active: bool = True) -> None:
        """Remember the event; only the latest one of each kind is kept."""
        clean_label = label.strip()[:MAX_LABEL_CHARS]
        if kind not in VALID_KINDS or not clean_label:
            return
        self._waiting.pop(kind, None)
        self._waiting[kind] = (clean_label, bool(active))
        if self._want:
            self._swap_now = True

    def _show(self, kind: str, label: str, active: bool) -> None:
        self._remaining = LANGUAGE_TTL_S if kind == KIND_LANGUAGE else CAPS_TTL_S
        self._target_w = LANGUAGE_W if kind == KIND_LANGUAGE else CAPS_W
        if self._p > 0.2 and self._want and (kind, label, active) != (
            self._kind,
            self._label,
            self._active,
        ):
            self._pending = (kind, label, active)
            return
        self._apply_now(kind, label, active)
        if self._p <= 0.0:
            self._width = self._target_w

    def _take_next(self) -> None:
        kind = next(iter(self._waiting))
        label, active = self._waiting.pop(kind)
        self._swap_now = False
        self._show(kind, label, active)

    def _requeue_current(self) -> None:
        """The island got busy: put what was on screen back in line."""
        if self._pending is not None:
            kind, label, active = self._pending
            self._pending = None
            self._waiting.pop(kind, None)
            self._waiting[kind] = (label, active)
        if self._want and self._kind and self._kind not in self._waiting:
            self._waiting = {
                self._kind: (self._label, self._active),
                **self._waiting,
            }

    def _apply_now(self, kind: str, label: str, active: bool) -> None:
        if self._kind and (self._kind, self._active) != (kind, active):
            self._prev_kind = self._kind
            self._prev_active = self._active
            self._color_t = 0.0
        self._kind = kind
        self._label = label
        self._active = active
        self._want = True

    def tick(
        self,
        dt: float,
        busy: bool,
        *,
        blocked: bool = False,
        close_seconds: float | None = None,
    ) -> None:
        step = max(0.0, float(dt))
        close_s = INDICATOR_CLOSE_S if close_seconds is None else close_seconds
        if busy:
            self._cooldown = BUSY_COOLDOWN_S
        elif self._cooldown > 0.0:
            self._cooldown = max(0.0, self._cooldown - step)
        if busy or blocked:
            self._requeue_current()
            self._want = False
            self._remaining = 0.0
            self._swap_now = False
            self._swap_p = 1.0
            self._p = step_toward(self._p, 0.0, step, close_s)
            return
        if self._waiting and self._pending is None and self._cooldown <= 0.0:
            if not self._want or self._swap_now:
                self._take_next()
        self._width = ease_width(self._width, self._target_w, step, SIZE_EASE_RATE)
        self._color_t = min(1.0, self._color_t + step / COLOR_FADE_S)
        if self._pending is not None:
            self._swap_p = step_toward(self._swap_p, 0.0, step, SWAP_OUT_S)
            if self._swap_p <= 0.0:
                pending, self._pending = self._pending, None
                self._apply_now(*pending)
        elif self._swap_p < 1.0:
            self._swap_p = step_toward(self._swap_p, 1.0, step, SWAP_IN_S)
        if self._want:
            self._remaining = max(0.0, self._remaining - step)
            if self._remaining <= 0.0:
                if self._waiting and self._pending is None:
                    self._take_next()
                else:
                    self._want = False
        duration = INDICATOR_OPEN_S if self._want else close_s
        self._p = step_toward(self._p, 1.0 if self._want else 0.0, step, duration)


def format_indicator_arg(kind: str, label: str, active: bool) -> str:
    clean_label = label.strip()[:MAX_LABEL_CHARS]
    encoded = base64.b64encode(clean_label.encode("utf-8")).decode("ascii")
    return f"{kind} {1 if active else 0} {encoded}"


def parse_indicator_arg(arg: str) -> tuple[str, str, bool] | None:
    parts = arg.split()
    if len(parts) != 3:
        return None
    kind, flag, payload = parts
    if kind not in VALID_KINDS or flag not in ("0", "1"):
        return None
    if not payload or len(payload) > MAX_PAYLOAD_CHARS:
        return None
    try:
        label = base64.b64decode(payload, validate=True).decode("utf-8").strip()
    except (binascii.Error, UnicodeDecodeError):
        return None
    if not label or len(label) > MAX_LABEL_CHARS:
        return None
    return kind, label, flag == "1"
