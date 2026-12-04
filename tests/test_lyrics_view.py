import pytest

from friday.lyrics_view import (
    DEFAULT_MODE,
    NEXT_ALPHA,
    SHIFT_ONE,
    SLIDE_SECONDS,
    LyricsView,
    mode_or_default,
)


def _rows(view: LyricsView) -> list[tuple[str, float, float]]:
    return [(row.text, row.y, row.alpha) for row in view.rows]


def _same(actual, expected) -> None:
    assert len(actual) == len(expected)
    for (text, y, alpha), (want_text, want_y, want_alpha) in zip(actual, expected):
        assert text == want_text
        assert y == pytest.approx(want_y)
        assert alpha == pytest.approx(want_alpha)


def _settled(mode: str, index: int, current: str, nxt: str) -> LyricsView:
    view = LyricsView()
    view.set_mode(mode)
    view.set_frame(index, current, nxt)
    view.tick(SLIDE_SECONDS)
    return view


def test_default_mode_is_off_and_shows_nothing() -> None:
    view = LyricsView()
    view.set_frame(0, "a", "b")
    view.tick(1.0)
    assert DEFAULT_MODE == "off"
    assert view.rows == ()
    assert view.has_text is False


def test_mode_or_default() -> None:
    assert mode_or_default("one") == "one"
    assert mode_or_default("two") == "two"
    assert mode_or_default("off") == "off"
    assert mode_or_default("weird") == DEFAULT_MODE
    assert mode_or_default(None) == DEFAULT_MODE


def test_one_line_mode_settled() -> None:
    view = _settled("one", 0, "a", "b")
    _same(_rows(view), [("a", 0.0, 1.0)])
    assert view.has_text is True


def test_two_line_mode_settled() -> None:
    view = _settled("two", 0, "a", "b")
    _same(_rows(view), [("a", 0.0, 1.0), ("b", 1.0, NEXT_ALPHA)])


def test_a_new_line_starts_invisible_below_its_place() -> None:
    view = LyricsView()
    view.set_mode("one")
    view.set_frame(0, "a", "b")
    _same(_rows(view), [("a", SHIFT_ONE, 0.0)])


def test_one_line_slide_midway() -> None:
    view = _settled("one", 0, "a", "b")
    view.set_frame(1, "b", "c")
    view.tick(SLIDE_SECONDS / 2)
    _same(
        _rows(view),
        [("a", -SHIFT_ONE / 2, 0.5), ("b", SHIFT_ONE / 2, 0.5)],
    )


def test_two_line_slide_midway() -> None:
    view = _settled("two", 0, "a", "b")
    view.set_frame(1, "b", "c")
    view.tick(SLIDE_SECONDS / 2)
    _same(
        _rows(view),
        [
            ("a", -0.5, 0.5),
            ("b", 0.5, NEXT_ALPHA + (1 - NEXT_ALPHA) * 0.5),
            ("c", 1.5, NEXT_ALPHA * 0.5),
        ],
    )


def test_slide_ends_in_the_settled_layout() -> None:
    view = _settled("two", 0, "a", "b")
    view.set_frame(1, "b", "c")
    view.tick(SLIDE_SECONDS * 3)
    _same(_rows(view), [("b", 0.0, 1.0), ("c", 1.0, NEXT_ALPHA)])


def test_a_changed_next_line_alone_does_not_slide() -> None:
    view = _settled("two", 0, "a", "b")
    view.set_frame(0, "a", "x")
    _same(_rows(view), [("a", 0.0, 1.0), ("x", 1.0, NEXT_ALPHA)])


def test_the_same_text_on_a_new_index_still_slides() -> None:
    view = _settled("one", 3, "chorus", "chorus")
    view.set_frame(4, "chorus", "end")
    _same(_rows(view)[:1], [("chorus", 0.0, 1.0)])
    view.tick(SLIDE_SECONDS / 2)
    assert len(view.rows) == 2


def test_a_gap_shows_only_the_dim_next_line_in_two_line_mode() -> None:
    view = _settled("two", -1, "", "a")
    _same(_rows(view), [("a", 1.0, NEXT_ALPHA)])
    assert view.has_text is False


def test_a_gap_shows_nothing_in_one_line_mode() -> None:
    view = _settled("one", -1, "", "a")
    assert view.rows == ()


def test_has_text_holds_while_the_old_line_fades_out() -> None:
    view = _settled("one", 0, "a", "b")
    view.set_frame(1, "", "c")
    assert view.has_text is True
    view.tick(SLIDE_SECONDS)
    assert view.has_text is False


def test_switching_the_mode_off_clears_the_rows() -> None:
    view = _settled("two", 0, "a", "b")
    view.set_mode("off")
    assert view.rows == ()
    assert view.has_text is False
    view.set_mode("one")
    _same(_rows(view), [("a", 0.0, 1.0)])


def test_invalid_mode_falls_back_to_the_default() -> None:
    view = LyricsView()
    view.set_mode("two")
    view.set_mode("nonsense")
    assert view.mode == DEFAULT_MODE


def test_negative_time_does_not_rewind_the_slide() -> None:
    view = _settled("one", 0, "a", "b")
    view.set_frame(1, "b", "c")
    view.tick(SLIDE_SECONDS / 2)
    before = _rows(view)
    view.tick(-5.0)
    assert _rows(view) == before


def test_clear_forgets_the_lines() -> None:
    view = _settled("two", 0, "a", "b")
    view.clear()
    assert view.rows == ()
    assert view.has_text is False
