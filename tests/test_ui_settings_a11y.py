"""Stage 46b: roles, labels and focus handling of the settings dialog."""

from html.parser import HTMLParser
from pathlib import Path

UI = Path(__file__).resolve().parent.parent / "friday" / "ui"


class _Collect(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.elements: list[tuple[str, dict[str, str | None]]] = []

    def handle_starttag(self, tag, attrs) -> None:
        self.elements.append((tag, dict(attrs)))


def _elements() -> list[tuple[str, dict[str, str | None]]]:
    parser = _Collect()
    parser.feed((UI / "index.html").read_text(encoding="utf-8"))
    return parser.elements


def _js() -> str:
    return (UI / "app.js").read_text(encoding="utf-8")


def test_settings_is_a_labelled_modal_dialog() -> None:
    by_id = {a["id"]: a for _t, a in _elements() if a.get("id")}
    dialog = by_id["settings"]
    assert dialog["role"] == "dialog"
    assert dialog["aria-modal"] == "true"
    assert dialog["aria-labelledby"] in by_id


def test_tabs_and_panes_reference_each_other() -> None:
    elements = _elements()
    by_id = {a["id"]: a for _t, a in elements if a.get("id")}
    tabs = [a for _t, a in elements if a.get("role") == "tab"]
    panes = [a for _t, a in elements if a.get("role") == "tabpanel"]
    assert len(tabs) == len(panes) == 4
    for tab in tabs:
        pane = by_id[tab["aria-controls"]]
        assert pane["role"] == "tabpanel"
        assert pane["aria-labelledby"] == tab["id"]
        assert pane["data-pane"] == tab["data-tab"]
    assert any(a.get("role") == "tablist" for _t, a in elements)


def test_only_the_selected_tab_is_in_the_tab_order() -> None:
    tabs = [a for _t, a in _elements() if a.get("role") == "tab"]
    selected = [t for t in tabs if t["aria-selected"] == "true"]
    assert len(selected) == 1 and selected[0]["tabindex"] == "0"
    assert all(t["tabindex"] == "-1" for t in tabs if t not in selected)


def test_script_handles_tab_keys_focus_trap_and_focus_return() -> None:
    js = _js()
    for key in ("ArrowDown", "ArrowUp", "Home", "End"):
        assert f'"{key}"' in js
    assert "settingsFocusables" in js
    assert "settingsButton.focus(" in js  # focus goes back when the dialog closes
    assert 'settingsPanel.classList.contains("closed")' in js  # Escape on a closed panel is a no-op
