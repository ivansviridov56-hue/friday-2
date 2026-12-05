from friday.backdrop_lag import (
    DEFAULT_LAG_FRAMES,
    LAG_ENV,
    LAGGED_KINDS,
    MAX_LAG_FRAMES,
    OutlineLag,
    lag_from_env,
)


def _frame(n: int) -> list[tuple[float, float]]:
    return [(float(n), 0.0), (float(n), 1.0), (float(n), 2.0)]


def test_zero_lag_returns_the_current_outline() -> None:
    lag = OutlineLag(0)
    assert lag.push(_frame(1)) == _frame(1)
    assert lag.push(_frame(2)) == _frame(2)


def test_one_frame_lag_returns_the_previous_outline() -> None:
    lag = OutlineLag(1)
    assert lag.push(_frame(1)) == _frame(1)  # nothing older yet: the first one
    assert lag.push(_frame(2)) == _frame(1)
    assert lag.push(_frame(3)) == _frame(2)


def test_three_frame_lag() -> None:
    lag = OutlineLag(3)
    results = [lag.push(_frame(n)) for n in range(1, 7)]
    assert results == [_frame(1), _frame(1), _frame(1), _frame(1), _frame(2), _frame(3)]


def test_lag_is_clamped() -> None:
    assert OutlineLag(-4).frames == 0
    assert OutlineLag(99).frames == MAX_LAG_FRAMES


def test_env_parsing() -> None:
    assert lag_from_env({}) == DEFAULT_LAG_FRAMES
    assert lag_from_env({LAG_ENV: "2"}) == 2
    assert lag_from_env({LAG_ENV: " 0 "}) == 0
    assert lag_from_env({LAG_ENV: "abc"}) == DEFAULT_LAG_FRAMES
    assert lag_from_env({LAG_ENV: "50"}) == MAX_LAG_FRAMES
    assert lag_from_env({LAG_ENV: "-3"}) == 0


def test_only_mica_is_lagged() -> None:
    assert LAGGED_KINDS == {"wallpaper"}
