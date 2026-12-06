from pathlib import Path

import pytest

from friday.ui_events import State

UI_DIR = Path(__file__).resolve().parent.parent / "friday" / "ui"


@pytest.mark.parametrize("state", list(State))
def test_every_state_has_a_css_rule(state):
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    assert f"body.state-{state.value}" in css


def test_page_links_its_assets():
    html = (UI_DIR / "index.html").read_text(encoding="utf-8")
    assert 'href="styles.css"' in html
    assert 'src="app.js"' in html


def test_script_exposes_the_bridge_api():
    js = (UI_DIR / "app.js").read_text(encoding="utf-8")
    assert "window.fridayUi" in js
    assert "setState" in js
    assert "addMessage" in js


def test_script_exposes_set_level():
    js = (UI_DIR / "app.js").read_text(encoding="utf-8")
    assert "setLevel" in js
    assert "--lvl" in js


def test_circles_use_the_level_variable():
    css = (UI_DIR / "styles.css").read_text(encoding="utf-8")
    assert "var(--lvl)" in css


def test_settings_panel_has_island_edge_controls():
    html = (UI_DIR / "index.html").read_text(encoding="utf-8")
    js = (UI_DIR / "app.js").read_text(encoding="utf-8")
    assert 'id="opt-island-edge"' in html
    assert "ISLAND_EDGE_LABELS" in js
    assert "set_island_edge" in js


def test_settings_panel_has_stage45_island_feature_controls():
    html = (UI_DIR / "index.html").read_text(encoding="utf-8")
    js = (UI_DIR / "app.js").read_text(encoding="utf-8")
    for elem_id in (
        "opt-island-notifications",
        "island-notif-rows",
        "opt-island-notif-style",
        "opt-island-language",
        "opt-island-caps",
    ):
        assert f'id="{elem_id}"' in html
    for method in (
        "set_island_notifications",
        "set_island_notif_style",
        "set_island_language",
        "set_island_caps",
    ):
        assert method in js
    assert "ISLAND_TOGGLE_LABELS" in js
    assert "ISLAND_NOTIF_STYLE_LABELS" in js
