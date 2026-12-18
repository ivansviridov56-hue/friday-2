"""Weather and speech should keep only one Russian dictionary in memory."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import Mock

import pytest

from friday import tts_numbers_ru, weather_morph


def test_speech_and_weather_share_the_real_analyzer():
    assert tts_numbers_ru._morph() is weather_morph._morph()


def test_simultaneous_first_use_loads_once(monkeypatch):
    import pymorphy3
    from friday import russian_morph

    monkeypatch.setattr(russian_morph, "_analyzer", None)
    factory = Mock()
    monkeypatch.setattr(pymorphy3, "MorphAnalyzer", factory)
    start = Barrier(2)

    def load(module):
        start.wait(timeout=5)
        return module._morph()

    with ThreadPoolExecutor(max_workers=2) as pool:
        speech, weather = pool.map(load, (tts_numbers_ru, weather_morph))
    assert speech is weather is factory.return_value
    factory.assert_called_once_with(lang="ru")


def test_failed_load_can_be_retried_by_other_consumer(monkeypatch):
    import pymorphy3
    from friday import russian_morph

    monkeypatch.setattr(russian_morph, "_analyzer", None)
    analyzer = object()
    factory = Mock(side_effect=[OSError, analyzer])
    monkeypatch.setattr(pymorphy3, "MorphAnalyzer", factory)
    with pytest.raises(OSError):
        weather_morph._morph()
    assert tts_numbers_ru._morph() is analyzer
    assert weather_morph._morph() is analyzer
    assert factory.call_count == 2
