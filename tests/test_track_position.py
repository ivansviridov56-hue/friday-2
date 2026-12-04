from friday.track_position import TimelineSnapshot, current_position


def _snap(**overrides: float | bool) -> TimelineSnapshot:
    values: dict[str, float | bool] = {
        "position": 10.0,
        "updated_at": 100.0,
        "duration": 200.0,
        "playing": True,
    }
    values.update(overrides)
    return TimelineSnapshot(**values)  # type: ignore[arg-type]


def test_playing_track_advances_with_time() -> None:
    assert current_position(_snap(), now=105.0) == 15.0


def test_paused_track_stays_where_it_was() -> None:
    assert current_position(_snap(playing=False), now=150.0) == 10.0


def test_position_is_clamped_to_duration() -> None:
    assert current_position(_snap(), now=1000.0) == 200.0


def test_unknown_duration_is_not_clamped() -> None:
    assert current_position(_snap(duration=0.0), now=1000.0) == 910.0


def test_clock_before_update_does_not_go_back() -> None:
    assert current_position(_snap(), now=95.0) == 10.0


def test_negative_position_becomes_zero() -> None:
    assert current_position(_snap(position=-3.0, playing=False), now=100.0) == 0.0


def test_snapshot_is_immutable() -> None:
    snap = _snap()
    try:
        snap.position = 1.0  # type: ignore[misc]
    except AttributeError:
        return
    raise AssertionError("TimelineSnapshot must be frozen")
