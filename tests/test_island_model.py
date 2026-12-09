import math

import pytest

from friday.island_logic import body_for, color_for, text_color_for
from friday.island_model import CAP_H, CAP_W, WRAP_W, IslandModel, mix_hex

LINE_H = 17.0


def fake_measure(text: str) -> tuple[float, float]:
    if not text:
        return 0.0, 0.0
    width = 8.0 * len(text)
    lines = max(1, math.ceil(width / WRAP_W))
    return min(width, float(WRAP_W)), LINE_H * lines


def make() -> IslandModel:
    return IslandModel(fake_measure, LINE_H)


def run(model: IslandModel, seconds: float, now: float = 0.0) -> float:
    step = 1 / 60
    for _ in range(int(round(seconds / step))):
        now += step
        model.tick(step, now)
    return now


def test_starts_collapsed_and_empty():
    m = make()
    assert m.body_w == CAP_W
    assert m.body_h == CAP_H
    assert m.visible_text == ""
    assert m.text_alpha == 0.0
    assert m.expand == 0.0


def test_mix_hex_endpoints_and_middle():
    assert mix_hex("#000000", "#ffffff", 0.0) == "#000000"
    assert mix_hex("#000000", "#ffffff", 1.0) == "#ffffff"
    assert mix_hex("#000000", "#ffffff", 0.5) == "#808080"


def test_short_text_keeps_the_collapsed_width():
    m = make()
    m.show_text("Привет")
    run(m, 1.0)
    assert m.body_w == pytest.approx(CAP_W)
    assert m.body_h == pytest.approx(35)


def test_long_text_opens_to_full_width_two_lines_and_scrolls():
    m = make()
    m.show_text("x" * 100)
    run(m, 1.0)
    assert m.body_w == pytest.approx(440)
    assert m.body_h == pytest.approx(52)
    assert m.scroll == pytest.approx(17)
    assert m.text_alpha == pytest.approx(1.0)


def test_clear_collapses_and_forgets_the_text():
    m = make()
    m.show_text("x" * 100)
    run(m, 1.0)
    m.clear_text()
    run(m, 1.0)
    assert m.body_w == pytest.approx(CAP_W)
    assert m.body_h == pytest.approx(CAP_H)
    assert m.visible_text == ""
    assert m.text_alpha == 0.0


def test_reveal_shows_a_growing_start_of_the_text_then_all_of_it():
    text = "Привет, босс. Расскажу про космос"
    m = make()
    m.start_reveal(text)
    assert m.visible_text == ""
    m.reveal_chunk(0, len(text), 1.0, 0.0)
    run(m, 3.0)
    assert m.visible_text
    assert text.startswith(m.visible_text)
    m.finish_reveal()
    assert m.visible_text == text


def test_chunk_is_ignored_when_the_text_is_not_revealed():
    m = make()
    m.show_text("Привет, босс")
    m.reveal_chunk(0, 5, 1.0, 0.0)
    assert m.visible_text == "Привет, босс"


def test_state_colour_fades_to_the_new_colour():
    m = make()
    m.set_state("listening")
    assert m.dot_color == color_for("idle")
    run(m, 0.5)
    assert m.dot_color == color_for("listening")


def test_theme_changes_the_colours():
    m = make()
    m.set_theme("black")
    assert m.body_color == body_for("black")
    assert m.text_color == text_color_for("black")
    run(m, 0.5)
    assert m.dot_color == color_for("idle", "black")


def test_pulse_runs_only_while_listening_or_speaking():
    m = make()
    assert m.pulse == 0.0
    m.set_state("listening")
    run(m, 0.65)
    assert m.pulse == pytest.approx(1.0, abs=0.02)
    m.set_state("idle")
    assert m.pulse == 0.0


def test_wave_eases_to_the_settings_of_the_state():
    m = make()
    assert m.wave_amplitude == pytest.approx(1.5)
    m.set_state("listening")
    run(m, 3.0)
    assert m.wave_amplitude == pytest.approx(3.0, abs=0.05)


def test_a_long_pause_between_ticks_is_clamped():
    m = make()
    m.tick(5.0, 5.0)
    assert m.phase == pytest.approx(0.1 * 1.2)


def test_line_height_must_be_positive():
    with pytest.raises(ValueError):
        IslandModel(fake_measure, 0)


def test_input_indicator_expands_island_and_yields_lyrics() -> None:
    m = make()
    m.set_lyric_mode("one")
    m.set_lyrics(0, "Строка песни для теста", "")
    run(m, 0.6)
    assert m.lyrics.text_alpha == pytest.approx(1.0)

    m.show_indicator("language", "EN", True)
    run(m, 0.35)
    assert m.indicator.text_alpha == pytest.approx(1.0)
    assert m.body_w >= 204.0

    # After 1.5s TTL + close, indicator fades out and lyrics return
    run(m, 2.3)
    assert not m.indicator.active
    assert m.lyrics.text_alpha == pytest.approx(1.0)


def test_input_indicator_ignored_while_speaking() -> None:
    m = make()
    m.set_state("speaking")
    m.show_indicator("caps", "CAPS ВКЛ", True)
    run(m, 0.35)
    assert not m.indicator.active


def test_indicator_returns_directly_to_lyrics_without_collapsing_to_idle() -> None:
    m = make()
    m.set_lyric_mode("one")
    m.set_lyrics(0, "Длинная строка песни для проверки ширины", "")
    run(m, 0.6)
    lyrics_w = m.body_w
    assert lyrics_w > 224.0

    m.show_indicator("language", "EN", True)
    run(m, 0.5)
    assert m.indicator.text_alpha == pytest.approx(1.0)

    # Step across the TTL boundary into lyrics restoration and verify width never drops to 150
    min_seen_w = m.body_w
    for _ in range(int(2.2 / 0.02)):
        m.tick(0.02, m._now + 0.02)
        min_seen_w = min(min_seen_w, m.body_w)
    assert min_seen_w >= 200.0
    assert m.lyrics.text_alpha == pytest.approx(1.0)


def test_notification_defers_for_two_seconds_after_speaking_and_catches_clicks() -> None:
    from friday.island_notif import BUSY_COOLDOWN_S, CARD_H, CARD_W, NotifItem

    m = make()
    m.set_state("speaking")
    m.show_notification(NotifItem(11, "Claude", "Ready", "Answer finished", ""))
    run(m, 0.5)
    assert not m.notif.active

    m.set_state("idle")
    run(m, BUSY_COOLDOWN_S - 0.1)
    assert not m.notif.active

    run(m, 0.45)
    assert m.notif_shown
    assert m.body_w == pytest.approx(CARD_W)
    assert m.body_h == pytest.approx(CARD_H)
    assert m.solid_at(100.0, 20.0, 100.0, 17.0)
    m.set_notif_pointer(100.0, 20.0, 100.0, 17.0)
    assert m.press_notif(True) is None
    assert m.press_notif(False) == ("open", 11)


def test_update_reveal_text_extends_text_without_resetting_progress() -> None:
    model = IslandModel(lambda text: (len(text) * 8.0, 20.0), line_height=20.0)
    model.start_reveal("Привет.")
    model.reveal_chunk(0, 7, 1.0, now=1.0)
    model.tick(0.5, now=1.5)
    shown_before = model.visible_text
    model.update_reveal_text("Привет. Как дела?")
    assert model.visible_text == shown_before
    model.finish_reveal()
    assert model.visible_text == "Привет. Как дела?"
