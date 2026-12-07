import logging
from pathlib import Path

from friday.perf_probe import PerfProbe, perf_enabled

UI = Path(__file__).resolve().parent.parent / "friday" / "ui"
PROBE_JS = (UI / "perf_probe.js").read_text(encoding="utf-8")
INDEX = (UI / "index.html").read_text(encoding="utf-8")


def test_probe_is_off_by_default():
    assert perf_enabled({}) is False
    assert perf_enabled({"FRIDAY_PERF": "0"}) is False
    assert perf_enabled({"FRIDAY_PERF": "1"}) is True


def test_probe_script_is_not_part_of_the_page():
    assert "perf_probe" not in INDEX


def test_probe_script_measures_what_we_need_and_never_reads_track_text():
    for needle in ("longtask", "long-animation-frame", "frame-gap", "pointerenter", "click", "transitionstart", "styleAndLayoutStart", "scripts="):
        assert needle in PROBE_JS
    assert "textContent" not in PROBE_JS
    assert "innerHTML" not in PROBE_JS


def test_install_runs_the_probe_script_once_per_call():
    scripts = []
    probe = PerfProbe(lambda js: scripts.append(js))
    probe.install()
    assert scripts == [PROBE_JS]


def test_poll_logs_each_line_with_prefix(caplog):
    probe = PerfProbe(lambda js: "120ms EVENT hover-in\n480ms longtask 95ms")
    with caplog.at_level(logging.INFO, logger="friday.perf_probe"):
        probe.poll_once()
    assert "perf: 120ms EVENT hover-in" in caplog.text
    assert "perf: 480ms longtask 95ms" in caplog.text


def test_poll_ignores_empty_none_and_errors(caplog):
    for result in ("", None):
        PerfProbe(lambda js, r=result: r).poll_once()

    def boom(js):
        raise RuntimeError("page is gone")

    PerfProbe(boom).poll_once()
    assert "perf:" not in caplog.text
