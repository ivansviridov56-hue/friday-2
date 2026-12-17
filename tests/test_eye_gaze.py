import math
import pytest

from friday.eye_gaze import (
    IDLE_RETURN_SECONDS,
    MOVE_THRESHOLD_PX,
    EyeGaze,
    cursor_to_gaze,
)


def _step(gaze: EyeGaze, seconds: float, start: float, active: bool = True) -> float:
    dt = 0.05
    steps = round(seconds / dt)
    now = start
    for _ in range(steps):
        now += dt
        gaze.tick(dt, now, active=active)
    return now


# ---- cursor_to_gaze ----
def test_cursor_at_origin_gives_zero():
    assert cursor_to_gaze(960.0, 17.0, 960.0, 17.0) == (0.0, 0.0)


def test_cursor_directions():
    rx, ry = cursor_to_gaze(1500.0, 17.0, 960.0, 17.0)
    lx, ly = cursor_to_gaze(200.0, 17.0, 960.0, 17.0)
    dx, dy = cursor_to_gaze(960.0, 800.0, 960.0, 17.0)
    ux, uy = cursor_to_gaze(960.0, 0.0, 960.0, 17.0)
    assert rx > 0.9 and abs(ry) < 1e-6
    assert lx < -0.9 and abs(ly) < 1e-6
    assert abs(dx) < 1e-6 and dy > 0.9
    assert abs(ux) < 1e-6 and uy < -0.2


def test_far_screen_corners_still_pull_strongly():
    lx, ly = cursor_to_gaze(0.0, 1200.0, 960.0, 17.0)
    rx, ry = cursor_to_gaze(1920.0, 1200.0, 960.0, 17.0)
    assert lx < -0.5 and ly > 0.5
    assert rx > 0.5 and ry > 0.5
    assert math.hypot(lx, ly) <= 1.0 + 1e-9
    assert math.hypot(rx, ry) <= 1.0 + 1e-9


def test_nearby_cursor_moves_less_than_far_cursor():
    near_x, _ = cursor_to_gaze(980.0, 17.0, 960.0, 17.0)
    far_x, _ = cursor_to_gaze(1600.0, 17.0, 960.0, 17.0)
    assert 0.0 < near_x < far_x <= 1.0


# ---- EyeGaze ----
def test_starts_centred_without_cursor():
    gaze = EyeGaze()
    assert gaze.offset == (0.0, 0.0)
    gaze.tick(0.1, 1.0, active=True)
    assert gaze.offset == (0.0, 0.0)


def test_follows_cursor_while_active():
    gaze = EyeGaze()
    gaze.set_cursor(1800.0, 600.0, 960.0, 17.0)
    _step(gaze, 1.0, start=0.0, active=True)
    gx, gy = gaze.offset
    tx, ty = cursor_to_gaze(1800.0, 600.0, 960.0, 17.0)
    assert gx == pytest.approx(tx, abs=0.02)
    assert gy == pytest.approx(ty, abs=0.02)


def test_returns_to_centre_after_five_seconds_still():
    gaze = EyeGaze()
    gaze.set_cursor(1800.0, 600.0, 960.0, 17.0)
    now = _step(gaze, 1.0, start=0.0, active=True)
    assert gaze.offset[0] > 0.5

    now = _step(gaze, IDLE_RETURN_SECONDS - 1.5, start=now, active=True)
    assert gaze.offset[0] > 0.5

    now = _step(gaze, 2.5, start=now, active=True)
    assert gaze.offset == (0.0, 0.0)


def test_tiny_jitter_does_not_keep_eyes_awake():
    gaze = EyeGaze()
    gaze.set_cursor(1800.0, 600.0, 960.0, 17.0)
    now = _step(gaze, 1.0, start=0.0, active=True)

    # Sub-threshold wobble around the resting cursor
    for i in range(round((IDLE_RETURN_SECONDS + 1.0) / 0.1)):
        now += 0.1
        jitter = (MOVE_THRESHOLD_PX * 0.4) * (1 if i % 2 == 0 else -1)
        gaze.set_cursor(1800.0 + jitter, 600.0, 960.0, 17.0)
        gaze.tick(0.1, now, active=True)

    assert gaze.offset == (0.0, 0.0)


