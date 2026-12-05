"""The expanded island panel: its size and how it opens and closes. No Qt here.

The panel is asked to be open or closed; it gives way while the island has something
else to show (an answer) and comes back afterwards. What opens it (hover, hotkey) is
decided elsewhere.
"""

from __future__ import annotations

import math

from friday.island_edges import max_edge_reach
from friday.island_logic import WAVE_PAD, smoothstep, step_toward

PANEL_W = 460
PANEL_H = 220
OPEN_SECONDS = 0.4
PLAYER_SECONDS = 0.25  # how fast the eyes move up when a track starts or stops
# Room under the open panel for the music edge at full sensitivity (+1 px for smoothing).
EDGE_ROOM = max(WAVE_PAD, math.ceil(max_edge_reach()) + 1)


def panel_window_height(other: int) -> int:
    """Window height that fits the panel with its moving edge, and anything `other` needs."""
    return max(other, PANEL_H + EDGE_ROOM)


class IslandPanel:
    def __init__(self) -> None:
        self._wanted = False
        self._allowed = True
        self._p = 0.0
        self._pl = 0.0

    @property
    def wanted_open(self) -> bool:
        return self._wanted

    @property
    def blend(self) -> float:
        """0 = the island as usual, 1 = the panel fully open."""
        return smoothstep(self._p)

    @property
    def player_blend(self) -> float:
        """0 = no player (the eyes sit in the middle of the panel), 1 = the player is shown
        (the eyes stay in the top strip)."""
        return smoothstep(self._pl)

    @property
    def active(self) -> bool:
        return self._wanted or self._p > 0.0

    def set_open(self, value: bool) -> None:
        self._wanted = bool(value)

    def tick(self, dt: float, allowed: bool, player: bool = False) -> None:
        """`allowed` is False while the island shows something that replaces the panel;
        `player` says there is a track to show."""
        target = 1.0 if self._wanted and allowed else 0.0
        was_closed = self._p <= 0.0
        self._p = step_toward(self._p, target, dt, OPEN_SECONDS)
        want_player = 1.0 if player and self._wanted and allowed else 0.0
        if was_closed:  # nothing is visible yet: no need to animate
            self._pl = want_player
        elif target == 0.0:
            # The panel is closing: the eyes stay in the top strip while the body shrinks
            # around them. Sliding them to the middle of a still tall body made them dip
            # down and jump back up.
            if self._p <= 0.0:
                self._pl = 0.0
        else:
            self._pl = step_toward(self._pl, want_player, dt, PLAYER_SECONDS)

    def body_w(self, base: float) -> float:
        return base + (PANEL_W - base) * self.blend

    def body_h(self, base: float) -> float:
        return base + (PANEL_H - base) * self.blend

    def center_x(self, x: float, center: float) -> float:
        """Where the icon is drawn: it moves to the middle as the panel opens."""
        return x + (center - x) * self.blend
