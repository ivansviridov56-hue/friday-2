from friday.lyrics_lrc import LyricLine, parse_lrc


def _pairs(raw: str) -> list[tuple[float, str]]:
    return [(round(line.start, 3), line.text) for line in parse_lrc(raw)]


def test_parses_basic_lines() -> None:
    raw = "[00:20.84]first\n[00:24.11]second"
    assert _pairs(raw) == [(20.84, "first"), (24.11, "second")]


def test_stamp_without_fraction() -> None:
    assert _pairs("[01:05]hello") == [(65.0, "hello")]


def test_three_digit_fraction() -> None:
    assert _pairs("[00:01.500]hello") == [(1.5, "hello")]


def test_one_digit_fraction() -> None:
    assert _pairs("[00:01.5]hello") == [(1.5, "hello")]


def test_several_stamps_on_one_line() -> None:
    raw = "[00:10.00][00:50.00]chorus"
    assert _pairs(raw) == [(10.0, "chorus"), (50.0, "chorus")]


def test_lines_are_sorted_by_time() -> None:
    raw = "[00:30.00]b\n[00:10.00]a\n[00:20.00]c"
    assert [line.text for line in parse_lrc(raw)] == ["a", "c", "b"]


def test_metadata_tags_are_ignored() -> None:
    raw = "[ar:Artist]\n[ti:Title]\n[offset:+500]\n[00:05.00]word"
    assert _pairs(raw) == [(5.0, "word")]


def test_empty_text_is_kept_as_a_gap() -> None:
    raw = "[00:05.00]word\n[00:09.00]\n[00:15.00]next"
    assert _pairs(raw) == [(5.0, "word"), (9.0, ""), (15.0, "next")]


def test_text_is_stripped() -> None:
    assert _pairs("[00:05.00]   spaced out  ") == [(5.0, "spaced out")]


def test_windows_line_endings() -> None:
    raw = "[00:05.00]a\r\n[00:06.00]b\r\n"
    assert _pairs(raw) == [(5.0, "a"), (6.0, "b")]


def test_plain_text_without_stamps_gives_nothing() -> None:
    assert parse_lrc("just words\nno stamps here") == []


def test_empty_input() -> None:
    assert parse_lrc("") == []


def test_line_is_immutable() -> None:
    line = LyricLine(1.0, "x")
    try:
        line.text = "y"  # type: ignore[misc]
    except AttributeError:
        return
    raise AssertionError("LyricLine must be frozen")
