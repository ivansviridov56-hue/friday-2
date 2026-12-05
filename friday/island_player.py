"""Layout of the player inside the open island panel (layout A). Pure numbers, no Qt.

The eyes stay in the top strip (the height of the collapsed island); under them the
cover is on the left, and the title with the progress will be on the right (44c-3).
"""

from __future__ import annotations

COVER_SIZE = 110  # px, a rounded square
COVER_RADIUS = 14  # px
COVER_PAD = 24  # px from the left edge of the panel
COVER_TOP = 72  # px from the top of the panel: the 34 px strip + 38 px, centred below it
TEXT_LEFT = COVER_PAD + COVER_SIZE + 20  # where the text column starts (44c-3)


def content_alpha(panel_blend: float, player_blend: float) -> float:
    """Opacity of the player content: it shows in the second half of the opening, only
    while there is a track."""
    appear = min(max((panel_blend - 0.5) * 2.0, 0.0), 1.0)
    return appear * min(max(player_blend, 0.0), 1.0)
