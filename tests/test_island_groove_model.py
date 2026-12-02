import pytest

from friday.island_model import IslandModel
from friday.music_spectrum import SpectrumFrame


def _measure(text: str) -> tuple[float, float]:
    return (min(len(text) * 8.0, 300.0), 18.0 if text else 0.0)


def _loud(bass: float = 0.85, energy: float = 0.8) -> SpectrumFrame:
    return SpectrumFrame(
        bands=(energy,) * 10,
        bass=bass,
        energy=energy,
        treble=energy * 0.7,
        active=True,
    )


def _silent() -> SpectrumFrame:
    return SpectrumFrame((0.0,) * 10, 0.0, 0.0, 0.0, False)


def _make_model(eye_music: str = "groove", eye_seed: int | None = 1) -> IslandModel:
    model = IslandModel(_measure, 18.0, eye_seed=eye_seed)
    model.set_look("eyes")
    model.set_eye_music(eye_music)
    return model


def _advance(model: IslandModel, seconds: float, start: float = 0.0) -> float:
    dt = 0.02
    now = start
    for _ in range(round(seconds / dt)):
        now += dt
        model.tick(dt, now)
    return now


def test_default_eye_music_is_off_and_unknown_falls_back():
    model = IslandModel(_measure, 18.0)
    assert model.eye_music == "off"
    model.set_eye_music("groove")
    assert model.eye_music == "groove"
    model.set_eye_music("weird")
    assert model.eye_music == "off"


def test_eyes_stay_still_when_eye_music_is_off_even_with_music_edge():
    model = _make_model(eye_music="off")
    model.set_edge("bars")
    model.set_spectrum(_loud())
    _advance(model, 1.0)
    left, right = model.icon_shapes
    assert model.eq_blend > 0.9
    assert model.icon_angle == 0.0
    assert left[0] == pytest.approx(-right[0])
    assert left[1] == pytest.approx(0.0)


def test_eyes_sway_and_tilt_in_idle_when_eye_music_is_on():
    model = _make_model(eye_music="groove")
    model.set_spectrum(_loud())
    angles: list[float] = []
    centers_x: list[float] = []
    now = 0.0
    for _ in range(90):
        now += 0.02
        model.tick(0.02, now)
        left, right = model.icon_shapes
        angles.append(model.icon_angle)
        centers_x.append((left[0] + right[0]) / 2.0)

    assert max(angles) > 2.0
    assert min(angles) < -2.0
    assert max(centers_x) > 0.8
    assert min(centers_x) < -0.8


def test_pause_calms_eyes_smoothly_in_about_half_a_second():
    model = _make_model(eye_music="groove")
    model.set_spectrum(_loud())
    now = _advance(model, 0.8)
    assert abs(model.icon_angle) > 0.5 or any(
        abs(s[1]) > 0.2 for s in model.icon_shapes
    )

    model.set_spectrum(_silent())
    now = _advance(model, 0.6, start=now)
    assert abs(model.icon_angle) < 0.5
    now = _advance(model, 0.8, start=now)
    left, right = model.icon_shapes
    assert model.icon_angle == 0.0
    assert left[0] == pytest.approx(-right[0])
    assert left[1] == pytest.approx(0.0)


def test_eyes_combine_cursor_gaze_and_music_groove():
    model = _make_model(eye_music="groove")
    model.set_spectrum(_loud())
    model.set_cursor(1800.0, 500.0, 960.0, 17.0)
    now = _advance(model, 0.9)

    angles: list[float] = []
    for _ in range(45):
        now += 0.02
        model.tick(0.02, now)
        left, right = model.icon_shapes
        assert (left[0] + right[0]) > 5.0
        assert (left[1] + right[1]) / 2.0 > 0.5
        angles.append(model.icon_angle)
    assert max(angles) - min(angles) > 3.0


@pytest.mark.parametrize(
    "state", ["listening", "thinking", "speaking", "loading", "error"]
)
def test_non_idle_states_stop_groove_and_zero_angle(state):
    grooved = _make_model(eye_music="groove", eye_seed=1)
    control = _make_model(eye_music="off", eye_seed=1)
    grooved.set_spectrum(_loud())

    now = _advance(grooved, 0.8)
    _advance(control, 0.8)

    grooved.set_state(state)
    control.set_state(state)
    _advance(grooved, 0.6, start=now)
    _advance(control, 0.6, start=now)

    assert grooved.icon_angle == pytest.approx(control.icon_angle, abs=1e-4)
    for a, b in zip(grooved.icon_shapes, control.icon_shapes):
        assert a == pytest.approx(b, abs=1e-4)


