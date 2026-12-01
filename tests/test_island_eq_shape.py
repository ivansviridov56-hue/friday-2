import pytest

from friday.island_shape import body_outline, edge_geometry, light_line
from friday.music_spectrum import SpectrumFrame

CALM = (1.5, 1.0, 0.4)
LOUD = SpectrumFrame(
    bands=(0.2, 0.4, 0.7, 0.9, 1.0, 0.9, 0.7, 0.5, 0.3, 0.2),
    bass=0.85,
    energy=0.65,
    treble=0.3,
    active=True,
)


def test_wave_and_zero_blend_match_plain_outline() -> None:
    expected = (
        body_outline(460, 150, 34, *CALM),
        light_line(460, 150, 34, *CALM),
    )
    assert edge_geometry(460, 150, 34, "wave", CALM, LOUD, blend=1.0) == expected
    for mode in ("smooth", "contour", "bars", "pulse", "unknown"):
        assert edge_geometry(460, 150, 34, mode, CALM, LOUD, blend=0.0) == expected


def test_smooth_and_pulse_drop_further_under_music() -> None:
    calm_out, _ = edge_geometry(460, 150, 34, "wave", CALM, LOUD, blend=1.0)
    smooth_out, smooth_line = edge_geometry(
        460, 150, 34, "smooth", CALM, LOUD, eq_phase=0.0, blend=1.0
    )
    assert max(y for _, y in smooth_out) > max(y for _, y in calm_out) + 4.0
    assert smooth_out[0][1] == 0.0 and smooth_out[-1][1] == 0.0
    assert all(0.0 <= x <= 460.0 for x, _ in smooth_line)

    phases = (0.0, 1.5, 3.0, 4.5)
    calm_peak = max(
        max(
            y
            for _, y in edge_geometry(
                460, 150, 34, "wave", (1.5, 1.0, ph), LOUD, blend=1.0
            )[0]
        )
        for ph in phases
    )
    pulse_peak = max(
        max(
            y
            for _, y in edge_geometry(
                460, 150, 34, "pulse", (1.5, 1.0, ph), LOUD, blend=1.0
            )[0]
        )
        for ph in phases
    )
    assert pulse_peak > calm_peak + 4.0


def test_bars_bottom_edge_is_monotonic_in_x() -> None:
    out, line = edge_geometry(460, 150, 34, "bars", CALM, LOUD, blend=1.0)
    assert max(y for _, y in out) > 38.0
    xs = [x for x, _ in line]
    assert xs == sorted(xs)
    assert all(0.0 <= x <= 460.0 for x, _ in out)


def test_invalid_dimensions_raise() -> None:
    with pytest.raises(ValueError):
        edge_geometry(460, 20, 34, "bars", CALM, LOUD, blend=1.0)
    with pytest.raises(ValueError):
        edge_geometry(160, 150, 34, "smooth", CALM, LOUD, blend=1.0)


def test_contour_mode_drops_under_music_and_joins_ends() -> None:
    calm_out, _ = edge_geometry(460, 150, 34, "wave", CALM, LOUD, blend=1.0)
    out, line = edge_geometry(460, 150, 34, "contour", CALM, LOUD, blend=1.0)
    assert max(y for _, y in out) > max(y for _, y in calm_out) + 3.0
    assert out[0][1] == 0.0 and out[-1][1] == 0.0
    assert all(0.0 <= x <= 460.0 for x, _ in line)


def test_edge_geometry_scales_music_amplitude() -> None:
    for mode in ("smooth", "contour", "bars"):
        out0, _ = edge_geometry(460, 150, 34, mode, CALM, LOUD, blend=1.0, scale=0.0)
        out1, _ = edge_geometry(460, 150, 34, mode, CALM, LOUD, blend=1.0, scale=1.0)
        out2, _ = edge_geometry(460, 150, 34, mode, CALM, LOUD, blend=1.0, scale=2.0)
        drop0 = max(y for _, y in out0) - 34.0
        drop1 = max(y for _, y in out1) - 34.0
        drop2 = max(y for _, y in out2) - 34.0
        assert drop0 == pytest.approx(0.0, abs=1e-9)
        assert drop2 == pytest.approx(2.0 * drop1, abs=1e-6)

    pulse0, _ = edge_geometry(460, 150, 34, "pulse", CALM, LOUD, blend=1.0, scale=0.0)
    pulse1, _ = edge_geometry(460, 150, 34, "pulse", CALM, LOUD, blend=1.0, scale=1.0)
    pulse2, _ = edge_geometry(460, 150, 34, "pulse", CALM, LOUD, blend=1.0, scale=2.0)
    assert max(y for _, y in pulse0) == pytest.approx(34.0, abs=1e-9)
    assert max(y for _, y in pulse2) - 34.0 == pytest.approx(
        2.0 * (max(y for _, y in pulse1) - 34.0), abs=1e-6
    )
    peak2 = max(
        max(
            y
            for _, y in edge_geometry(
                460, 150, 34, "pulse", (1.5, 1.0, ph), LOUD, blend=1.0, scale=2.0
            )[0]
        )
        for ph in (0.0, 1.5, 3.0, 4.5)
    )
    assert peak2 > 44.0
