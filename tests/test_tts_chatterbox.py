import wave
from array import array

from tts_chatterbox import write_wav


def test_write_wav_is_mono_16_bit_at_the_rate(tmp_path):
    path = tmp_path / "beat.wav"

    write_wav(path, [0.0, 0.5, -0.5], 24000)

    with wave.open(str(path)) as audio:
        assert audio.getnchannels() == 1
        assert audio.getsampwidth() == 2
        assert audio.getframerate() == 24000
        assert audio.getnframes() == 3


def test_write_wav_clamps_out_of_range_samples(tmp_path):
    path = tmp_path / "beat.wav"

    write_wav(path, [1.5, -2.0], 24000)

    with wave.open(str(path)) as audio:
        samples = array("h", audio.readframes(audio.getnframes()))
    assert list(samples) == [32767, -32767]