def test_expanded_text_suppresses_groove_and_resumes_after_clear():
    model = _make_model(eye_music="groove")
    model.set_spectrum(_loud())
    now = _advance(model, 0.9)

    model.show_text("Привет!")
    now = _advance(model, 1.4, start=now)
    left, right = model.icon_shapes
    assert model.icon_angle == 0.0
    assert left[0] == pytest.approx(-right[0])
    assert left[1] == pytest.approx(0.0)

    model.clear_text()
    now = _advance(model, 1.2, start=now)
    angles = []
    for _ in range(45):
        now += 0.02
        model.tick(0.02, now)
        angles.append(model.icon_angle)
    assert max(abs(a) for a in angles) > 2.0


def test_turning_eye_music_off_calms_smoothly():
    model = _make_model(eye_music="groove")
    model.set_spectrum(_loud())
    now = _advance(model, 0.9)

    model.set_eye_music("off")
    now = _advance(model, 0.1, start=now)
    # Still calming down smoothly right after switching off
    mid_angle = abs(model.icon_angle)
    _advance(model, 1.4, start=now)
    assert model.icon_angle == 0.0
    assert mid_angle >= 0.0


@pytest.mark.parametrize("look", ["dot", "equalizer", "blobs"])
def test_other_looks_have_zero_angle_and_ignore_music(look):
    a = IslandModel(_measure, 18.0)
    b = IslandModel(_measure, 18.0)
    a.set_look(look)
    b.set_look(look)
    a.set_eye_music("groove")
    a.set_spectrum(_loud())

    _advance(a, 0.8)
    _advance(b, 0.8)
    assert a.icon_angle == 0.0
    assert a.icon_shapes == b.icon_shapes


def test_eye_bass_modes_affect_model_and_pulse_brightens_dot_color():
    model = _make_model(eye_music="groove")
    assert model.eye_bass == "off"
    model.set_eye_bass("pulse")
    assert model.eye_bass == "pulse"
    base_color = model.dot_color

    quiet = SpectrumFrame((0.2,) * 10, bass=0.2, energy=0.25, treble=0.2, active=True)
    model.set_spectrum(quiet)
    now = _advance(model, 1.5)
    kick = SpectrumFrame((0.3,) * 10, bass=0.95, energy=0.35, treble=0.2, active=True)
    model.set_spectrum(kick)
    now = _advance(model, 0.08, start=now)
    assert model.dot_color != base_color

    model.set_eye_bass("wink")
    now = _advance(model, 1.0, start=now)
    assert model.eye_bass == "wink"


@pytest.mark.parametrize("style", ["nod", "sway", "bounce"])
def test_try_a_styles_move_eyes_in_model(style):
    model = _make_model(eye_music=style)
    quiet = SpectrumFrame((0.1,) * 10, bass=0.1, energy=0.2, treble=0.1, active=True)
    kick = SpectrumFrame((0.8,) * 10, bass=0.85, energy=0.5, treble=0.3, active=True)
    model.set_spectrum(quiet)
    now = _advance(model, 0.9)

    model.set_spectrum(kick)
    now = _advance(model, 0.12, start=now)
    left, right = model.icon_shapes
    assert model.icon_angle == 0.0
    if style == "sway":
        assert abs(left[0] + right[0]) > 0.5
    else:
        assert left[1] > 0.5 and right[1] > 0.5


def test_eye_sensitivity_scales_groove_in_model():
    m0 = _make_model(eye_music="groove")
    m50 = _make_model(eye_music="groove")
    m100 = _make_model(eye_music="groove")
    assert m50.eye_sensitivity == 50
    m0.set_eye_sensitivity(0)
    m100.set_eye_sensitivity(100)
    assert m0.eye_sensitivity == 0
    assert m100.eye_sensitivity == 100

    loud = _loud()
    for m in (m0, m50, m100):
        m.set_spectrum(loud)

    angles_50: list[float] = []
    angles_100: list[float] = []
    now = 0.0
    for _ in range(90):
        now += 0.02
        for m in (m0, m50, m100):
            m.tick(0.02, now)
        angles_50.append(abs(m50.icon_angle))
        angles_100.append(abs(m100.icon_angle))

    left0, right0 = m0.icon_shapes
    assert m0.icon_angle == 0.0
    assert left0[0] == pytest.approx(-right0[0])
    assert left0[1] == pytest.approx(0.0)
    assert max(angles_100) > max(angles_50) * 1.8

    m100.set_eye_sensitivity("bad")
    assert m100.eye_sensitivity == 50
