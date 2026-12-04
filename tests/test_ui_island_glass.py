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
