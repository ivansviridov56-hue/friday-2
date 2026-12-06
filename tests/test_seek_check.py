"""The judging of the seek probe (the probe itself needs Windows and is live-checked)."""

from friday.seek_check import (
    EDGE_SECONDS,
    JUMP_SECONDS,
    SETTLE_SECONDS,
    TOLERANCE,
    SeekResult,
    judge,
    judge_samples,
    seek_target,
)


def test_the_probe_jumps_forward_when_there_is_room() -> None:
    assert seek_target(20.0, 200.0) == 20.0 + JUMP_SECONDS


def test_near_the_end_it_jumps_back() -> None:
    assert seek_target(190.0, 200.0) == 190.0 - JUMP_SECONDS
    assert seek_target(50.0, 2 * JUMP_SECONDS + EDGE_SECONDS) == 20.0  # shortest track


def test_short_or_unknown_tracks_are_not_used() -> None:
    assert seek_target(5.0, 60.0) is None
    assert seek_target(5.0, 0.0) is None


def test_the_position_that_followed_the_request_means_accepted() -> None:
    assert judge(50.0, 50.0 + SETTLE_SECONDS, True, True) is SeekResult.ACCEPTED
    assert judge(50.0, 50.0 + TOLERANCE, True, False) is SeekResult.ACCEPTED


def test_an_unmoved_position_is_ignored_or_refused() -> None:
    assert judge(50.0, 20.0, True, True) is SeekResult.IGNORED
    assert judge(50.0, 20.0, False, True) is SeekResult.REFUSED


def test_a_jump_that_shows_late_is_still_accepted_and_the_delay_is_reported() -> None:
    samples = [(0.25, 123.6), (1.5, 124.9), (3.0, 156.4), (3.25, 156.7)]
    result, delay = judge_samples(153.4, samples, True, True)
    assert result is SeekResult.ACCEPTED
    assert delay == 3.0


def test_samples_that_never_jump_are_ignored_or_refused() -> None:
    samples = [(0.25, 123.6), (5.0, 128.4)]
    assert judge_samples(153.4, samples, True, True) == (SeekResult.IGNORED, None)
    assert judge_samples(153.4, samples, False, True) == (SeekResult.REFUSED, None)


def test_on_pause_the_position_must_stay_at_the_target() -> None:
    result, _delay = judge_samples(50.0, [(1.0, 50.5)], True, False)
    assert result is SeekResult.ACCEPTED
