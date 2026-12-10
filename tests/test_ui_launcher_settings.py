"""Tests for Stage 51d-2: Assistant settings UI for custom targets and scenes."""

from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path

UI = Path(__file__).resolve().parent.parent / "friday" / "ui"
HTML = (UI / "index.html").read_text(encoding="utf-8")
JS = (UI / "launcher_settings.js").read_text(encoding="utf-8")
APP = (UI / "app.js").read_text(encoding="utf-8")
CSS = (UI / "styles.css").read_text(encoding="utf-8")


class _Collect(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.by_id: dict[str, tuple[str, dict[str, str | None]]] = {}

    def handle_starttag(self, tag: str, attrs) -> None:
        attr_map = dict(attrs)
        elem_id = attr_map.get("id")
        if elem_id:
            self.by_id[elem_id] = (tag, attr_map)


def _elements_by_id() -> dict[str, tuple[str, dict[str, str | None]]]:
    parser = _Collect()
    parser.feed(HTML)
    return parser.by_id


def test_launcher_settings_script_is_compact_and_loaded_before_app() -> None:
    assert len(JS.splitlines()) <= 300
    assert 'src="launcher_settings.js"' in HTML
    assert HTML.index('src="launcher_settings.js"') < HTML.index('src="app.js"')


def test_assistant_pane_has_target_and_scene_controls() -> None:
    pane_html = HTML[HTML.index('id="pane-assistant"') :]
    pane_html = pane_html[: pane_html.index("</div>\n      </div>")]
    by_id = _elements_by_id()

    expected_ids = (
        "launcher-targets-list",
        "launcher-target-name",
        "launcher-target-kind",
        "launcher-target-value",
        "launcher-target-browse",
        "launcher-target-aliases",
        "launcher-target-cancel",
        "launcher-target-add",
        "launcher-target-status",
        "launcher-scenes-list",
        "launcher-scene-name",
        "launcher-scene-aliases",
        "launcher-step-kind",
        "launcher-step-target",
        "launcher-step-volume-wrap",
        "launcher-step-volume",
        "launcher-step-add",
        "launcher-scene-steps",
        "launcher-scene-cancel",
        "launcher-scene-save",
        "launcher-scene-status",
    )
    for elem_id in expected_ids:
        assert f'id="{elem_id}"' in pane_html
        assert elem_id in by_id

    for field_id in (
        "launcher-target-name",
        "launcher-target-kind",
        "launcher-target-value",
        "launcher-target-aliases",
        "launcher-scene-name",
        "launcher-scene-aliases",
        "launcher-step-kind",
        "launcher-step-target",
        "launcher-step-volume",
    ):
        _, attrs = by_id[field_id]
        assert attrs.get("aria-label")

    for status_id in ("launcher-target-status", "launcher-scene-status"):
        _, attrs = by_id[status_id]
        assert attrs.get("role") == "status"
        assert attrs.get("aria-live") == "polite"

    assert "hidden" in by_id["launcher-target-browse"][1]
    assert "hidden" in by_id["launcher-step-volume-wrap"][1]
    assert "hidden" in by_id["launcher-target-cancel"][1]
    assert "hidden" in by_id["launcher-scene-cancel"][1]


def test_launcher_settings_script_wires_pywebview_api_and_app_js() -> None:
    for symbol in (
        "window.fridayLauncherSettings",
        "set_launcher_targets",
        "set_launcher_scenes",
        "browse_launcher_exe",
        "launcher_builtin_targets",
        "launcher_max_scene_steps",
    ):
        assert symbol in JS

    assert "window.fridayLauncherSettings.render" in APP
    assert "window.fridayLauncherSettings.clearFeedback" in APP


def test_styles_define_launcher_settings_classes() -> None:
    for selector in (
        ".launcher-list",
        ".launcher-item-row",
        ".launcher-item-row.is-editing",
        ".launcher-item-badge",
        ".launcher-row-actions",
        ".launcher-edit-btn",
        ".launcher-del-btn",
        ".setting-select",
        ".launcher-step-chip",
    ):
        assert selector in CSS
