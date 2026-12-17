"""Public behavior of the island's streaming answer layout."""
from friday.island_model import CAP_W, IslandModel


def test_equal_length_correction_reflows_width_height_and_scroll():
    measured = []

    def measure(text):
        measured.append(text)
        return (280, 64) if text == "ШШШШ" else (80, 16)

    model = IslandModel(measure, 16)
    model.start_reveal("iiii")
    model.reveal_chunk(0, 4, 0.1, 0.0)
    for i in range(1, 11):
        model.tick(0.1, i / 10)
    assert model.body_w == CAP_W
    model.update_reveal_text("ШШШШ")
    for i in range(11, 21):
        model.tick(0.1, i / 10)
    assert model.body_w > CAP_W
    assert model.lines_h == 32
    assert model.scroll == 32
    assert measured.count("ШШШШ") == 1
    model.update_reveal_text("ШШШШ дальше")
    model.tick(0.1, 2.1)
    assert measured.count("ШШШШ") == 1


def test_markup_changes_on_correction_and_clears_after_collapse():
    model = IslandModel(lambda _: (90, 16), 16)
    model.start_reveal("a<b")
    model.reveal_chunk(0, 3, 0.1, 0.0)
    for i in range(1, 11):
        model.tick(0.1, i / 10)
    assert model.markup == "a&lt;b"
    model.update_reveal_text("a&b")
    assert model.markup == "a&amp;b"
    model.finish_reveal()
    model.clear_text()
    for i in range(11, 21):
        model.tick(0.1, i / 10)
    assert model.markup == model.visible_text == ""
    assert model.body_w == CAP_W and model.scroll == 0
