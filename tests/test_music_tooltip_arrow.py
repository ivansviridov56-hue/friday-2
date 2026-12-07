"""The tooltip of the music circle has no arrow (stage 19e-7: tried in 19e-3..19e-6, removed by the user's decision)."""

from pathlib import Path

CSS = (Path(__file__).resolve().parent.parent / "friday" / "ui" / "styles.css").read_text(
    encoding="utf-8"
)


def test_tooltip_has_no_arrow_pseudo_elements():
    assert "#music-tooltip::before" not in CSS
    assert "#music-tooltip::after" not in CSS


def test_tooltip_keeps_its_border_and_its_shift_from_the_window_edge():
    assert "border: 1px solid var(--tip-border-cover" in CSS
    assert "background-clip" not in CSS.split("#music-tooltip {", 1)[1].split("}", 1)[0]
    assert "--tip-shift" in CSS