def test_slow_continuous_move_accumulates_and_stays_awake():
    gaze = EyeGaze()
    x = 1200.0
    gaze.set_cursor(x, 600.0, 960.0, 17.0)
    now = 0.0
    # 1 px per 0.1 s is below threshold in one step, but crosses it every 0.2 s
    for _ in range(70):
        now += 0.1
        x += 1.0
        gaze.set_cursor(x, 600.0, 960.0, 17.0)
        gaze.tick(0.1, now, active=True)

    assert gaze.offset[0] > 0.3


def test_moving_cursor_after_timeout_wakes_eyes():
    gaze = EyeGaze()
    gaze.set_cursor(1800.0, 600.0, 960.0, 17.0)
    now = _step(gaze, IDLE_RETURN_SECONDS + 2.0, start=0.0, active=True)
    assert gaze.offset == (0.0, 0.0)

    gaze.set_cursor(100.0, 600.0, 960.0, 17.0)
    _step(gaze, 1.0, start=now, active=True)
    assert gaze.offset[0] < -0.5


def test_inactive_returns_to_centre_even_when_cursor_moves():
    gaze = EyeGaze()
    gaze.set_cursor(1800.0, 600.0, 960.0, 17.0)
    now = _step(gaze, 1.0, start=0.0, active=True)
    assert gaze.offset[0] > 0.5

    gaze.set_cursor(100.0, 600.0, 960.0, 17.0)
    now = _step(gaze, 2.0, start=now, active=False)
    assert gaze.offset == (0.0, 0.0)

    # Moved less than 5 s ago -> wakes back up when active resumes
    _step(gaze, 1.0, start=now, active=True)
    assert gaze.offset[0] < -0.5


def test_stays_centred_on_return_if_cursor_did_not_move_while_inactive():
    gaze = EyeGaze()
    gaze.set_cursor(1800.0, 600.0, 960.0, 17.0)
    now = _step(gaze, 1.0, start=0.0, active=True)
    now = _step(gaze, IDLE_RETURN_SECONDS + 1.0, start=now, active=False)
    assert gaze.offset == (0.0, 0.0)

    _step(gaze, 1.0, start=now, active=True)
    assert gaze.offset == (0.0, 0.0)


def test_reset_clears_state():
    gaze = EyeGaze()
    gaze.set_cursor(1800.0, 600.0, 960.0, 17.0)
    _step(gaze, 1.0, start=0.0, active=True)
    assert gaze.offset != (0.0, 0.0)

    gaze.reset()
    assert gaze.offset == (0.0, 0.0)


def test_non_positive_dt_does_not_change_offset():
    gaze = EyeGaze()
    gaze.set_cursor(1800.0, 600.0, 960.0, 17.0)
    gaze.tick(0.0, 0.0, active=True)
    gaze.tick(-0.5, 1.0, active=True)
    assert gaze.offset == (0.0, 0.0)


def test_stationary_cursor_reuses_target_but_follows_moving_origin(monkeypatch):
    from unittest.mock import Mock

    project = Mock(wraps=cursor_to_gaze)
    monkeypatch.setattr("friday.eye_gaze.cursor_to_gaze", project)
    gaze = EyeGaze()
    for i in range(10):
        gaze.set_cursor(100, 50, 100, 30)
        gaze.tick(0.05, i * 0.05)
    assert project.call_count == 1
    assert gaze.offset[1] > 0
    gaze.set_cursor(100, 50, 100, 70)
    gaze.tick(0.2, 0.5)
    assert project.call_count == 2
    assert gaze.offset[1] < 0
    assert gaze.move_count == 0
    gaze.reset()
    gaze.set_cursor(100, 50, 100, 70)
    gaze.tick(0.05, 1)
    assert project.call_count == 3
