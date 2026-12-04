"""Island view "matte": a soft light edge over a see-through body (pure logic)."""

from __future__ import annotations

from collections.abc import Mapping

from friday.island_logic import with_alpha

VIEWS = ("tint", "matte", "glass")
DEFAULT_VIEW = "tint"
EDGE_LOOKS = ("gradient", "rim", "both")
DEFAULT_EDGE_LOOK = "both"

VIEW_ENV = "FRIDAY_ISLAND_VIEW"
EDGE_ENV = "FRIDAY_ISLAND_EDGE"

LIGHTEN_BOTTOM = 0.10  # how far the lower edge of the body moves toward white
RIM_ALPHA = 0.14  # opacity of the soft light rim
RIM_COLOR = "#ffffff"
NO_RIM = "#00ffffff"


def view_or_default(value: object) -> str:
    return value if isinstance(value, str) and value in VIEWS else DEFAULT_VIEW


def edge_look_or_default(value: object) -> str:
    return (
        value if isinstance(value, str) and value in EDGE_LOOKS else DEFAULT_EDGE_LOOK
    )


def view_from_env(env: Mapping[str, str]) -> str:
    return view_or_default(env.get(VIEW_ENV, "").strip().lower())


def edge_look_from_env(env: Mapping[str, str]) -> str:
    return edge_look_or_default(env.get(EDGE_ENV, "").strip().lower())


def lighten(color: str, amount: float) -> str:
    """'#rrggbb' moved toward white by amount 0..1."""
    h = color.lstrip("#")[:6]
    k = min(max(float(amount), 0.0), 1.0)
    parts = [int(h[i : i + 2], 16) for i in (0, 2, 4)]
    mixed = [round(c + (255 - c) * k) for c in parts]
    return "#" + "".join(f"{c:02x}" for c in mixed)


def uses_gradient(view: str, edge_look: str) -> bool:
    return view == "matte" and edge_look in ("gradient", "both")


def uses_rim(view: str, edge_look: str) -> bool:
    return view == "matte" and edge_look in ("rim", "both")


def body_stops(body: str, opacity: float, view: str, edge_look: str) -> tuple[str, str]:
    """(top, bottom) fill colours, '#aarrggbb'. Equal in the "tint" view."""
    top = with_alpha(body, opacity)
    if not uses_gradient(view, edge_look):
        return top, top
    return top, with_alpha(lighten(body, LIGHTEN_BOTTOM), opacity)


def rim_color(view: str, edge_look: str) -> str:
    return with_alpha(RIM_COLOR, RIM_ALPHA) if uses_rim(view, edge_look) else NO_RIM
