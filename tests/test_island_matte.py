from friday.island_matte import (
    NO_RIM,
    body_stops,
    edge_look_from_env,
    edge_look_or_default,
    lighten,
    rim_color,
    uses_gradient,
    uses_rim,
    view_from_env,
    view_or_default,
)


def test_view_defaults_to_tint():
    assert view_or_default(None) == "tint"
    assert view_or_default("nope") == "tint"
    assert view_or_default("matte") == "matte"


def test_edge_look_defaults_to_both():
    assert edge_look_or_default(5) == "both"
    assert edge_look_or_default("rim") == "rim"


def test_env_is_read_case_insensitive():
    assert view_from_env({"FRIDAY_ISLAND_VIEW": " Matte "}) == "matte"
    assert view_from_env({}) == "tint"
    assert edge_look_from_env({"FRIDAY_ISLAND_EDGE": "GRADIENT"}) == "gradient"
    assert edge_look_from_env({"FRIDAY_ISLAND_EDGE": "x"}) == "both"


def test_lighten_limits():
    assert lighten("#000000", 1.0) == "#ffffff"
    assert lighten("#123456", 0.0) == "#123456"
    assert lighten("#ffffff", 0.5) == "#ffffff"
    assert lighten("#000000", 9.0) == "#ffffff"


def test_switches_per_edge_look():
    assert uses_gradient("matte", "gradient") and not uses_rim("matte", "gradient")
    assert uses_rim("matte", "rim") and not uses_gradient("matte", "rim")
    assert uses_gradient("matte", "both") and uses_rim("matte", "both")
    assert not uses_gradient("tint", "both") and not uses_rim("tint", "both")


def test_tint_has_equal_stops():
    top, bottom = body_stops("#202020", 0.5, "tint", "both")
    assert top == bottom


def test_matte_gradient_bottom_is_lighter_with_same_alpha():
    top, bottom = body_stops("#202020", 0.5, "matte", "gradient")
    assert top != bottom
    assert top[:3] == bottom[:3]
    assert int(bottom[3:5], 16) > int(top[3:5], 16)


def test_matte_rim_only_keeps_flat_body():
    top, bottom = body_stops("#202020", 0.5, "matte", "rim")
    assert top == bottom


def test_rim_color():
    assert rim_color("tint", "both") == NO_RIM
    assert rim_color("matte", "gradient") == NO_RIM
    assert rim_color("matte", "rim") != NO_RIM
