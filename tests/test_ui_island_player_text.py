"""The text column of the island player is wired from the backend to the QML."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QML = (ROOT / "friday" / "ui" / "island.qml").read_text(encoding="utf-8")
QUICK = (ROOT / "friday" / "island_quick.py").read_text(encoding="utf-8")


def _backend_names_used_by_the_player() -> set[str]:
    block = QML.split("id: playerText", 1)[1].split("Item {\n        x: backend.dotX", 1)[0]
    return set(re.findall(r"backend\.(\w+)", block))


def test_every_backend_name_the_player_uses_exists() -> None:
    for name in _backend_names_used_by_the_player():
        assert f"def {name}(" in QUICK, name


def test_the_texts_change_only_with_their_own_signal() -> None:
    # `changed` fires every frame: a title bound to it could never fade between tracks
    assert "@Property(str, notify=trackChanged)\n    def trackTitle" in QUICK
    assert "@Property(str, notify=trackChanged)\n    def trackArtist" in QUICK
    assert "self.trackChanged.emit()" in QUICK
    assert "function onTrackChanged()" in QML


def test_long_texts_are_cut_not_wrapped() -> None:
    block = QML.split("id: playerText", 1)[1].split("id: textSwap", 1)[0]
    assert block.count("elide: Text.ElideRight") == 2
    assert block.count("maximumLineCount: 1") == 2


def test_the_bar_is_hidden_without_a_known_length() -> None:
    block = QML.split("id: playerText", 1)[1].split("id: textSwap", 1)[0]
    assert block.count("visible: backend.trackProgress >= 0") == 2
