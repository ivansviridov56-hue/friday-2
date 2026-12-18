import io
import logging
import struct
import threading
import wave

import numpy as np
import pytest

from friday.text_reveal import locate_chunk
from friday.tts import speak_text
from friday.tts_silero import SileroError, SileroVoice, samples_to_wav


class FakeAudio:
    def __init__(self, samples):
        self._samples = samples

    def tolist(self):
        return list(self._samples)


class FakeModel:
    def __init__(self, samples=(0.0, 0.5, -0.5, 1.0), fail=False):
        self.samples = samples
        self.fail = fail
        self.calls = []

    def apply_tts(self, text, speaker, sample_rate):
        self.calls.append((text, speaker, sample_rate))
        if self.fail:
            raise RuntimeError("boom")
        return FakeAudio(self.samples)


def read_wav(data: bytes):
    with wave.open(io.BytesIO(data), "rb") as wav:
        frames = wav.readframes(wav.getnframes())
        return (
            wav.getnchannels(),
            wav.getsampwidth(),
            wav.getframerate(),
            struct.unpack(f"<{wav.getnframes()}h", frames),
        )


def test_samples_to_wav_is_mono_16bit_with_given_rate():
    channels, width, rate, values = read_wav(
        samples_to_wav([0.0, 0.5, -0.5, 1.0], 24000)
    )
    assert (channels, width, rate) == (1, 2, 24000)
    assert values == (0, 16383, -16383, 32767)


def test_samples_to_wav_clips_out_of_range_values():
    *_, values = read_wav(samples_to_wav([2.0, -2.0], 24000))
    assert values == (32767, -32767)


def test_model_is_not_loaded_on_creation():
    loads = []
    SileroVoice(loader=lambda: loads.append(1) or FakeModel())
    assert loads == []


def test_model_is_loaded_once_for_many_phrases():
    loads = []

    def loader():
        loads.append(1)
        return FakeModel()

    voice = SileroVoice(loader=loader)
    voice.synthesize("Привет.")
    voice.synthesize("Пока.")
    assert len(loads) == 1


def test_warm_up_loads_the_model():
    loads = []
    voice = SileroVoice(loader=lambda: loads.append(1) or FakeModel())
    voice.warm_up()
    assert len(loads) == 1


def test_synthesize_passes_text_speaker_and_rate_to_the_model():
    model = FakeModel()
    voice = SileroVoice(speaker="kseniya", sample_rate=24000, loader=lambda: model)
    data = voice.synthesize("Привет.")
    assert model.calls == [("Привет.", "kseniya", 24000)]
    assert read_wav(data)[2] == 24000


def test_default_voice_is_kseniya():
    model = FakeModel()
    SileroVoice(loader=lambda: model).synthesize("Привет.")
    assert model.calls[0][1] == "kseniya"


def test_empty_text_is_an_error():
    voice = SileroVoice(loader=lambda: FakeModel())
    with pytest.raises(SileroError):
        voice.synthesize("   ")


def test_loader_failure_is_an_error_and_is_retried_next_time():
    attempts = []

    def loader():
        attempts.append(1)
        if len(attempts) == 1:
            raise OSError("no network")
        return FakeModel()

    voice = SileroVoice(loader=loader)
    with pytest.raises(SileroError):
        voice.synthesize("Привет.")
    voice.synthesize("Привет.")
    assert len(attempts) == 2


def test_model_failure_is_an_error():
    voice = SileroVoice(loader=lambda: FakeModel(fail=True))
    with pytest.raises(SileroError):
        voice.synthesize("Привет.")


def test_phrase_during_loading_waits_and_loads_only_once():
    loads = []
    loading = threading.Event()
    release = threading.Event()

    def loader():
        loads.append(1)
        loading.set()
        release.wait(5)
        return FakeModel()

    voice = SileroVoice(loader=loader)
    result = []
    warm = threading.Thread(target=voice.warm_up)
    speak = threading.Thread(target=lambda: result.append(voice.synthesize("Hello.")))
    try:
        warm.start()
        assert loading.wait(5)
        speak.start()
        speak.join(0.2)
        assert speak.is_alive()
        assert result == []
    finally:
        release.set()
    warm.join(5)
    speak.join(5)
    assert not warm.is_alive()
    assert not speak.is_alive()
    assert len(loads) == 1
    assert result[0].startswith(b"RIFF")


