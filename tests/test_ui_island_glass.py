from pathlib import Path

from friday.island_glass import GLASS_MODES
from friday.island_matte import VIEWS

UI = Path(__file__).resolve().parent.parent / "friday" / "ui"


def read(name: str) -> str:
    return (UI / name).read_text(encoding="utf-8")


def test_panel_has_glass_mode_section():
    html = read("index.html")
    assert 'id="island-glass-rows" hidden' in html
    assert 'id="opt-island-glass"' in html


def test_app_js_wires_all_views_and_glass_modes():
    js = read("app.js")
    for view in VIEWS:
        assert f"{view}:" in js
    for mode in GLASS_MODES:
        assert f"{mode}:" in js
    assert "set_island_glass" in js
    assert "island-glass-rows" in js


def _extract_blocks(qml: str, marker: str) -> list[str]:
    blocks: list[str] = []
    pos = 0
    while True:
        start = qml.find(marker, pos)
        if start == -1:
            return blocks
        if start > 0 and not qml[start - 1].isspace():
            pos = start + 1
            continue
        depth = 0
        for i in range(start, len(qml)):
            if qml[i] == "{":
                depth += 1
            elif qml[i] == "}":
                depth -= 1
                if depth == 0:
                    blocks.append(qml[start : i + 1])
                    pos = i + 1
                    break
        else:
            return blocks


def test_island_qml_renders_body_gloss_and_veil_in_single_canvas():
    qml = read("island.qml")
    canvases = _extract_blocks(qml, "Canvas {")
    assert len(canvases) == 1
    canvas = canvases[0]
    for prop in (
        "backend.outline",
        "backend.bodyTop",
        "backend.bodyBottom",
        "backend.glossOpacity",
        "backend.veilColor",
        "backend.veilAlpha",
    ):
        assert prop in canvas
    assert "bodyCanvas.requestPaint()" in canvas

    for shape in _extract_blocks(qml, "Shape {"):
        assert "backend.bodyTop" not in shape
        assert "backend.glossOpacity" not in shape
        assert "backend.veilAlpha" not in shape

    assert (
        qml.index("id: bodyCanvas")
        < qml.index("backend.noiseOn")
        < qml.index("backend.lightLine")
    )
