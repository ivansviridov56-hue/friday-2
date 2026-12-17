"""Route one pointer sample per frame to the island's interactive surfaces."""
from __future__ import annotations

from collections.abc import Callable

from friday.island_buttons import format_button_line
from friday.island_input import InputGate
from friday.island_model import IslandModel
from friday.island_mouse import ClickWatcher, left_down, right_down
from friday.island_notif import format_notif_action_line
from friday.island_seek import format_seek_line

Point = tuple[float, float]


class IslandPointer:
    def __init__(self, position: Callable[[], Point]) -> None:
        self._position = position
        self._clicks = ClickWatcher()

    def update(
        self, model: IslandModel, origin: Point | None, gate: InputGate | None
    ) -> list[str]:
        """Return parent-process commands in the order they were generated."""
        if origin is None:
            model.set_notif_pointer(-1.0, -1.0, 0.0, 0.0)
            return []

        # Sample even while collapsed so a held button cannot start a new press.
        down = left_down()
        outside_check = False
        if model.keys_enabled:
            outside_check = self._clicks.update(down or right_down()) and model.key_panel_open

        gaze = model.look == "eyes"
        if gaze or model.hover_enabled or model.notif_shown or model.panel_shown or outside_check:
            coords = (*self._position(), *origin)
            model.set_pointer(*coords)
            model.set_notif_pointer(*coords)
            if gaze:
                model.set_cursor(*coords)
            if outside_check:
                model.click_at(*coords)
            if gate is not None:
                gate.update(model.solid_at(*coords))
            if model.panel_shown:
                model.point_buttons(*coords)
        else:
            model.set_notif_pointer(-1.0, -1.0, 0.0, 0.0)
            if gate is not None:
                gate.update(False)

        lines = []
        name = model.press_buttons(down)
        if name is not None:
            lines.append(format_button_line(name))
        seconds = model.press_seek(down)
        if seconds is not None:
            lines.append(format_seek_line(seconds))

        action = model.press_notif(down)
        if action is not None:
            lines.append(format_notif_action_line(*action))
        return lines
