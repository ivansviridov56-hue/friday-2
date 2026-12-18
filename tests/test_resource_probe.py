"""Resource estimates use stable process identities and scoped GPU counters."""
import subprocess
import sys
import time

import pytest

from friday.resource_probe import groups, measure, report, snapshots


def proc(pid, role, parent=0, cpu=0, born=1, ram=10):
    return dict(pid=pid, role=role, parent=parent, cpu=cpu, born=born, ram=ram * 2**20)


def sample(t, *rows, gpu=None):
    return dict(t=t, rows=list(rows), gpu=gpu or [])


def test_selects_venv_children_and_only_fridays_webview():
    rows = [proc(1, "app"), proc(2, "app", 1), proc(3, "island", 2),
            proc(4, "web", 2), proc(5, "web", 4), proc(6, "web", 90),
            proc(7, "island", 80), proc(8, "web", 5, born=0)]
    assert groups(rows) == {1: "app", 2: "app", 3: "island", 4: "web", 5: "web"}


def test_missing_or_unrelated_launchers_do_not_get_mixed():
    with pytest.raises(ValueError):
        groups([proc(7, "island")])
    with pytest.raises(ValueError):
        groups([proc(7, "app"), proc(8, "app")])


def test_cpu_is_machine_share_and_gpu_is_busiest_combined_engine():
    before = sample(10, proc(1, "app"), proc(2, "island", 1))
    after = sample(12, proc(1, "app", cpu=1), proc(2, "island", 1, cpu=0.5),
                   gpu=[[1, "a", 19], [1, "b", 30], [2, "a", 15], [3, "a", 90]])
    result = measure(before, after, 4)
    assert result["app"] == (12.5, 10, 30)
    assert result["island"] == (6.25, 10, 15)
    assert result["total"] == (18.75, 20, 34)
    assert "web" not in result


def test_new_webview_pid_is_not_charged_for_previous_process_cpu():
    before = sample(1, proc(1, "app"), proc(2, "web", 1, cpu=2))
    after = sample(2, proc(1, "app"), proc(2, "web", 1, cpu=10, born=2))
    result = measure(before, after, 8)
    assert result["web"] == (None, 10, None)
    assert result["total"][0] is None
    assert "н/д" in report([result])


def test_gpu_zero_and_missing_data_are_distinct():
    before = sample(1, proc(1, "app"))
    after = sample(2, proc(1, "app"), gpu=[[1, "gpu0", 0]])
    assert measure(before, after, 4)["total"][2] == 0
    assert measure(before, sample(3, proc(1, "app")), 4)["total"][2] is None


def test_restart_is_rejected():
    with pytest.raises(ValueError):
        measure(sample(1, proc(1, "app")), sample(2, proc(1, "app", born=2)), 4)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows CIM integration")
def test_windows_sampler_detects_a_desktop_launch_without_leaking_arguments(tmp_path):
    folder = tmp_path / "friday"
    folder.mkdir()
    script = folder / "launch.py"
    script.write_text("import time; time.sleep(60)", encoding="utf-8")
    child = subprocess.Popen([sys.executable, str(script), "private-marker"])
    try:
        time.sleep(0.25)
        frames = snapshots(1)
        assert len(frames) == 2
        assert "private-marker" not in str(frames)
        # A developer may already be running the real desktop assistant.
        for frame in frames:
            frame["rows"] = [p for p in frame["rows"] if p["pid"] == child.pid]
        assert child.pid in groups(frames[0]["rows"])
        assert measure(*frames, 1)["app"][1] > 0
    finally:
        child.terminate()
        child.wait(timeout=5)


def test_interactive_report_keeps_only_aggregates(tmp_path, monkeypatch):
    from friday import resource_probe as probe

    frames = [sample(t, proc(973452, "app", cpu=t), gpu=[[973452, "secret-engine", 13]])
              for t in (0, 1, 2)]
    monkeypatch.setattr(probe, "ROOT", tmp_path)
    monkeypatch.setattr(probe, "snapshots", lambda count: frames)
    monkeypatch.setattr("builtins.input", lambda prompt: "")
    monkeypatch.setattr(sys, "argv", ["resource_probe", "--samples", "2"])
    with monkeypatch.context() as patch:
        patch.setattr(sys, "platform", "win32")
        assert probe.main() == 0
    files = list((tmp_path / "data" / "probes").glob("resources_*.txt"))
    assert len(files) == 1
    text = files[0].read_text(encoding="utf-8")
    assert all(title in text for title, _ in probe.STEPS)
    assert "secret-engine" not in text and "973452" not in text
    assert text.count("GPU % 13.00/13.00") == 8


def test_steps_distinguish_main_window_from_island_player():
    from friday.resource_probe import STEPS

    idle, music, player, voice = (instruction.lower() for _, instruction in STEPS)
    assert "главное окно" in idle and "все четыре" in idle
    assert "остров" in music
    assert "панель плеера на острове" in player and "не разворачивай" in player
    assert "закрой панель" in voice
