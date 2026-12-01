import pytest

from friday.eye_groove import (
    DEFAULT_EYE_BASS,
    DEFAULT_EYE_MUSIC,
    DEFAULT_EYE_SENSITIVITY,
    EYE_BASS_CHOICES,
    EYE_MUSIC_CHOICES,
    MIN_EYE_HEIGHT_MUL,
    NOD_PX,
    SWAY_PX,
    EyeGroove,
    GroovePose,
    eye_bass_or_default,
    eye_music_or_default,
    sensitivity_or_default,
    sensitivity_scale,
)
from friday.music_spectrum import SpectrumFrame


def _frame(
    bass: float = 0.0, energy: float = 0.0, active: bool = True
) -> SpectrumFrame:
    return SpectrumFrame(
        bands=(energy,) * 10,
        bass=bass,
        energy=energy,
        treble=energy,
        active=active,
    )


def _silent() -> SpectrumFrame:
    return SpectrumFrame((0.0,) * 10, 0.0, 0.0, 0.0, False)


def _step(
    groove: EyeGroove, frame: SpectrumFrame, seconds: float, active: bool = True
) -> None:
    dt = 0.02
    for _ in range(round(seconds / dt)):
        groove.tick(dt, frame, active=active)


def test_eye_music_choices_and_default() -> None:
    assert EYE_MUSIC_CHOICES == ("off", "groove", "nod", "sway", "bounce")
    assert DEFAULT_EYE_MUSIC == "off"
    for choice in EYE_MUSIC_CHOICES:
        assert eye_music_or_default(choice) == choice
    assert eye_music_or_default("nope") == "off"
    assert eye_music_or_default("") == "off"
    assert eye_music_or_default(None) == "off"


def test_eye_bass_choices_and_default() -> None:
    assert EYE_BASS_CHOICES == ("off", "pulse", "wink", "spring", "drop")
    assert DEFAULT_EYE_BASS == "off"
    for choice in EYE_BASS_CHOICES:
        assert eye_bass_or_default(choice) == choice
    assert eye_bass_or_default("nope") == "off"
    assert eye_bass_or_default(None) == "off"


def test_initial_and_off_style_stay_neutral() -> None:
    groove = EyeGroove()
    assert groove.blend == 0.0
    assert groove.pose == GroovePose()
    _step(groove, _frame(bass=0.9, energy=0.9, active=True), 0.8)
    assert groove.blend == 0.0
    assert groove.pose == GroovePose()


def test_groove_sways_horizontally_and_tilts_coherently() -> None:
    groove = EyeGroove("groove")
    poses: list[GroovePose] = []
    frame = _frame(bass=0.6, energy=0.7, active=True)
    for _ in range(90):
        groove.tick(0.02, frame, active=True)
        poses.append(groove.pose)

    dxs = [p.dx for p in poses]
    assert max(dxs) > 1.0
    assert min(dxs) < -1.0
    for p in poses:
        if abs(p.dx) > 0.2:
            assert (p.dx > 0) == (p.angle > 0)


def test_bass_kick_triggers_squash_and_downward_nod() -> None:
    steady = EyeGroove("groove")
    kicked_groove = EyeGroove("groove")
    quiet = SpectrumFrame((0.2,) * 10, bass=0.2, energy=0.25, treble=0.2, active=True)
    _step(steady, quiet, 1.5)
    _step(kicked_groove, quiet, 1.5)

    kick_frame = SpectrumFrame(
        (0.2,) * 10, bass=0.9, energy=0.25, treble=0.2, active=True
    )
    for _ in range(4):
        steady.tick(0.02, quiet, active=True)
        kicked_groove.tick(0.02, kick_frame, active=True)

    assert kicked_groove.pose.w_mul_l > steady.pose.w_mul_l + 0.12
    assert kicked_groove.pose.h_mul_l < steady.pose.h_mul_l - 0.10
    assert kicked_groove.pose.dy > steady.pose.dy + 1.0


def test_flat_quiet_bass_does_not_spike_squash() -> None:
    groove = EyeGroove("groove")
    _step(groove, _frame(bass=0.3, energy=0.3, active=True), 2.5)
    assert groove.pose.w_mul_l == pytest.approx(1.0, abs=0.02)
    assert groove.pose.h_mul_l == pytest.approx(1.0, abs=0.02)


def test_pause_calms_down_smoothly_around_half_a_second() -> None:
    groove = EyeGroove("groove")
    _step(groove, _frame(bass=0.7, energy=0.8, active=True), 0.8)
    assert groove.blend > 0.9

    _step(groove, _silent(), 0.2)
    assert 0.1 < groove.blend < 0.8

    _step(groove, _silent(), 0.35)
    assert groove.blend < 0.08

    _step(groove, _silent(), 0.7)
    assert groove.blend == 0.0
    assert groove.pose == GroovePose()


