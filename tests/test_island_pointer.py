"""Frame-level checks with the real island model and simulated pointer input."""
from unittest.mock import Mock

import pytest

from friday.island_buttons import button_center
from friday.island_input import InputGate
from friday.island_model import CAP_H, IslandModel
from friday.island_notif import NotifItem
from friday.island_panel import PANEL_W
from friday.island_seek import BAR_LEFT, BAR_RIGHT, BAR_TOP
from friday.island_track import TrackInfo

ORIGIN = (960.0, CAP_H / 2)


def screen(x, y):
    return ORIGIN[0] - PANEL_W / 2 + x, y


def advance(model):
    for i in range(50):
        model.tick(0.02, (i + 1) * 0.02)


@pytest.fixture
def panel(monkeypatch):
    from friday import island_pointer

    model = IslandModel(lambda _: (30, 16), 16, eye_seed=1)
    model.set_track(TrackInfo("Song", "Artist", True, 0, 200), 0)
    model.set_look("eyes")
    model.set_expand_mode("both")
    model.toggle_panel()
    advance(model)
    pos = Mock(return_value=screen(*button_center(1)))
    left = Mock(return_value=False)
    right = Mock(return_value=False)
    monkeypatch.setattr(island_pointer, "left_down", left)
    monkeypatch.setattr(island_pointer, "right_down", right)
    gate = InputGate(Mock())
    pointer = island_pointer.IslandPointer(pos)
    return model, pos, left, right, gate, lambda: pointer.update(model, ORIGIN, gate)


@pytest.mark.parametrize("index,action", [(0, "previous"), (1, "toggle"), (2, "next")])
def test_one_sample_per_frame_and_one_command_per_click(panel, index, action):
    model, pos, left, right, gate, frame = panel
    pos.return_value = screen(*button_center(index))
    left.return_value = True
    assert frame() == []
    assert gate.solid and model.key_panel_open
    assert frame() == []
    left.return_value = False
    assert frame() == [f"panel button {action}"]
    assert frame() == []
    assert pos.call_count == left.call_count == 4
    assert right.call_count == 2


def test_seek_release_and_outside_right_click(panel):
    model, pos, left, right, gate, frame = panel
    pos.return_value = screen((BAR_LEFT + BAR_RIGHT) / 2, BAR_TOP)
    left.return_value = True
    assert frame() == []
    left.return_value = False
    assert frame() == ["panel seek 100.0"]
    pos.return_value = (10, 500)
    right.return_value = True
    assert frame() == []
    assert not gate.solid and not model.key_panel_open


def test_press_before_panel_opens_is_not_a_click(panel):
    model, pos, left, right, gate, frame = panel
    model.set_expand_mode("off")
    model.set_look("dot")
    advance(model)
    left.return_value = True
    assert frame() == []
    pos.assert_not_called()
    right.assert_not_called()
    model.set_panel(True)
    advance(model)
    assert frame() == []
    left.return_value = False
    assert frame() == []


def test_notification_appearing_under_held_mouse_needs_a_fresh_click(panel):
    model, pos, left, right, gate, frame = panel
    model.set_expand_mode("off")
    advance(model)
    pos.return_value = ORIGIN
    left.return_value = True
    frame()
    advance(model)  # let the notification cooldown after panel close expire
    model.show_notification(NotifItem(7, "App", "Title", "Body"))
    advance(model)
    assert model.notif_shown
    assert frame() == []
    left.return_value = False
    assert frame() == []
    left.return_value = True
    assert frame() == []
    left.return_value = False
    assert frame() == ["notif open 7"]


def test_closing_panel_before_release_cancels_the_press(panel):
    model, pos, left, right, gate, frame = panel
    left.return_value = True
    assert frame() == []
    model.toggle_panel()
    left.return_value = False
    assert frame() == []
    assert not gate.solid


def test_replacing_notification_during_a_press_cancels_the_click(panel):
    model, pos, left, right, gate, frame = panel
    model.set_expand_mode("off")
    for _ in range(3):
        advance(model)
    model.show_notification(NotifItem(7, "App", "First", "Body"))
    model.show_notification(NotifItem(8, "App", "Second", "Body"))
    advance(model)
    pos.return_value = ORIGIN
    left.return_value = True
    frame()
    pos.return_value = (10, 500)
    frame()
    for _ in range(10):
        advance(model)
        if model.notif.current and model.notif.current.notif_id == 8:
            break
    assert model.notif.current.notif_id == 8
    pos.return_value = ORIGIN
    left.return_value = False
    assert frame() == []
    assert model.notif.current.notif_id == 8


def test_windows_button_binding_is_reused_but_samples_are_live(monkeypatch):
    from friday import island_mouse as mouse

    state = Mock(side_effect=[0, 0x8000, 0])
    library = Mock()
    library.return_value.GetAsyncKeyState = state
    mouse._key_state.cache_clear()
    try:
        with monkeypatch.context() as patch:
            patch.setattr(mouse.sys, "platform", "win32")
            patch.setattr(mouse.ctypes, "WinDLL", library, raising=False)
            assert not mouse.left_down()
            assert mouse.left_down()
            assert not mouse.right_down()
        library.assert_called_once_with("user32")
        assert state.call_count == 3
    finally:
        mouse._key_state.cache_clear()
