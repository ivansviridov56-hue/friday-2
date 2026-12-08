"""The classic circles change their shape in place, each one on its own, like before stage 19b-1 (stage 20-2)."""

from pathlib import Path

CSS = (Path(__file__).resolve().parent.parent / "friday" / "ui" / "styles.css").read_text(encoding="utf-8")


def test_each_circle_morphs_its_border_radius_in_place():
    for n in ("1", "2", "3", "4"):
        chunk = CSS.split(f"@keyframes morph{n} {{", 1)[1].split("\n}\n", 1)[0]
        assert "border-radius" in chunk, n
        assert "rotate:" not in chunk, n
        assert f"morph{n} " in CSS.split(f".c{n} {{", 1)[1].split("}", 1)[0]


def test_circles_have_no_shared_rotation():
    assert "circles-spin" not in CSS
