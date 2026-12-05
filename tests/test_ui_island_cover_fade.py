"""The panel cover fades through (old out, new in) instead of switching at once."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QML = (ROOT / "friday" / "ui" / "island.qml").read_text(encoding="utf-8")
QUICK = (ROOT / "friday" / "island_quick.py").read_text(encoding="utf-8")


def test_a_new_cover_is_loaded_in_the_background_and_swapped_through_a_fade() -> None:
    assert "id: coverShown" in QML and "id: coverIncoming" in QML
    assert "asynchronous: true" in QML
    assert "id: coverSwap" in QML
    assert "duration: 250" in QML and "duration: 350" in QML
    assert "coverShown.source = coverIncoming.source" in QML


def test_two_covers_are_never_drawn_over_each_other() -> None:
    # two rounded pictures on top of each other add up their soft edges (light outline)
    assert "visible: false" in QML.split("id: coverIncoming", 1)[1].split("}", 1)[0]


def test_the_cover_change_has_its_own_signal() -> None:
    # `changed` fires every frame; the QML must react only to a real cover change
    assert "onCoverChanged" in QML
    assert "@Property(str, notify=coverChanged)" in QUICK
    assert "self.coverChanged.emit()" in QUICK
