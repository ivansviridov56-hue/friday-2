"""Frame-independent body bindings and animation continuity."""
from pathlib import Path
import re
from unittest.mock import Mock

import pytest

ROOT = Path(__file__).resolve().parents[1]
QUICK = (ROOT / "friday/island_quick.py").read_text(encoding="utf-8")
QML = (ROOT / "friday/ui/island.qml").read_text(encoding="utf-8")


@pytest.mark.parametrize("signal,names", [
    ("bodySizeChanged", ("bodyW", "bodyH")),
    ("appearanceChanged", ("bodyTop", "bodyBottom", "bodyFill", "bodyColor",
                           "textColor", "veilColor", "glossOpacity", "noiseSource",
                           "noiseOn", "rimColor")),
    ("changed", ("outline", "lightLine", "veilAlpha", "lineColor", "dotColor")),
])
def test_body_bindings_use_their_own_signals(signal, names):
    for name in names:
        assert re.search(rf"@Property\(.*notify={signal}\).*\n    def {name}\(", QUICK), name
    assert f"self.{signal}.emit()" in QUICK


def test_canvas_keeps_wave_clock_and_reads_gloss_once():
    assert "onTriggered: backend.frame(frameTime)" in QML
    assert "function onChanged() { bodyCanvas.requestPaint() }" in QML
    assert QML.count("backend.glossOpacity") == 1


def test_live_qt_signals_during_idle_resize_and_style_changes(monkeypatch, tmp_path):
    pytest.importorskip("PySide6")
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from friday import island_quick as quick

    monkeypatch.setattr(quick, "ROOT", tmp_path)
    app = quick.QGuiApplication.instance() or quick.QGuiApplication([])
    backend = quick.IslandBackend(quick.QFont())
    frame, size, style = Mock(), Mock(), Mock()
    backend.changed.connect(frame)
    backend.bodySizeChanged.connect(size)
    backend.appearanceChanged.connect(style)
    for _ in range(165):
        backend.frame(1 / 165)
    assert frame.call_count == 165
    assert not size.called and not style.called
    backend.set_theme("black")
    backend.set_glass_mode("gloss")
    backend.set_island_transparency(40)
    backend.set_island_view("glass", "rim", "off")
    backend.frame(1 / 165)
    assert style.call_count == 1
    assert backend.glossOpacity > 0
    assert not size.called
    for setter, args in (
        (backend.set_theme, ("windows",)),
        (backend.set_glass_mode, ("mica",)),
        (backend.set_island_transparency, (20,)),
        (backend.set_island_view, ("matte", "rim", "off")),
    ):
        style.reset_mock()
        setter(*args)
        backend.frame(1 / 165)
        style.assert_called_once_with()
        assert not size.called
    assert backend.glossOpacity == 0
    backend.show_text("A long answer that should expand the island")
    for _ in range(165):
        backend.frame(1 / 165)
        assert backend.bodyW == backend._model.body_w
        assert backend.bodyH == backend._model.body_h
    assert size.called
    size.reset_mock()
    backend.frame(1 / 165)
    assert not size.called and style.call_count == 1
    assert app is not None
