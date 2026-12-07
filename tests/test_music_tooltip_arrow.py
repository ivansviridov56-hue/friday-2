"""The tooltip of the music circle has an arrow that keeps pointing at the circle (stage 19e-3)."""

from pathlib import Path

CSS = (Path(__file__).resolve().parent.parent / "friday" / "ui" / "styles.css").read_text(
    encoding="utf-8"
)


def rule(selector: str) -> str:
    return CSS.rsplit("\n" + selector + " {", 1)[1].split("}", 1)[0]


def test_arrow_follows_the_circle_when_the_tooltip_is_moved_from_the_window_edge():
    both = rule("#music-tooltip::before,\n#music-tooltip::after")
    assert "calc(50% - var(--tip-shift))" in both
    assert "clamp(16px," in both and "calc(100% - 16px)" in both


def test_arrow_is_a_triangle_pointing_down_and_does_not_catch_clicks():
    both = rule("#music-tooltip::before,\n#music-tooltip::after")
    assert "clip-path: polygon(0 0, 100% 0, 50% 100%)" in both
    assert "pointer-events: none" in both


def test_arrow_uses_the_same_colours_as_the_tooltip_including_the_cover_tint():
    border = rule("#music-tooltip::before")
    fill = rule("#music-tooltip::after")
    assert "var(--tip-border-cover, var(--tooltip-border, var(--stroke-open)))" in border
    assert "var(--tip-bg-cover, var(--tooltip-bg, var(--surface)))" in fill


def test_fill_triangle_starts_above_the_border_line_and_is_on_top_so_the_base_has_no_line():
    border = rule("#music-tooltip::before")
    fill = rule("#music-tooltip::after")
    assert "bottom: -7px; width: 12px; height: 6px" in border
    assert "bottom: -6px; width: 14px; height: 7px" in fill
    assert CSS.rindex("\n#music-tooltip::before {") < CSS.rindex("\n#music-tooltip::after {")


def test_arrow_adds_no_blur_and_no_extra_transition():
    both = rule("#music-tooltip::before,\n#music-tooltip::after")
    for text in (both, rule("#music-tooltip::before"), rule("#music-tooltip::after")):
        assert "backdrop-filter" not in text and "filter:" not in text
        assert "transition" not in text


def test_tooltip_fill_stays_inside_the_border_so_the_arrow_base_leaves_no_seam():
    body = rule("#music-tooltip")
    assert "background-clip: padding-box" in body
