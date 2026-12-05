"""Open / close animation and size of the island panel."""

from __future__ import annotations

from friday.island_edges import edge_scale, max_edge_reach
from friday.island_logic import WAVE_PAD
from friday.island_panel import (
    EDGE_ROOM,
    PANEL_H,
    PANEL_W,
    IslandPanel,
    panel_window_height,
)


def run(panel: IslandPanel, seconds: float = 2.0, allowed: bool = True) -> None:
    for _ in range(int(seconds / 0.02)):
        panel.tick(0.02, allowed)


def test_closed_panel_changes_nothing() -> None:
    panel = IslandPanel()
    run(panel)
    assert not panel.active
    assert panel.blend == 0.0
    assert panel.body_w(150.0) == 150.0
    assert panel.body_h(34.0) == 34.0
    assert panel.center_x(40.0, 330.0) == 40.0


def test_open_panel_reaches_the_agreed_size_and_centres_the_icon() -> None:
    assert (PANEL_W, PANEL_H) == (460, 220)
    panel = IslandPanel()
    panel.set_open(True)
    run(panel)
    assert panel.blend == 1.0
    assert panel.body_w(150.0) == PANEL_W
    assert panel.body_h(34.0) == PANEL_H
    assert panel.center_x(40.0, 330.0) == 330.0


def test_it_opens_and_closes_gradually() -> None:
    panel = IslandPanel()
    panel.set_open(True)
    panel.tick(0.1, True)
    assert 150.0 < panel.body_w(150.0) < PANEL_W
    run(panel)
    panel.set_open(False)
    panel.tick(0.1, True)
    assert 34.0 < panel.body_h(34.0) < PANEL_H
    run(panel)
    assert not panel.active


def test_it_yields_while_not_allowed_and_comes_back() -> None:
    panel = IslandPanel()
    panel.set_open(True)
    run(panel)
    run(panel, allowed=False)
    assert panel.blend == 0.0
    assert panel.wanted_open  # still asked to be open
    run(panel)
    assert panel.blend == 1.0


def test_window_is_tall_enough_for_the_panel_and_the_wave() -> None:
    assert panel_window_height(60) == PANEL_H + EDGE_ROOM
    assert panel_window_height(500) == 500


def test_window_leaves_room_for_the_music_edge_under_the_open_panel() -> None:
    # Regression (44a-4b known issue): the edge was cut off by the window bottom.
    assert EDGE_ROOM >= WAVE_PAD
    assert EDGE_ROOM > max_edge_reach()
    assert max_edge_reach() >= 10.5 * edge_scale(100)  # the deepest style, bars, at 100 %
    assert panel_window_height(60) - PANEL_H > max_edge_reach()
