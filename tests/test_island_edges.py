import pytest

from friday.island_edges import (
    BAR_MIN_DROP,
    DEFAULT_EDGE,
    DEFAULT_EDGE_SENSITIVITY,
    EDGES,
    bar_specs,
    edge_or_default,
    edge_scale,
    edge_sensitivity_or_default,
    is_music_edge,
    pulse_wave,
    should_show_music,
    smooth_shift,
    format_spectrum_line,
    parse_spectrum_line,
    SpectrumFrame,
    contour_shift,
)


def test_edges_and_defaults() -> None:
    assert DEFAULT_EDGE == "wave"
    assert EDGES == ("wave", "smooth", "contour", "bars", "pulse")
    assert edge_or_default("smooth") == "smooth"
    assert edge_or_default("contour") == "contour"
    assert edge_or_default("unknown") == "wave"
    assert edge_or_default(None) == "wave"
    assert is_music_edge("wave") is False
    assert all(is_music_edge(name) for name in ("smooth", "contour", "bars", "pulse"))


def test_should_show_music_rules() -> None:
    assert should_show_music("smooth", "idle", 0.0, True) is True
    assert should_show_music("bars", "loading", 0.01, True) is True
    assert should_show_music("wave", "idle", 0.0, True) is False
    assert should_show_music("smooth", "idle", 0.0, False) is False
    assert should_show_music("smooth", "idle", 0.2, True) is False
    for state in ("listening", "thinking", "speaking", "error"):
        assert should_show_music("pulse", state, 0.0, True) is False


def test_smooth_shift_zeros_at_ends_and_reacts_to_bands() -> None:
    bands = (0.0,) * 4 + (1.0,) + (0.0,) * 5
    assert smooth_shift(0.0, 122.0, bands, 0.5) == pytest.approx(0.0, abs=1e-9)
    assert smooth_shift(122.0, 122.0, bands, 0.5) == pytest.approx(0.0, abs=1e-9)
    mid = smooth_shift(55.0, 122.0, bands, 0.0)
    quiet = smooth_shift(55.0, 122.0, (0.0,) * 10, 0.0)
    assert mid > quiet + 4.0
    assert smooth_shift(50.0, 122.0, (), 0.0) == 0.0
    with pytest.raises(ValueError):
        smooth_shift(10.0, 0.0, bands, 0.0)


def test_bar_specs_layout_and_blend() -> None:
    assert bar_specs(122.0, (0.5,) * 10, 0.0) == []
    assert bar_specs(6.0, (0.5,) * 10, 1.0) == []
    bands = (0.8, 0.0, 0.8, 0.8, 0.8, 0.8, 0.8, 0.8, 0.8, 0.8)
    specs = bar_specs(122.0, bands, 1.0)
    assert len(specs) == 10
    assert specs[1].drop < BAR_MIN_DROP
    assert specs[4].drop > specs[0].drop > 3.0
    for a, b in zip(specs, specs[1:]):
        assert 0.0 < a.u0 < a.u1 < b.u0 < 122.0


def test_pulse_wave_blends_from_calm_to_beat() -> None:
    amp0, sp0, _ = pulse_wave(1.5, 1.0, bass=1.0, energy=1.0, treble=1.0, blend=0.0)
    assert amp0 == pytest.approx(1.5)
    assert sp0 == pytest.approx(1.0)
    amp1, sp1, spd1 = pulse_wave(1.5, 1.0, bass=1.0, energy=1.0, treble=1.0, blend=1.0)
    amp_q, sp_q, spd_q = pulse_wave(
        1.5, 1.0, bass=0.0, energy=0.0, treble=0.0, blend=1.0
    )
    assert amp1 > amp_q + 5.0
    assert sp1 > sp_q
    assert spd1 > spd_q


def test_spectrum_wire_round_trip() -> None:
    assert (
        format_spectrum_line(SpectrumFrame((0.0,) * 10, 0.0, 0.0, 0.0, False)) == "eq 0"
    )
    parsed_off = parse_spectrum_line("0")
    assert parsed_off is not None and parsed_off.active is False

    frame = SpectrumFrame(
        (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0), 0.85, 0.55, 0.25, True
    )
    line = format_spectrum_line(frame)
    assert line is not None and line.startswith("eq 1 ")
    parsed = parse_spectrum_line(line[3:])
    assert parsed is not None and parsed.active is True
    assert parsed.bass == pytest.approx(0.85, abs=0.002)
    assert parsed.bands[-1] == pytest.approx(1.0, abs=0.002)
    assert parse_spectrum_line("bad") is None
    assert (
        format_spectrum_line(SpectrumFrame((0.0,) * 10, float("nan"), 0.0, 0.0, True))
        is None
    )


def test_contour_shift_fades_at_ends_and_follows_bands() -> None:
    bands = (0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 0.0, 0.0, 0.0, 0.0)
    assert contour_shift(0.0, 122.0, bands) == 0.0
    assert contour_shift(122.0, 122.0, bands) == 0.0
    assert contour_shift(61.0, 122.0, bands) == pytest.approx(6.0, abs=0.05)
    assert contour_shift(61.0, 122.0, ()) == 0.0
    with pytest.raises(ValueError):
        contour_shift(10.0, 0.0, bands)


def test_edge_sensitivity_scale_and_defaults() -> None:
    assert DEFAULT_EDGE_SENSITIVITY == 50
    assert edge_scale(0) == 0.0
    assert edge_scale(50) == 1.0
    assert edge_scale(100) == 2.0
    assert edge_sensitivity_or_default(None) == 50
    assert edge_sensitivity_or_default(False) == 50
    assert edge_sensitivity_or_default(80) == 80


def test_edge_modes_scale_with_sensitivity() -> None:
    bands = (0.2, 0.4, 0.8, 1.0, 0.9, 0.8, 0.5, 0.3, 0.2, 0.1)
    assert smooth_shift(61.0, 122.0, bands, 0.3, scale=0.0) == 0.0
    assert smooth_shift(61.0, 122.0, bands, 0.3, scale=2.0) == pytest.approx(
        2.0 * smooth_shift(61.0, 122.0, bands, 0.3, scale=1.0)
    )
    assert contour_shift(61.0, 122.0, bands, scale=0.0) == 0.0
    assert contour_shift(61.0, 122.0, bands, scale=2.0) == pytest.approx(
        2.0 * contour_shift(61.0, 122.0, bands, scale=1.0)
    )
    bars0 = bar_specs(122.0, bands, 1.0, scale=0.0)
    bars1 = bar_specs(122.0, bands, 1.0, scale=1.0)
    bars2 = bar_specs(122.0, bands, 1.0, scale=2.0)
    assert all(b.drop == 0.0 for b in bars0)
    assert bars2[3].drop == pytest.approx(2.0 * bars1[3].drop)

    amp0, _, _ = pulse_wave(1.5, 1.0, 0.8, 0.7, 0.5, blend=1.0, scale=0.0)
    amp1, _, _ = pulse_wave(1.5, 1.0, 0.8, 0.7, 0.5, blend=1.0, scale=1.0)
    amp2, _, _ = pulse_wave(1.5, 1.0, 0.8, 0.7, 0.5, blend=1.0, scale=2.0)
    assert amp0 == 0.0
    assert amp2 == pytest.approx(2.0 * amp1)