def test_switching_style_to_off_calms_smoothly() -> None:
    groove = EyeGroove("sway")
    _step(groove, _frame(bass=0.8, energy=0.6, active=True), 0.8)
    assert groove.blend > 0.9

    groove.set_style("off")
    _step(groove, _frame(bass=0.8, energy=0.6, active=True), 0.15)
    assert 0.1 < groove.blend < 0.9
    _step(groove, _frame(bass=0.8, energy=0.6, active=True), 1.0)
    assert groove.blend == 0.0
    assert groove.pose == GroovePose()


def test_inactive_calms_and_reset_zeroes_immediately() -> None:
    groove = EyeGroove("groove")
    _step(groove, _frame(bass=0.8, energy=0.8, active=True), 0.8)
    assert groove.blend > 0.9

    _step(groove, _frame(bass=0.8, energy=0.8, active=True), 1.3, active=False)
    assert groove.blend == 0.0
    assert groove.pose == GroovePose()

    _step(groove, _frame(bass=0.8, energy=0.8, active=True), 0.8)
    groove.reset()
    assert groove.style == "groove"
    assert groove.blend == 0.0
    assert groove.pose == GroovePose()


def test_non_positive_dt_and_out_of_range_values_stay_safe() -> None:
    groove = EyeGroove("groove")
    groove.tick(0.0, _frame(bass=5.0, energy=5.0, active=True))
    groove.tick(-0.1, _frame(bass=5.0, energy=5.0, active=True))
    assert groove.pose == GroovePose()

    _step(groove, _frame(bass=5.0, energy=5.0, active=True), 0.6)
    p = groove.pose
    assert -5.0 <= p.dx <= 5.0
    assert -4.0 <= p.dy <= 4.0
    assert -14.0 <= p.angle <= 14.0
    assert 0.5 <= p.w_mul_l <= 1.6
    assert 0.5 <= p.h_mul_l <= 1.4
    assert 0.0 <= p.flash <= 1.0


def test_nod_style_drops_down_on_beat_without_sway_or_tilt() -> None:
    groove = EyeGroove("nod")
    _step(groove, _frame(bass=0.1, energy=0.2, active=True), 0.8)
    groove.tick(0.02, _frame(bass=0.8, energy=0.4, active=True), active=True)
    p = groove.pose
    assert p.dx == 0.0
    assert p.angle == 0.0
    assert 1.5 < p.dy <= NOD_PX + 1e-9
    assert p.w_mul_l == 1.0 and p.h_mul_l == 1.0


def test_sway_style_steps_side_to_side_on_beats_without_vertical_drop() -> None:
    groove = EyeGroove("sway")
    quiet = _frame(bass=0.1, energy=0.2, active=True)
    kick = _frame(bass=0.8, energy=0.4, active=True)
    _step(groove, quiet, 0.8)
    groove.tick(0.02, kick, active=True)
    _step(groove, quiet, 0.25)
    first_x = groove.pose.dx
    assert groove.pose.dy == 0.0 and groove.pose.angle == 0.0

    groove.tick(0.02, kick, active=True)
    _step(groove, quiet, 0.25)
    second_x = groove.pose.dx
    assert abs(first_x) <= SWAY_PX + 1e-9
    assert first_x * second_x < 0.0


def test_bounce_style_drops_and_squashes_symmetrically_on_beat() -> None:
    groove = EyeGroove("bounce")
    _step(groove, _frame(bass=0.1, energy=0.2, active=True), 0.8)
    groove.tick(0.02, _frame(bass=0.8, energy=0.4, active=True), active=True)
    p = groove.pose
    assert p.dx == 0.0 and p.angle == 0.0
    assert p.dy > 1.5
    assert p.w_mul_l == p.w_mul_r > 1.05
    assert p.h_mul_l == p.h_mul_r < 0.9


def test_try_a_style_combines_cleanly_with_bass_effect() -> None:
    groove = EyeGroove("sway", "wink")
    quiet = _frame(bass=0.1, energy=0.2, active=True)
    kick = _frame(bass=0.85, energy=0.5, active=True)
    _step(groove, quiet, 0.8)
    diffs: list[float] = []
    for _ in range(4):
        groove.tick(0.02, kick, active=True)
        _step(groove, quiet, 0.3)
        diffs.append(abs(groove.pose.h_mul_l - groove.pose.h_mul_r))
    assert max(diffs) > 0.1


