from pathlib import Path

CSS = (
    Path(__file__).resolve().parent.parent / "friday" / "ui" / "styles.css"
).read_text(encoding="utf-8")


def _last_rule(selector: str) -> str:
    """Return the body of the last rule that starts with the exact selector."""
    start = CSS.rfind(selector + " {")
    assert start != -1, f"rule {selector} not found"
    return CSS[start : CSS.index("}", start)]


def test_chat_fades_at_edges():
    rule = _last_rule("#chat")
    assert "mask-image" in rule
    assert "-webkit-mask-image" in rule


def test_chat_scrollbar_hidden():
    assert "scrollbar-width: none" in _last_rule("#chat")
    assert "#chat::-webkit-scrollbar { display: none; }" in CSS


def test_chat_width_is_one_variable():
    rule = _last_rule("#chat")
    assert "--chat-width" in rule
    assert "width: min(var(--chat-width)" in rule


def test_chat_is_centered_on_the_dock_column():
    rule = _last_rule("#chat")
    assert "margin-left: calc(" in rule
    assert "--column-width" in rule
    assert "--column-width" in _last_rule(":root")
    assert "width: min(var(--column-width), 100%)" in _last_rule("#dock")
