import pytest

from friday.eye_geometry import EyeExpression
from friday.eye_sleep import (
    ASLEEP_TOP_LID,
    DROWSY_BLINK_SECONDS,
    DROWSY_SECONDS,
    DROWSY_SLEEP,
    SLEEP_AFTER,
    WAKE_SECONDS,
    EyeSleep,
)


def _advance(sleep: EyeSleep, seconds: float, **kw) -> None:
    dt = 0.05
    for _ in range(round(seconds / dt)):
        sleep.tick(dt, **kw)


def test_stays_awake_before_sleep_after():
    sleep = EyeSleep()
    _advance(sleep, SLEEP_AFTER - 1.0)
    assert sleep.sleepiness == 0.0
    assert sleep.is_awake is True
    assert sleep.apply(EyeExpression()) == EyeExpression()


def test_enters_drowsy_then_asleep_with_nod():
    sleep = EyeSleep()
    _advance(sleep, SLEEP_AFTER + 1.5)
    assert sleep.is_awake is False
    assert sleep.sleepiness == pytest.approx(DROWSY_SLEEP, abs=0.05)

    drowsy_expr = sleep.apply(EyeExpression())
    assert 0.4 < drowsy_expr.left.top_lid < ASLEEP_TOP_LID

    # Slow drowsy blink deepens top_lid temporarily.
    sleep_blink = EyeSleep(sleep_after=1.0, drowsy_seconds=5.0)
    _advance(sleep_blink, 1.0 + DROWSY_BLINK_SECONDS * 0.5)
    b_expr = sleep_blink.apply(EyeExpression())
    _advance(sleep_blink, DROWSY_BLINK_SECONDS)
    after_expr = sleep_blink.apply(EyeExpression())
    assert b_expr.left.top_lid > after_expr.left.top_lid

    # After drowsy phase completes, settles into deep sleep with breathing nod.
    _advance(sleep, DROWSY_SECONDS + 1.5)
    assert sleep.sleepiness == pytest.approx(1.0)
    ys = []
    for _ in range(40):
        sleep.tick(0.1)
        pose = sleep.apply(EyeExpression())
        assert pose.left.top_lid == pytest.approx(ASLEEP_TOP_LID)
        ys.append(pose.dy)
    assert max(ys) - min(ys) > 0.5


def test_poke_and_reset_quiet_wake_smoothly():
    sleep = EyeSleep(sleep_after=2.0, drowsy_seconds=1.0)
    _advance(sleep, 5.0)
    assert sleep.sleepiness == pytest.approx(1.0)

    sleep.poke()
    sleep.tick(WAKE_SECONDS * 0.5)
    assert 0.3 < sleep.sleepiness < 0.7

    _advance(sleep, WAKE_SECONDS)
    assert sleep.sleepiness == 0.0
    assert sleep.is_awake is True

    # reset_quiet keeps awake when cursor moves or music dances.
    _advance(sleep, 5.0, reset_quiet=True)
    assert sleep.sleepiness == 0.0


def test_inactive_wakes_smoothly_and_reset_is_immediate():
    sleep = EyeSleep(sleep_after=2.0, drowsy_seconds=1.0)
    _advance(sleep, 5.0)
    assert sleep.sleepiness == pytest.approx(1.0)

    sleep.tick(WAKE_SECONDS * 0.5, active=False)
    assert 0.3 < sleep.sleepiness < 0.7

    sleep.reset()
    assert sleep.sleepiness == 0.0
    assert sleep.is_awake is True
