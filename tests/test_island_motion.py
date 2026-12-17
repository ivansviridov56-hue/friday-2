"""Frame timing and spectrum transitions through the public island API."""
from friday.island_model import IslandModel
from friday.music_spectrum import SpectrumFrame


def test_idle_reuses_silent_spectrum_but_wave_keeps_moving():
    model = IslandModel(lambda _: (0, 0), 16)
    initial = model.spectrum
    model.tick(0.016, 0.016)
    assert model.spectrum is initial
    assert model.phase > 0 and model.eq_phase > 0


def test_muting_fades_bands_and_resumes_latest_target():
    model = IslandModel(lambda _: (0, 0), 16)
    model.set_edge("pulse")
    active = SpectrumFrame((0.8,) * 10, 0.5, 0.7, 0.4, True)
    model.set_spectrum(active)
    model.tick(0.05, 0.05)
    before = model.spectrum
    blend = model.eq_blend
    model.set_audio_silent(True)
    model.set_spectrum(active._replace(bass=0.9))
    model.tick(0.05, 0.10)
    assert not model.spectrum.active
    assert 0 < model.spectrum.bass < before.bass
    assert 0 < model.eq_blend < blend
    model.set_audio_silent(False)
    model.tick(0.1, 0.20)
    assert model.spectrum.active and model.spectrum.bass > 0.5


def test_equal_levels_still_update_activity_at_zero_dt():
    model = IslandModel(lambda _: (0, 0), 16)
    model.set_spectrum(model.spectrum._replace(active=True))
    model.tick(0, 0)
    assert model.spectrum.active
    assert model.phase == 0
