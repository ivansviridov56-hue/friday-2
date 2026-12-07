"""The music circle is covered by an opaque cover, so it must stay a cheap GPU layer:
no backdrop blur and no shadow / border repaint when it is hovered (stage 19c-5)."""

from __future__ import annotations

import re
from pathlib import Path

UI = Path(__file__).resolve().parent.parent / "friday" / "ui"
CSS = (UI / "styles.css").read_text(encoding="utf-8")
THEMES = [p.read_text(encoding="utf-8") for p in (UI / "themes").glob("*.css")]


def _orb_rules(selector_regex: str) -> list[str]:
    return re.findall(rf"(?m)^{selector_regex}\s*\{{([^}}]*)\}}", CSS)


def test_orb_has_no_backdrop_filter():
    for body in _orb_rules(r"#music-orb"):
        assert "backdrop-filter" not in body
    assert "backdrop-filter: blur(24px) saturate(160%)" not in CSS


def test_orb_shadow_is_static_and_hover_does_not_repaint_it():
    base = "\n".join(_orb_rules(r"#music-orb"))
    assert "box-shadow: var(--orb-glow" in base
    for body in _orb_rules(r"#music-orb:hover"):
        assert "box-shadow" not in body
        assert "border-color" not in body
    for theme in THEMES:
        assert "#music-orb:hover" not in theme


def test_sheen_is_never_opacity_zero_so_its_layer_is_drawn_before_the_first_hover():
    # An opacity: 0 layer is not drawn at all, so its first hover / press had to create and
    # draw it (~90 ms stall, found with a page probe that is now removed). 1 % is invisible but drawn.
    rule = re.search(r"#music-orb::after\s*\{([^}]*)\}", CSS)
    assert rule, "missing #music-orb::after rule"
    assert "opacity: 0.01;" in rule.group(1)
    assert "opacity: 0;" not in rule.group(1)
    assert "#music-orb:hover::after { opacity: 1; }" in CSS


def test_hidden_orb_is_never_opacity_zero_so_its_layers_are_drawn_before_it_appears():
    # An opacity: 0 subtree is not drawn, so every orb layer was created and rasterized at the
    # moment the circle appeared (~100 ms stall). At 1 % it is invisible but already drawn.
    rule = re.search(r"#music-orb\.hidden\s*\{([^}]*)\}", CSS)
    assert rule, "missing #music-orb.hidden rule"
    assert "opacity: 0.01;" in rule.group(1)
    assert not re.search(r"opacity:\s*0;", rule.group(1))
    assert "pointer-events: none;" in rule.group(1)


def test_orb_has_no_rounded_clip_because_its_layers_are_round_themselves():
    # Bisect (19c-10 logs): the first appearance and the first press stalled ~75 ms while the orb
    # scaled / faded with a spinning child inside. The orb needs no overflow clip: spin, covers and
    # sheen all have border-radius 50%, so the clip only cost an extra GPU surface.
    blocks = re.findall(r"#music-orb\s*\{([^}]*)\}", CSS)
    main = next(b for b in blocks if "will-change: transform, opacity" in b)
    assert "overflow" not in main.replace("no overflow: hidden", "")
    for needle in ("#music-spin {", "#music-cover,\n#music-cover-next {"):
        rule = CSS.split(needle, 1)[1].split("}", 1)[0]
        assert "border-radius: 50%" in rule
    assert "border-radius: 50%" in CSS.split("#music-orb::after {", 1)[1].split("}", 1)[0]
