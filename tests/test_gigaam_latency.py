from unittest.mock import Mock

import numpy as np
import pytest

from friday import gigaam_latency as probe


def test_pairs_change_order_and_only_add_trailing_silence():
    source = np.ones(16000, np.float32)
    cases = list(probe.cases(source))
    assert len(cases) == 17
    assert [label for label, _, _ in cases[:4]] == ["native", "fixed", "fixed", "native"]
    assert len({a.size for label, a, _ in cases if label == "native"}) == 4
    for label, a, pause in cases:
        assert np.array_equal(a[:source.size], source)
        assert not a[source.size:].any()
        if label != "native":
            assert a.size == 48000
    assert [pause for _, _, pause in cases[-3:]] == [10, 30, 0]


def test_never_cut_input():
    with pytest.raises(ValueError):
        list(probe.cases(np.ones(49000, np.float32)))


def test_summary_excludes_text_and_checks_matches():
    model = Mock()
    model.measure.return_value = ("secret", [1., 2., 3.])
    sleep = Mock()
    rows = probe.run(model, np.ones(8000, np.float32), sleep)
    assert len(rows) == 17
    assert all(row["match"] for row in rows)
    assert "secret" not in str(rows)
    assert [c.args[0] for c in sleep.call_args_list] == [10, 30]
    report = probe.summary(rows)
    assert "secret" not in report and "17/17" in report
    model.measure.return_value = ("", [1., 2., 3.])
    assert not any(r["match"] for r in probe.run(model, np.ones(8000), sleep))


def test_timed_model_uses_same_decode_and_synchronizes():
    from contextlib import nullcontext
    model = probe.TimedModel.__new__(probe.TimedModel)
    model.device = "cuda"
    model.torch = Mock()
    model.torch.inference_mode.return_value = nullcontext()
    model.model = Mock(return_value=("features", "sizes"))
    model._text = Mock(return_value="ok")
    text, times = model.measure(np.ones(123, np.float32))
    model._text.assert_called_once_with("features", "sizes")
    assert text == "ok" and len(times) == 3
    assert model.torch.cuda.synchronize.call_count == 3
