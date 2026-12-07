"""Guard against dropped script loads leaving circles styles unregistered."""

from __future__ import annotations

from pathlib import Path

from friday.circles_style import CIRCLE_STYLES

UI = Path(__file__).resolve().parent.parent / "friday" / "ui"
HTML = (UI / "index.html").read_text(encoding="utf-8")
CORE = (UI / "circles" / "core.js").read_text(encoding="utf-8")
WINDOW = (Path(__file__).resolve().parent.parent / "friday" / "window.py").read_text(
    encoding="utf-8"
)


def test_index_retries_a_failed_script_or_stylesheet_once() -> None:
    assert "retryAsset" in HTML
    assert "fridayRetried" in HTML
    assert "dropError" in HTML
    assert "fresh.async = false" in HTML


def test_circles_core_exposes_registration_checks_and_applies_late_style() -> None:
    assert "hasAll(names)" in CORE
    assert "registered()" in CORE
    assert "pendingName" in CORE


def test_window_readiness_requires_all_circles_styles_and_no_load_errors() -> None:
    assert "page_ready_script" in WINDOW
    assert "CIRCLE_STYLES" in WINDOW
    assert "fridayCircles.hasAll" in WINDOW
    assert "window.__fridayErrors" in WINDOW
    for name in CIRCLE_STYLES:
        assert f"circles/{name}.js" in HTML or name == "classic"
