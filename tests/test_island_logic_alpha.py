from friday.island_logic import with_alpha


def test_opaque_keeps_the_colour():
    assert with_alpha("#202020", 1.0) == "#ff202020"


def test_fully_transparent_has_zero_alpha():
    assert with_alpha("#202020", 0.0) == "#00202020"


def test_half_opacity():
    assert with_alpha("#0c0f1d", 0.5) == "#800c0f1d"


def test_opacity_is_clamped():
    assert with_alpha("#202020", 2.0) == "#ff202020"
    assert with_alpha("#202020", -1.0) == "#00202020"
