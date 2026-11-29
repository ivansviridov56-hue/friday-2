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
