"""Hover detection for the island panel: the zone under the cursor and the delays. No Qt."""

from __future__ import annotations

OPEN_DELAY_S = 0.6  # the cursor must stay on the island this long to open the panel
CLOSE_DELAY_S = 1.2  # the cursor must stay away this long to close it


def pointer_in_zone(
    cursor_x: float,
    cursor_y: float,
    origin_x: float,
    origin_y: float,
    cap_h: float,
    zone_w: float,
    zone_h: float,
) -> bool:
    """Is the cursor over the island's zone? The zone hangs from the top edge of the
    screen and is centred on the island (`origin` is the centre of the collapsed island)."""
    left = origin_x - zone_w / 2.0
    top = origin_y - cap_h / 2.0
    return left <= cursor_x <= left + zone_w and top <= cursor_y <= top + zone_h


class HoverTracker:
    """Turns "the cursor is inside / outside" into "the panel should be open"."""

    def __init__(self) -> None:
        self._open = False
        self._waited = 0.0

    @property
    def wants_open(self) -> bool:
        return self._open

    def reset(self) -> None:
        self._open = False
        self._waited = 0.0

    def tick(self, dt: float, inside: bool) -> None:
        if inside == self._open:
            self._waited = 0.0  # nothing is about to change
            return
        self._waited += max(0.0, dt)
        if self._waited >= (OPEN_DELAY_S if inside else CLOSE_DELAY_S):
            self._open = inside
            self._waited = 0.0
