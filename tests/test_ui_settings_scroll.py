import re
from pathlib import Path

UI = Path(__file__).resolve().parent.parent / "friday" / "ui"
CSS = (UI / "styles.css").read_text(encoding="utf-8")
HTML = (UI / "index.html").read_text(encoding="utf-8")


def _rule(selector: str) -> str:
    start = CSS.rfind("\n" + selector + " {")
    assert start != -1, f"rule {selector} not found"
    return CSS[start : CSS.index("}", start)]


def test_settings_body_wraps_all_sections():
    body = HTML[HTML.index('<div id="settings-body">') : HTML.index("</aside>")]
    assert body.count("<section") == 21
    assert 'id="sec-edge-sensitivity"' in body
    assert 'id="sec-eye-bass"' in body
    assert 'id="sec-eye-sensitivity"' in body
    assert 'id="sec-system-launch"' in body
    assert 'id="transparency"' in body
    head = HTML[
        HTML.index('<div class="settings-head">') : HTML.index(
            '<div id="settings-body">'
        )
    ]
    assert 'id="settings-close"' in head


def test_settings_panel_height_is_limited():
    rule = _rule("#settings")
    assert "--settings-max-h" in rule
    assert re.search(r"max-height:[^;]*100vh", rule)
    assert re.search(r"max-height:[^;]*var\(--settings-max-h\)", rule)


def test_settings_body_scrolls_with_fade_and_no_scrollbar():
    rule = _rule("#settings-body")
    assert "overflow-y: auto" in rule
    assert "scrollbar-width: none" in rule
    assert "mask-image" in rule and "-webkit-mask-image" in rule
    assert "#settings-body::-webkit-scrollbar { display: none; }" in CSS
