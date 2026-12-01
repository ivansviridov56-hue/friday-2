from pathlib import Path

UI = Path(__file__).resolve().parent.parent / "friday" / "ui"


def read(name: str) -> str:
    return (UI / name).read_text(encoding="utf-8")


def test_panel_has_both_sensitivity_sliders_hidden_by_default():
    html = read("index.html")
    assert 'id="sec-edge-sensitivity" hidden' in html
    assert 'id="edge-sensitivity"' in html
    assert 'id="edge-sensitivity-value"' in html
    assert 'id="sec-eye-sensitivity" hidden' in html
    assert 'id="eye-sensitivity"' in html
    assert 'id="eye-sensitivity-value"' in html


def test_styles_cover_all_settings_range_sliders():
    css = read("styles.css")
    assert '#settings input[type="range"]' in css
    assert "accent-color: var(--idle-1)" in css


def test_app_js_wires_conditional_visibility_preview_and_save():
    js = read("app.js")
    assert "sec-edge-sensitivity" in js
    assert "sec-eye-sensitivity" in js
    assert "set_edge_sensitivity" in js
    assert "set_eye_sensitivity" in js
    assert '"input"' in js
    assert '"change"' in js
