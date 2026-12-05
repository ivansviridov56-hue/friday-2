"""The panel cover fades in over the old one instead of switching at once."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QML = (ROOT / "friday" / "ui" / "island.qml").read_text(encoding="utf-8")
QUICK = (ROOT / "friday" / "island_quick.py").read_text(encoding="utf-8")


def test_a_new_cover_is_loaded_in_the_background_and_faded_in() -> None:
    assert "id: coverShown" in QML and "id: coverIncoming" in QML
    assert "asynchronous: true" in QML
    assert "id: coverFade" in QML and "duration: 300" in QML
    assert "coverShown.source = coverIncoming.source" in QML


def test_the_cover_change_has_its_own_signal() -> None:
    # `changed` fires every frame; the QML must react only to a real cover change
    assert "onCoverChanged" in QML
    assert "@Property(str, notify=coverChanged)" in QUICK
    assert "self.coverChanged.emit()" in QUICK
