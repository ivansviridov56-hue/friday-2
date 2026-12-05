"""The player buttons of the open island panel: layout, icons and hover. No Qt here.

Previous, play / pause and next stand in a row under the progress bar, centred in the
text column. A soft circle fades in behind the button under the cursor. Display only:
pressing them comes in a later step.
"""

from __future__ import annotations

from friday.island_logic import smoothstep, step_toward
from friday.island_panel import PANEL_W
from friday.island_player import COVER_TOP, TEXT_LEFT, TEXT_RIGHT

BUTTONS = ("previous", "toggle", "next")
BUTTON_D = 32  # px, diameter of the hover circle and of the catching zone
BUTTON_SPACING = 52  # px between the centres of neighbours
BUTTON_CY = 94  # px from the top of the text column: its bottom matches the cover's
HOVER_ALPHA = 0.14  # opacity of the circle (in the text colour)
HOVER_SECONDS = 0.15

# SVG paths in a BUTTON_D x BUTTON_D box.
_PREVIOUS = "M 9 10 h 3 v 12 h -3 Z M 23 10 L 13 16 L 23 22 Z"
_PLAY = "M 12 9 L 23 16 L 12 23 Z"  # a bit right of the middle: looks centred
_PAUSE = "M 11 9 h 3.5 v 14 h -3.5 Z M 17.5 9 h 3.5 v 14 h -3.5 Z"
_NEXT = "M 9 10 L 19 16 L 9 22 Z M 20 10 h 3 v 12 h -3 Z"


def button_icons(playing: bool) -> list[str]:
    """The paths in the order of BUTTONS; the middle one shows what a press would do."""
    return [_PREVIOUS, _PAUSE if playing else _PLAY, _NEXT]


def button_center(index: int) -> tuple[float, float]:
    """Centre of a button, from the top left corner of the fully open panel."""
    column = TEXT_LEFT + (PANEL_W - TEXT_LEFT - TEXT_RIGHT) / 2.0
    return column + (index - 1) * BUTTON_SPACING, float(COVER_TOP + BUTTON_CY)


def button_at(x: float, y: float) -> int | None:
    """Index of the button under this point of the open panel, or None."""
    for index in range(len(BUTTONS)):
        cx, cy = button_center(index)
        if (x - cx) ** 2 + (y - cy) ** 2 <= (BUTTON_D / 2.0) ** 2:
            return index
    return None


class ButtonHover:
    """Fades the circle in under the pointed button and out everywhere else."""

    def __init__(self) -> None:
        self._target: int | None = None
        self._p = [0.0] * len(BUTTONS)

    @property
    def target(self) -> int | None:
        return self._target

    def point(self, index: int | None) -> None:
        self._target = index

    def tick(self, dt: float) -> None:
        self._p = [
            step_toward(p, 1.0 if i == self._target else 0.0, dt, HOVER_SECONDS)
            for i, p in enumerate(self._p)
        ]

    @property
    def blends(self) -> list[float]:
        """0..1 for every button."""
        return [smoothstep(p) for p in self._p]
