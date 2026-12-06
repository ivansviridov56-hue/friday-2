"""The player buttons of the open island panel: layout, icons and hover. No Qt here.

Previous, play / pause and next stand in a row under the progress bar, centred in the
text column. A soft circle fades in behind the button under the cursor; while the mouse
button is held on it the circle is brighter and the icon a bit smaller. A press counts
on release, if the cursor is still on the button it started on. The island then prints
a line for the main program (see player_control.py).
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
PRESS_ALPHA = 0.22  # the circle while the button is held down
PRESS_SCALE = 0.94  # the icon while the button is held down
PRESS_SECONDS = 0.16  # slow enough that a quick click does not twitch
MORPH_SECONDS = 0.25  # play <-> pause
OFF_ALPHA = 0.35  # the buttons while the shown track is not live: dimmed, not clickable
ENABLE_SECONDS = 0.25
_LINE_PREFIX = "panel button "

# SVG paths in a BUTTON_D x BUTTON_D box.
_PREVIOUS = "M 9 10 h 3 v 12 h -3 Z M 23 10 L 13 16 L 23 22 Z"
# Pause and play are two quadrilaterals each (top left, top right, bottom right, bottom
# left), so one turns into the other point by point: the bars become the triangle.
_PAUSE_QUADS = (
    ((11.0, 9.0), (14.5, 9.0), (14.5, 23.0), (11.0, 23.0)),
    ((17.5, 9.0), (21.0, 9.0), (21.0, 23.0), (17.5, 23.0)),
)
_PLAY_QUADS = (  # the triangle (12, 9) (23, 16) (12, 23), cut at x = 17.5
    ((12.0, 9.0), (17.5, 12.14), (17.5, 19.86), (12.0, 23.0)),
    ((17.5, 12.14), (23.0, 16.0), (23.0, 16.0), (17.5, 19.86)),
)
_NEXT = "M 9 10 L 19 16 L 9 22 Z M 20 10 h 3 v 12 h -3 Z"


def toggle_path(pause: float) -> str:
    """The middle icon: 0 = play, 1 = pause, in between = on its way."""
    t = min(1.0, max(0.0, pause))
    parts = []
    for play, bars in zip(_PLAY_QUADS, _PAUSE_QUADS, strict=True):
        points = [
            (p[0] + (b[0] - p[0]) * t, p[1] + (b[1] - p[1]) * t)
            for p, b in zip(play, bars, strict=True)
        ]
        parts.append("M " + " L ".join(f"{x:.2f} {y:.2f}" for x, y in points) + " Z")
    return " ".join(parts)


def button_icons(pause: float) -> list[str]:
    """The paths in the order of BUTTONS; the middle one shows what a press would do."""
    return [_PREVIOUS, toggle_path(pause), _NEXT]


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


def format_button_line(name: str) -> str:
    """The line the island prints when a button was pressed."""
    return _LINE_PREFIX + name


def parse_button_line(line: str) -> str | None:
    """The button name from such a line, None for any other line."""
    if not line.startswith(_LINE_PREFIX):
        return None
    name = line[len(_LINE_PREFIX) :]
    return name if name in BUTTONS else None


class ButtonState:
    """Hover and press of the buttons: what was clicked and how far each one is lit."""

    def __init__(self) -> None:
        self._target: int | None = None
        self._p = [0.0] * len(BUTTONS)
        self._down = False
        self._armed: int | None = None  # the button the current press started on
        self._q = [0.0] * len(BUTTONS)
        self._on = 1.0
        self._morph = 0.0

    @property
    def target(self) -> int | None:
        return self._target

    def point(self, index: int | None) -> None:
        self._target = index

    @property
    def held(self) -> int | None:
        """The button shown as pressed: held down, with the cursor still on it."""
        return self._armed if self._armed == self._target else None

    def press(self, down: bool) -> int | None:
        """Call with the state of the left mouse button after `point`. Returns the index
        of a button when it was just clicked (released where the press started)."""
        clicked = None
        if down and not self._down:
            self._armed = self._target
        elif not down and self._down:
            clicked = self.held
            self._armed = None
        self._down = down
        return clicked

    @property
    def opacity(self) -> float:
        """1 = usable buttons, OFF_ALPHA = dimmed."""
        return OFF_ALPHA + (1.0 - OFF_ALPHA) * smoothstep(self._on)

    @property
    def pause_blend(self) -> float:
        """0..1: how far the middle icon is on its way from play to pause."""
        return smoothstep(self._morph)

    def tick(
        self,
        dt: float,
        enabled: bool = True,
        animate: bool = True,
        playing: bool = False,
    ) -> None:
        """`enabled` dims the row when False; without `animate` (nothing is on screen)
        it changes at once."""
        target = 1.0 if enabled else 0.0
        self._on = step_toward(self._on, target, dt, ENABLE_SECONDS) if animate else target
        goal = 1.0 if playing else 0.0
        self._morph = step_toward(self._morph, goal, dt, MORPH_SECONDS) if animate else goal
        self._p = [
            step_toward(p, 1.0 if i == self._target else 0.0, dt, HOVER_SECONDS)
            for i, p in enumerate(self._p)
        ]
        held = self.held
        self._q = [
            step_toward(q, 1.0 if i == held else 0.0, dt, PRESS_SECONDS)
            for i, q in enumerate(self._q)
        ]

    @property
    def blends(self) -> list[float]:
        """0..1 for every button."""
        return [smoothstep(p) for p in self._p]

    @property
    def press_blends(self) -> list[float]:
        """0..1 for every button: how far it looks pressed."""
        return [smoothstep(q) for q in self._q]
