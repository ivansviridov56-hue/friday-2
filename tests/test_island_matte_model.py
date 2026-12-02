from friday.island_model import IslandModel


def make() -> IslandModel:
    return IslandModel(lambda text: (len(text) * 7.0, 16.0), 16.0)


def test_default_view_is_flat_like_before():
    m = make()
    assert m.body_top == m.body_bottom == m.body_fill
    assert m.rim_color.startswith("#00")


def test_matte_changes_bottom_and_rim():
    m = make()
    m.set_view("matte", "both")
    assert m.body_top == m.body_fill
    assert m.body_bottom != m.body_top
    assert not m.rim_color.startswith("#00")


def test_bad_view_falls_back():
    m = make()
    m.set_view("matte", "both")
    m.set_view(123, None)
    assert m.body_top == m.body_bottom
