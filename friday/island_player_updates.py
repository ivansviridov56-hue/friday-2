"""Decouple the island player bindings from the continuously moving wave."""
from __future__ import annotations

from typing import NamedTuple

from friday.island_buttons import button_icons
from friday.island_model import IslandModel
from friday.island_player import progress_view


class Changes(NamedTuple):
    controls: bool
    progress: bool
    clock: bool


class Controls(NamedTuple):
    pause: float
    opacity: float
    hover: list[float]
    press: list[float]
    seek: list[float]


class PlayerUpdates:
    """Keep the last displayed values. The model still advances while hidden."""

    def __init__(self) -> None:
        self.view = (-1.0, "0:00", "")
        self.controls = Controls(0.0, 0.0, [0.0] * 3, [0.0] * 3, [0.0, 0.0])
        self.icons = button_icons(0.0)
        self._visible = False

    def refresh(self, model: IslandModel, now: float) -> Changes | None:
        # Keep updating through the closing fade, including when a voice answer
        # takes over. Restore all bindings before the first visible frame.
        if model.cover_alpha <= 0.0:
            self._visible = False
            return None

        first = not self._visible
        self._visible = True
        controls = Controls(
            model.pause_blend, model.button_opacity, model.button_hover,
            model.button_press, model.seek_bar,
        )
        view = progress_view(model.track, model.track_position(now))
        changed = Changes(
            first or controls != self.controls,
            first or view[0] != self.view[0],
            first or view[1:] != self.view[1:],
        )
        if controls.pause != self.controls.pause:
            self.icons = button_icons(controls.pause)
        self.controls = controls
        self.view = view
        return changed if any(changed) else None
