"""The judging of the seek probe (the probe itself needs Windows and is live-checked)."""

from friday.seek_check import (
    EDGE_SECONDS,
    JUMP_SECONDS,
    SETTLE_SECONDS,
    TOLERANCE,
    SeekResult,
    judge,
    seek_target,
)


def test_the_probe_jumps_forward_when_there_is_room() -> None:
    assert seek_target(20.0, 200.0) == 20.0 + JUMP_SECONDS


def test_near_the_end_it_jumps_back_and_never_below_zero() -> None:
    assert seek_target(190.0, 200.0) == 190.0 - JUMP_SECONDS
    assert seek_target(0.0, 2 * JUMP_SECONDS + EDGE_SECONDS) == 0.0


def test_short_or_unknown_tracks_are_not_used() -> None:
    assert seek_target(5.0, 60.0) is None
    assert seek_target(5.0, 0.0) is None


def test_the_position_that_followed_the_request_means_accepted() -> None:
    assert judge(50.0, 50.0 + SETTLE_SECONDS, True, True) is SeekResult.ACCEPTED
    assert judge(50.0, 50.0 + TOLERANCE, True, False) is SeekResult.ACCEPTED


def test_an_unmoved_position_is_ignored_or_refused() -> None:
    assert judge(50.0, 20.0, True, True) is SeekResult.IGNORED
    assert judge(50.0, 20.0, False, True) is SeekResult.REFUSED
