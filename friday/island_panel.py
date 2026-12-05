"""The expanded island panel: its size and how it opens and closes. No Qt here.

The panel is asked to be open or closed; it gives way while the island has something
else to show (an answer) and comes back afterwards. What opens it (hover, hotkey) is
decided elsewhere.
"""

from __future__ import annotations

from friday.island_logic import WAVE_PAD, smoothstep, step_toward

PANEL_W = 460
PANEL_H = 220
OPEN_SECONDS = 0.4
DEMO_ENV = "FRIDAY_ISLAND_PANEL"  # temporary, for checking before hover and hotkey
DEMO_PERIOD_S = 5.0


def panel_window_height(other: int) -> int:
    """Window height that fits the panel with its wavy edge, and anything `other` needs."""
    return max(other, PANEL_H + WAVE_PAD)


def demo_open(elapsed: float) -> bool:
    """Demo mode: closed for one period, open for the next, and so on."""
    return int(elapsed // DEMO_PERIOD_S) % 2 == 1


class IslandPanel:
    def __init__(self) -> None:
        self._wanted = False
        self._allowed = True
        self._p = 0.0

    @property
    def wanted_open(self) -> bool:
        return self._wanted

    @property
    def blend(self) -> float:
        """0 = the island as usual, 1 = the panel fully open."""
        return smoothstep(self._p)

    @property
    def active(self) -> bool:
        return self._wanted or self._p > 0.0

    def set_open(self, value: bool) -> None:
        self._wanted = bool(value)

    def tick(self, dt: float, allowed: bool) -> None:
        """`allowed` is False while the island shows something that replaces the panel."""
        target = 1.0 if self._wanted and allowed else 0.0
        self._p = step_toward(self._p, target, dt, OPEN_SECONDS)

    def body_w(self, base: float) -> float:
        return base + (PANEL_W - base) * self.blend

    def body_h(self, base: float) -> float:
        return base + (PANEL_H - base) * self.blend

    def center_x(self, x: float, center: float) -> float:
        """Where the icon is drawn: it moves to the middle as the panel opens."""
        return x + (center - x) * self.blend
