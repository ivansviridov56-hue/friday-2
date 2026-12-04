from friday.lyrics_lrc import LyricLine
from friday.lyrics_timeline import (
    EMPTY_FRAME,
    LYRICS_LEAD_S,
    MAX_LINE_HOLD_S,
    LyricFrame,
    LyricsTimeline,
)

LINES = [
    LyricLine(10.0, "a"),
    LyricLine(20.0, "b"),
    LyricLine(30.0, ""),
    LyricLine(40.0, "d"),
]


def test_no_lines_gives_the_empty_frame() -> None:
    assert LyricsTimeline([]).frame(15.0) == EMPTY_FRAME


def test_before_the_first_line_only_the_next_is_known() -> None:
    assert LyricsTimeline(LINES).frame(5.0) == LyricFrame(-1, "", "a", 0.0)


def test_a_line_starts_exactly_on_its_time_code() -> None:
    frame = LyricsTimeline(LINES).frame(10.0)
    assert (frame.index, frame.current, frame.elapsed) == (0, "a", 0.0)


def test_middle_of_a_line() -> None:
    assert LyricsTimeline(LINES).frame(15.0) == LyricFrame(0, "a", "b", 5.0)


def test_next_line_takes_over_on_its_time_code() -> None:
    frame = LyricsTimeline(LINES).frame(20.0)
    assert (frame.index, frame.current, frame.next) == (1, "b", "")


def test_a_gap_shows_nothing_and_keeps_the_next_line() -> None:
    assert LyricsTimeline(LINES).frame(32.0) == LyricFrame(2, "", "d", 2.0)


def test_last_line_has_no_next() -> None:
    assert LyricsTimeline(LINES).frame(45.0) == LyricFrame(3, "d", "", 5.0)


def test_long_after_the_last_line_nothing_is_shown() -> None:
    frame = LyricsTimeline(LINES).frame(1000.0)
    assert (frame.index, frame.current, frame.next) == (3, "", "")


def test_a_line_is_held_up_to_the_limit_and_then_fades() -> None:
    timeline = LyricsTimeline([LyricLine(0.0, "a"), LyricLine(60.0, "b")])
    assert timeline.frame(MAX_LINE_HOLD_S).current == "a"
    late = timeline.frame(MAX_LINE_HOLD_S + 0.5)
    assert (late.index, late.current, late.next) == (0, "", "b")


def test_lead_shows_lines_earlier() -> None:
    frame = LyricsTimeline(LINES, lead=2.0).frame(8.0)
    assert (frame.index, frame.current, frame.elapsed) == (0, "a", 0.0)


def test_negative_position_is_before_the_first_line() -> None:
    assert LyricsTimeline(LINES).frame(-5.0) == LyricFrame(-1, "", "a", 0.0)


def test_equal_time_codes_use_the_last_line() -> None:
    timeline = LyricsTimeline([LyricLine(10.0, "a"), LyricLine(10.0, "b")])
    assert timeline.frame(10.0).current == "b"


def test_frame_is_immutable() -> None:
    frame = LyricFrame(0, "a", "b", 1.0)
    try:
        frame.current = "x"  # type: ignore[misc]
    except AttributeError:
        return
    raise AssertionError("LyricFrame must be frozen")


def test_default_constants_are_sane() -> None:
    assert 0.0 <= LYRICS_LEAD_S <= 1.5
    assert MAX_LINE_HOLD_S > 0.0
