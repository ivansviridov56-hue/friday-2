import pytest

from friday.island_model import CAP_H, IslandModel
from friday.island_shape import edge_geometry
from friday.music_spectrum import SpectrumFrame


def _measure(text: str) -> tuple[float, float]:
    return float(len(text) * 8), 18.0


def _loud() -> SpectrumFrame:
    return SpectrumFrame(
        bands=(0.8,) * 10,
        bass=0.9,
        energy=0.8,
        treble=0.6,
        active=True,
    )


def _silent() -> SpectrumFrame:
    return SpectrumFrame((0.0,) * 10, 0.0, 0.0, 0.0, False)


def _step(model: IslandModel, seconds: float, dt: float = 0.02) -> None:
    now = 0.0
    steps = int(round(seconds / dt))
    for _ in range(steps):
        now += dt
        model.tick(dt, now)


def test_default_edge_and_unknown_fallback() -> None:
    model = IslandModel(_measure, 18.0)
    assert model.edge == "wave"
    assert model.eq_blend == 0.0
    model.set_edge("bars")
    assert model.edge == "bars"
    model.set_edge("unknown")
    assert model.edge == "wave"


def test_active_music_eases_blend_and_spectrum_in_calm_states() -> None:
    model = IslandModel(_measure, 18.0)
    model.set_edge("smooth")
    model.set_spectrum(_loud())
    _step(model, 0.6)
    assert model.eq_blend > 0.9
    assert model.spectrum.bass > 0.8

    model.set_state("loading")
    _step(model, 0.2)
    assert model.eq_blend > 0.9


@pytest.mark.parametrize("state", ["listening", "thinking", "speaking", "error"])
def test_active_states_yield_to_calm_wave(state: str) -> None:
    model = IslandModel(_measure, 18.0)
    model.set_edge("bars")
    model.set_spectrum(_loud())
    _step(model, 0.6)
    assert model.eq_blend > 0.9

    model.set_state(state)
    _step(model, 0.8)
    assert model.eq_blend < 0.02


def test_expanded_text_suppresses_equalizer_until_collapsed() -> None:
    model = IslandModel(_measure, 18.0)
    model.set_edge("smooth")
    model.set_spectrum(_loud())
    _step(model, 0.6)
    assert model.eq_blend > 0.9

    model.show_text("Привет, проверка текста")
    _step(model, 0.6)
    assert model.expand > 0.9
    assert model.eq_blend < 0.02

    model.clear_text()
    _step(model, 1.0)
    assert model.expand == 0.0
    assert model.eq_blend > 0.8


def test_pause_or_wave_mode_returns_to_calm() -> None:
    model = IslandModel(_measure, 18.0)
    model.set_edge("pulse")
    model.set_spectrum(_loud())
    _step(model, 0.6)
    assert model.eq_blend > 0.9

    model.set_spectrum(_silent())
    _step(model, 0.8)
    assert model.eq_blend == 0.0

    model.set_spectrum(_loud())
    _step(model, 0.6)
    assert model.eq_blend > 0.9
    model.set_edge("wave")
    _step(model, 0.8)
    assert model.eq_blend == 0.0


def test_pulse_mode_accelerates_phase_smoothly() -> None:
    calm = IslandModel(_measure, 18.0)
    pulse = IslandModel(_measure, 18.0)
    pulse.set_edge("pulse")
    pulse.set_spectrum(_loud())
    _step(calm, 0.8)
    _step(pulse, 0.8)
    assert pulse.phase > calm.phase + 1.0
    assert CAP_H == 34


def test_edge_sensitivity_scales_model_and_falls_back() -> None:
    m0 = IslandModel(_measure, 18.0)
    m50 = IslandModel(_measure, 18.0)
    m100 = IslandModel(_measure, 18.0)
    assert m50.edge_sensitivity == 50
    assert m50.edge_scale == 1.0

    m0.set_edge_sensitivity(0)
    m100.set_edge_sensitivity(100)
    assert m0.edge_scale == 0.0
    assert m100.edge_scale == 2.0

    for m in (m0, m50, m100):
        m.set_edge("bars")
        m.set_spectrum(_loud())
        _step(m, 0.9)

    def max_drop(m: IslandModel) -> float:
        out, _ = edge_geometry(
            460,
            150,
            34,
            m.edge,
            (m.wave_amplitude, m.wave_spatial, m.phase),
            m.spectrum,
            m.eq_phase,
            m.eq_blend,
            scale=m.edge_scale,
        )
        return max(y for _, y in out) - 34.0

    assert max_drop(m0) == pytest.approx(0.0, abs=1e-9)
    assert max_drop(m100) == pytest.approx(2.0 * max_drop(m50), abs=1e-5)

    m100.set_edge_sensitivity(True)
    assert m100.edge_sensitivity == 50
    m100.set_edge_sensitivity(101)
    assert m100.edge_sensitivity == 50
