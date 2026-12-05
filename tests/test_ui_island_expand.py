import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from friday.hotkey_spec import normalize_hotkey

UI = Path(__file__).resolve().parent.parent / "friday" / "ui"


def read(name: str) -> str:
    return (UI / name).read_text(encoding="utf-8")


def test_panel_has_expand_section_and_hidden_hotkey_row():
    html = read("index.html")
    assert 'id="opt-island-expand"' in html
    assert 'id="island-hotkey-row" hidden' in html
    assert 'id="hotkey-field"' in html


def test_app_js_wires_expand_options_and_hotkey_calls():
    js = read("app.js")
    assert "set_island_expand" in js
    assert "set_island_hotkey" in js
    assert "island_expand_modes" in js
    assert "island-hotkey-row" in js


def test_styles_cover_hotkey_field():
    css = read("styles.css")
    assert ".hotkey-field" in css
    assert ".hotkey-field.capturing" in css


def _extract_capture_code() -> str:
    js = read("app.js")
    codes = re.search(r"const HOTKEY_CODES = \{.*?\n\};", js, re.S).group(0)
    func = re.search(r"function hotkeyFromEvent\(event\) \{.*?\n\}\n", js, re.S).group(0)
    return codes + "\n" + func


CASES = [
    {"code": "KeyF", "ctrlKey": True, "altKey": True},
    {"code": "KeyA", "shiftKey": True, "metaKey": True},
    {"code": "Digit5", "ctrlKey": True},
    {"code": "F12", "altKey": True},
    {"code": "F24", "altKey": True},
    {"code": "F25", "altKey": True},
    {"code": "Space", "ctrlKey": True, "altKey": True},
    {"code": "ArrowUp", "ctrlKey": True},
    {"code": "NumpadEnter", "ctrlKey": True},
    {"code": "PageDown", "altKey": True},
    {"code": "KeyF"},  # no modifier
    {"code": "ControlLeft", "ctrlKey": True},  # modifier alone
    {"code": "Backquote", "ctrlKey": True},
    {"code": "Backslash", "ctrlKey": True},
    {"code": "Slash", "altKey": True},
    {"code": "IntlBackslash", "ctrlKey": True},  # key the spec does not know
]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_js_combinations_are_accepted_by_python_spec():
    script = (
        _extract_capture_code()
        + "\nconst cases = "
        + json.dumps(CASES)
        + ";\nconsole.log(JSON.stringify(cases.map(hotkeyFromEvent)));"
    )
    out = subprocess.run(
        ["node", "-e", script], capture_output=True, text=True, check=True
    ).stdout
    results = json.loads(out)
    for case, combo in zip(CASES, results):
        if combo is None:
            continue
        # whatever the page builds, Python must take it as it is
        assert normalize_hotkey(combo) == combo, (case, combo)
    assert results[0] == "ctrl+alt+f"
    assert results[1] == "shift+win+a"
    assert results[5] is None  # F25
    assert results[10] is None and results[11] is None
    assert results[12] == "ctrl+`"
    assert results[13] == "ctrl+\\"
    assert results[14] == "alt+/"
    assert results[15] is None
