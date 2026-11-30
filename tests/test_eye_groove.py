import pytest

from friday.eye_groove import (
    DEFAULT_EYE_MUSIC,
    EYE_MUSIC_CHOICES,
    EyeGroove,
    GroovePose,
    eye_music_or_default,
    DEFAULT_EYE_BASS,
    EYE_BASS_CHOICES,
    eye_bass_or_default,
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
    assert EYE_MUSIC_CHOICES == ("off", "on")
    assert DEFAULT_EYE_MUSIC == "off"
    assert eye_music_or_default("on") == "on"
    assert eye_music_or_default("off") == "off"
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


def test_initial_pose_is_neutral() -> None:
    groove = EyeGroove()
    assert groove.blend == 0.0
    assert groove.pose == GroovePose()


def test_music_sways_horizontally_and_tilts_coherently() -> None:
    groove = EyeGroove()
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
    steady = EyeGroove()
    kicked_groove = EyeGroove()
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
    groove = EyeGroove()
    _step(groove, _frame(bass=0.3, energy=0.3, active=True), 2.5)
    assert groove.pose.w_mul_l == pytest.approx(1.0, abs=0.02)
    assert groove.pose.h_mul_l == pytest.approx(1.0, abs=0.02)


def test_pause_calms_down_smoothly_around_half_a_second() -> None:
    groove = EyeGroove()
    _step(groove, _frame(bass=0.7, energy=0.8, active=True), 0.8)
    assert groove.blend > 0.9

    _step(groove, _silent(), 0.2)
    assert 0.1 < groove.blend < 0.8

    _step(groove, _silent(), 0.35)
    assert groove.blend < 0.08

    _step(groove, _silent(), 0.7)
    assert groove.blend == 0.0
    assert groove.pose == GroovePose()


def test_inactive_calms_and_reset_zeroes_immediately() -> None:
    groove = EyeGroove()
    _step(groove, _frame(bass=0.8, energy=0.8, active=True), 0.8)
    assert groove.blend > 0.9

    _step(groove, _frame(bass=0.8, energy=0.8, active=True), 1.3, active=False)
    assert groove.blend == 0.0
    assert groove.pose == GroovePose()

    _step(groove, _frame(bass=0.8, energy=0.8, active=True), 0.8)
    groove.reset()
    assert groove.blend == 0.0
    assert groove.pose == GroovePose()


def test_non_positive_dt_and_out_of_range_values_stay_safe() -> None:
    groove = EyeGroove()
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


def test_pulse_mode_expands_both_axes_and_flashes_on_kick() -> None:
    groove = EyeGroove("pulse")
    quiet = SpectrumFrame((0.2,) * 10, bass=0.2, energy=0.25, treble=0.2, active=True)
    _step(groove, quiet, 1.5)
    kick = SpectrumFrame((0.3,) * 10, bass=0.95, energy=0.35, treble=0.2, active=True)
    for _ in range(4):
        groove.tick(0.02, kick, active=True)
    p = groove.pose
    assert p.w_mul_l > 1.2 and p.h_mul_l > 1.1
    assert p.flash > 0.2


def test_wink_mode_creates_asymmetric_left_right_height() -> None:
    groove = EyeGroove("wink")
    diffs: list[float] = []
    frame = _frame(bass=0.75, energy=0.6, active=True)
    for _ in range(100):
        groove.tick(0.02, frame, active=True)
        p = groove.pose
        diffs.append(abs(p.h_mul_l - p.h_mul_r))
    assert max(diffs) > 0.15


def test_spring_mode_rebounds_above_baseline_after_kick() -> None:
    steady = EyeGroove("spring")
    bounced = EyeGroove("spring")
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
    groove = EyeGroove("drop")
    heavy = SpectrumFrame((0.8,) * 10, bass=0.85, energy=0.7, treble=0.4, active=True)
    _step(groove, heavy, 1.8)
    p = groove.pose
    assert p.w_mul_l > 1.15
    assert p.h_mul_l < 0.8
