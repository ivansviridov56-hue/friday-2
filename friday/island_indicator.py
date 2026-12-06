"""Transient island indicators for keyboard layout and Caps Lock (pure logic, no Qt)."""

from __future__ import annotations

import base64
import binascii
from friday.island_logic import smoothstep, step_toward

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

KIND_LANGUAGE = "language"
KIND_CAPS = "caps"
VALID_KINDS = frozenset({KIND_LANGUAGE, KIND_CAPS})

CAPS_ON_COLOR = "#f59e0b"
CAPS_OFF_COLOR = "#94a3b8"
MAX_LABEL_CHARS = 32
MAX_PAYLOAD_CHARS = 128


class IslandIndicator:
    """Brief transient badge on the right side of the collapsed island."""

    def __init__(self) -> None:
        self._kind = ""
        self._label = ""
        self._active = True
        self._remaining = 0.0
        self._want = False
        self._p = 0.0
        self._target_w = CAP_W

    @property
    def active(self) -> bool:
        return self._want or self._p > 0.0

    @property
    def blend(self) -> float:
        return smoothstep(self._p)

    @property
    def text_alpha(self) -> float:
        return min(1.0, max(0.0, (self.blend - 0.45) / 0.55))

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
        if self._kind == KIND_CAPS:
            return CAPS_ON_COLOR if self._active else CAPS_OFF_COLOR
        return idle_color

    def body_w(self, base: float) -> float:
        target = max(base, self._target_w)
        return base + (target - base) * self.blend

    def trigger(self, kind: str, label: str, active: bool = True) -> None:
        clean_label = label.strip()[:MAX_LABEL_CHARS]
        if kind not in VALID_KINDS or not clean_label:
            return
        self._kind = kind
        self._label = clean_label
        self._active = bool(active)
        self._remaining = LANGUAGE_TTL_S if kind == KIND_LANGUAGE else CAPS_TTL_S
        self._target_w = LANGUAGE_W if kind == KIND_LANGUAGE else CAPS_W
        self._want = True

    def tick(self, dt: float, allowed: bool) -> None:
        step = max(0.0, float(dt))
        if not allowed:
            self._want = False
            self._remaining = 0.0
            self._p = step_toward(self._p, 0.0, step, INDICATOR_CLOSE_S)
            return
        if self._want:
            self._remaining = max(0.0, self._remaining - step)
            if self._remaining <= 0.0:
                self._want = False
        duration = INDICATOR_OPEN_S if self._want else INDICATOR_CLOSE_S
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
