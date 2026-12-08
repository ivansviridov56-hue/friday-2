"""Transient volume slider indicator for the island (pure logic, no Qt)."""

from __future__ import annotations

from friday.island_logic import ease_width, smoothstep, step_toward

CAP_W = 150.0
VOLUME_W = 248.0
VOLUME_ICON_X = 28.0
VOLUME_RIGHT = 16.0
VOLUME_EYE_SCALE = 0.85

VOLUME_OPEN_S = 0.22
VOLUME_CLOSE_S = 0.25
VOLUME_TTL_S = 1.6
BUSY_COOLDOWN_S = 2.0
VALUE_EASE_RATE = 18.0
MUTE_FADE_S = 0.18

MUTED_COLOR = "#94a3b8"


def _clamp_percent(percent: int) -> int:
    return max(0, min(100, int(percent)))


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


class IslandVolume:
    """Brief transient volume bar on the right side of the collapsed island."""

    def __init__(self) -> None:
        self._target_percent = 0
        self._display_percent = 0.0
        self._muted = False
        self._muted_from = False
        self._muted_to = False
        self._color_t = 1.0
        self._mute_level = 0.0
        self._shown = False
        self._has_pending = False
        self._remaining = 0.0
        self._cooldown = 0.0
        self._p = 0.0
        self._width = CAP_W

    @property
    def active(self) -> bool:
        return self._shown or self._p > 0.0

    @property
    def wanted(self) -> bool:
        return self._shown

    @property
    def has_pending(self) -> bool:
        return self._has_pending

    @property
    def blend(self) -> float:
        return smoothstep(self._p)

    @property
    def content_alpha(self) -> float:
        return min(1.0, max(0.0, (self.blend - 0.40) / 0.60))

    @property
    def percent(self) -> int:
        return self._target_percent

    @property
    def level(self) -> float:
        return min(1.0, max(0.0, self._display_percent / 100.0))

    @property
    def muted(self) -> bool:
        return self._muted

    @property
    def label(self) -> str:
        return f"{self._target_percent}"

    @property
    def mute_blend(self) -> float:
        return self.blend * smoothstep(self._mute_level)

    @property
    def icon_scale(self) -> float:
        return 1.0 + (VOLUME_EYE_SCALE - 1.0) * self.blend

    def accent_for(self, state_color: str) -> str:
        from_c = MUTED_COLOR if self._muted_from else state_color
        to_c = MUTED_COLOR if self._muted_to else state_color
        if self._color_t >= 1.0 or from_c == to_c:
            return to_c
        return _mix_hex(from_c, to_c, smoothstep(self._color_t))

    def body_w(self, base: float) -> float:
        target = max(base, self._width)
        return base + (target - base) * self.blend

    def trigger(self, percent: int, muted: bool = False) -> None:
        if isinstance(percent, bool):
            return
        clamped = _clamp_percent(percent)
        new_muted = bool(muted)
        if self._p > 0.0 and new_muted != self._muted:
            self._muted_from = self._muted
            self._muted_to = new_muted
            self._color_t = 0.0
        elif self._p <= 0.0:
            self._muted_from = new_muted
            self._muted_to = new_muted
            self._color_t = 1.0
            self._mute_level = 1.0 if new_muted else 0.0
        self._target_percent = clamped
        self._muted = new_muted
        if self._shown:
            self._remaining = VOLUME_TTL_S
            self._has_pending = False
        else:
            self._has_pending = True

    def tick(
        self,
        dt: float,
        busy: bool,
        *,
        blocked: bool = False,
        close_seconds: float | None = None,
    ) -> None:
        step = max(0.0, float(dt))
        self._color_t = min(1.0, self._color_t + step / MUTE_FADE_S)
        self._mute_level = step_toward(self._mute_level, 1.0 if self._muted else 0.0, step, MUTE_FADE_S)
        target_pct = float(self._target_percent)
        if busy:
            self._cooldown = BUSY_COOLDOWN_S
            if self._shown:
                self._has_pending = True
                self._shown = False
            self._remaining = 0.0
            close_s = VOLUME_CLOSE_S if close_seconds is None else close_seconds
            self._p = step_toward(self._p, 0.0, step, close_s)
            self._display_percent = ease_width(
                self._display_percent, target_pct, step, VALUE_EASE_RATE, min_speed=10.0
            )
            return

        if self._cooldown > 0.0:
            self._cooldown = max(0.0, self._cooldown - step)

        if self._has_pending and not blocked and self._cooldown <= 0.0:
            if not self._shown and self._p <= 0.0:
                self._display_percent = target_pct
                self._width = VOLUME_W
            self._has_pending = False
            self._shown = True
            self._remaining = VOLUME_TTL_S

        if self._shown and blocked:
            self._has_pending = True
            self._shown = False
            self._remaining = 0.0

        self._display_percent = ease_width(
            self._display_percent, target_pct, step, VALUE_EASE_RATE, min_speed=10.0
        )
        if self._shown:
            self._width = ease_width(self._width, VOLUME_W, step, VALUE_EASE_RATE)
            self._p = step_toward(self._p, 1.0, step, VOLUME_OPEN_S)
            if self._p >= 1.0:
                self._remaining = max(0.0, self._remaining - step)
                if self._remaining <= 0.0:
                    self._shown = False
        else:
            close_s = VOLUME_CLOSE_S if close_seconds is None else close_seconds
            self._p = step_toward(self._p, 0.0, step, close_s)


def format_volume_arg(percent: int, muted: bool) -> str:
    clamped = _clamp_percent(percent)
    return f"{clamped} {1 if muted else 0}"


def parse_volume_arg(arg: str) -> tuple[int, bool] | None:
    parts = arg.split()
    if len(parts) != 2:
        return None
    raw_pct, raw_muted = parts
    if raw_muted not in ("0", "1"):
        return None
    try:
        percent = int(raw_pct)
    except ValueError:
        return None
    if not 0 <= percent <= 100:
        return None
    return percent, raw_muted == "1"