def test_latin_words_reach_the_model_in_cyrillic():
    model = FakeModel()
    voice = SileroVoice(loader=lambda: model)
    voice.synthesize("Включи Python")
    assert model.calls[0][0] == "Включи Пайтон"


def test_russian_text_reaches_the_model_unchanged():
    model = FakeModel()
    voice = SileroVoice(loader=lambda: model)
    voice.synthesize("Привет, как дела?")
    assert model.calls[0][0] == "Привет, как дела?"


def test_numbers_and_units_reach_the_model_as_russian_words():
    model = FakeModel()
    voice = SileroVoice(loader=lambda: model)
    voice.synthesize("В Мозыре -6, ветер 7 м/с, 23%.")
    assert model.calls[0][0] == (
        "В Мозыре минус шесть, ветер семь метров в секунду, двадцать три процента."
    )


def test_units_before_translit_never_mangle_celsius():
    model = FakeModel()
    voice = SileroVoice(loader=lambda: model)
    voice.synthesize("Температура 25 °C, Python 3.12")
    assert model.calls[0][0] == "Температура двадцать пять градусов Цельсия, Пайтон три точка двенадцать"


def test_normalization_failure_falls_back_to_raw_text_without_logging_phrase(monkeypatch, caplog):
    import friday.tts_numbers as tn

    def broken(_text: str) -> str:
        raise ValueError("unexpected regex failure")

    monkeypatch.setattr(tn, "normalize_for_speech", broken)
    model = FakeModel()
    voice = SileroVoice(loader=lambda: model)
    secret_phrase = "Секретный факт 42"
    with caplog.at_level(logging.WARNING):
        wav = voice.synthesize(secret_phrase)
    assert wav.startswith(b"RIFF")
    assert model.calls[0][0] == secret_phrase
    assert "speech normalization failed" in caplog.text
    assert secret_phrase not in caplog.text


def test_display_chunks_and_text_reveal_stay_unchanged_with_numbers():
    display_text = "В 14:00 будет 25 °C. Python 3.12 готов."
    model = FakeModel()
    voice = SileroVoice(loader=lambda: model)
    revealed: list[str] = []

    spoken_count = speak_text(
        display_text,
        play=lambda _wav: None,
        engine=voice.synthesize,
        on_chunk=lambda chunk, _dur: revealed.append(chunk),
    )

    assert spoken_count == 2
    assert revealed == ["В 14:00 будет 25 °C.", "Python 3.12 готов."]
    pos = 0
    for chunk in revealed:
        span = locate_chunk(display_text, chunk, pos)
        assert span is not None
        pos = span[1]
    assert model.calls[0][0] == "В четырнадцать ноль-ноль будет двадцать пять градусов Цельсия."
    assert model.calls[1][0] == "Пайтон три точка двенадцать готов."


def test_markdown_and_ampersand_are_cleaned_for_silero():
    model = FakeModel()
    voice = SileroVoice(loader=lambda: model)
    voice.synthesize("Проверь **Edge** & `Excel`, _Friday_!")
    assert model.calls[0][0] == "Проверь Эдж и Эксель, Фрайдэй!"
    voice.synthesize("3 * 4 = 12")
    assert model.calls[1][0] == "три умножить на четыре равно двенадцать"


def test_silero_reads_cpu_tensor_without_building_python_lists():
    class Audio:
        def detach(self):
            return self

        def numpy(self):
            return np.array([0.5, -0.5], dtype=np.float32)

    class Model:
        def apply_tts(self, **kwargs):
            return Audio()

    wav = SileroVoice(loader=Model).synthesize("Привет.")
    assert read_wav(wav) == (1, 2, 48000, (16383, -16383))


def test_wav_matches_scalar_rounding_across_blocks_without_mutating_input():
    samples = np.random.default_rng(42).uniform(-1.1, 1.1, 100003).astype(np.float32)[::2]
    samples[:3] = [np.nan, np.inf, -np.inf]
    samples.flags.writeable = False
    expected = tuple(int(max(-1.0, min(1.0, float(x))) * 32767) for x in samples)
    assert read_wav(samples_to_wav(samples, 48000))[3] == expected


def test_wav_accepts_empty_and_single_pass_iterators():
    assert read_wav(samples_to_wav(iter(()), 24000)) == (1, 2, 24000, ())
    assert read_wav(samples_to_wav(iter([1.0, -1.0]), 24000))[3] == (32767, -32767)