def test_pulse_mode_expands_both_axes_and_flashes_on_kick() -> None:
    groove = EyeGroove("groove", "pulse")
    quiet = SpectrumFrame((0.2,) * 10, bass=0.2, energy=0.25, treble=0.2, active=True)
    _step(groove, quiet, 1.5)
    kick = SpectrumFrame((0.3,) * 10, bass=0.95, energy=0.35, treble=0.2, active=True)
    for _ in range(4):
        groove.tick(0.02, kick, active=True)
    p = groove.pose
    assert p.w_mul_l > 1.2 and p.h_mul_l > 1.1
    assert p.flash > 0.2


def test_wink_mode_creates_asymmetric_left_right_height() -> None:
    groove = EyeGroove("groove", "wink")
    diffs: list[float] = []
    frame = _frame(bass=0.75, energy=0.6, active=True)
    for _ in range(100):
        groove.tick(0.02, frame, active=True)
        p = groove.pose
        diffs.append(abs(p.h_mul_l - p.h_mul_r))
    assert max(diffs) > 0.15


def test_spring_mode_rebounds_above_baseline_after_kick() -> None:
    steady = EyeGroove("groove", "spring")
    bounced = EyeGroove("groove", "spring")
    quiet = SpectrumFrame((0.2,) * 10, bass=0.2, energy=0.2, treble=0.2, active=True)
    _step(steady, quiet, 1.5)
    _step(bounced, quiet, 1.5)
    kick = SpectrumFrame((0.2,) * 10, bass=0.95, energy=0.2, treble=0.2, active=True)
    for _ in range(4):
        steady.tick(0.02, quiet, active=True)
        bounced.tick(0.02, kick, active=True)
    deltas = []
    for _ in range(25):
        steady.tick(0.02, quiet, active=True)
        bounced.tick(0.02, quiet, active=True)
        deltas.append(bounced.pose.dy - steady.pose.dy)
    assert max(deltas) > 0.5
    assert min(deltas) < -0.2


def test_drop_mode_widens_and_squints_on_heavy_bass() -> None:
    groove = EyeGroove("groove", "drop")
    heavy = SpectrumFrame((0.8,) * 10, bass=0.85, energy=0.7, treble=0.4, active=True)
    _step(groove, heavy, 1.8)
    p = groove.pose
    assert p.w_mul_l > 1.15
    assert p.h_mul_l < 0.8


def test_sensitivity_scale_and_defaults() -> None:
    assert DEFAULT_EYE_SENSITIVITY == 50
    assert sensitivity_scale(0) == 0.0
    assert sensitivity_scale(50) == 1.0
    assert sensitivity_scale(100) == 2.0
    assert sensitivity_or_default(None) == 50
    assert sensitivity_or_default(True) == 50
    assert sensitivity_or_default(101) == 50
    assert sensitivity_or_default(-1) == 50
    assert sensitivity_or_default(75.4) == 75


def test_sensitivity_zero_silences_pose_and_100_doubles_motion() -> None:
    zero = EyeGroove("groove", "pulse", sensitivity=0)
    mid = EyeGroove("groove", "pulse", sensitivity=50)
    high = EyeGroove("groove", "pulse", sensitivity=100)
    quiet = SpectrumFrame((0.2,) * 10, bass=0.2, energy=0.3, treble=0.2, active=True)
    kick = SpectrumFrame((0.8,) * 10, bass=0.9, energy=0.7, treble=0.5, active=True)
    for g in (zero, mid, high):
        _step(g, quiet, 1.0)
        for _ in range(4):
            g.tick(0.02, kick, active=True)

    assert zero.pose == GroovePose()
    pm, ph = mid.pose, high.pose
    assert ph.dx == pytest.approx(pm.dx * 2.0)
    assert ph.dy == pytest.approx(pm.dy * 2.0)
    assert ph.angle == pytest.approx(pm.angle * 2.0)
    assert ph.w_mul_l - 1.0 == pytest.approx((pm.w_mul_l - 1.0) * 2.0)
    assert ph.flash == pytest.approx(min(1.0, pm.flash * 2.0))


def test_sensitivity_100_clamps_minimum_eye_height() -> None:
    groove = EyeGroove("groove", "drop", sensitivity=100)
    heavy = SpectrumFrame((0.9,) * 10, bass=0.95, energy=0.8, treble=0.5, active=True)
    _step(groove, heavy, 1.8)
    assert groove.pose.h_mul_l >= MIN_EYE_HEIGHT_MUL
    assert groove.pose.h_mul_r >= MIN_EYE_HEIGHT_MUL
    groove.set_sensitivity("bad")
    assert groove.sensitivity == 50
