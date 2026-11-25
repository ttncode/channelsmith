import pytest
from channel_profile import read_front_matter
from speech import (
    listen_report,
    normalise_words,
    whisperx_words,
    word_error_rate,
    write_wps_measured,
)

SCRIPT = {
    "format": "short",
    "beats": [
        {"index": 1, "voiceover": "Trees talk through their roots."},
        {"index": 2, "voiceover": "Fungi carry the message."},
    ],
}


def result(words):
    return {"segments": [{"text": "", "words": words}], "word_segments": words}


def test_normalise_words():
    assert normalise_words("Trees, talk!  It's 42.") == ["trees", "talk", "it's", "42"]


def test_word_error_rate():
    reference = [f"w{n}" for n in range(20)]
    hypothesis = [*reference[:5], "wrong", *reference[6:]]

    assert word_error_rate(reference, hypothesis) == pytest.approx(0.05)


def test_empty_reference_rejected():
    with pytest.raises(ValueError, match="reference"):
        word_error_rate([], ["x"])


def test_whisperx_words_keep_untimed():
    words = whisperx_words(result([{"word": "1969"}, {"word": "NASA", "start": 1.0, "end": 1.4}]))

    assert words == [{"word": "1969"}, {"word": "NASA", "start": 1.0, "end": 1.4}]


def test_listen_report():
    spoken = [
        {"word": "Trees", "start": 0.0, "end": 0.3},
        {"word": "talk", "start": 0.3, "end": 0.6},
        {"word": "through", "start": 0.6, "end": 0.9},
        {"word": "their", "start": 0.9, "end": 1.1},
        {"word": "roots.", "start": 1.1, "end": 1.5},
        {"word": "Fun", "start": 2.7, "end": 3.0},
        {"word": "guy", "start": 3.0, "end": 3.2},
        {"word": "carry"},
        {"word": "the", "start": 3.4, "end": 3.5},
        {"word": "message.", "start": 3.5, "end": 4.0},
    ]

    report = listen_report(SCRIPT, result(spoken))

    assert report["wer"] == pytest.approx(2 / 9)
    assert report["flagged_beats"] == [{"index": 2, "wer": pytest.approx(0.5)}]
    assert report["longest_pause_s"] == pytest.approx(1.2)
    assert report["words_per_second"] == pytest.approx(9 / 4.0)


def test_write_wps_measured_adds_voice(tmp_path):
    channel_md = tmp_path / "channel.md"
    channel_md.write_text(
        "---\nid: youtube-acme\nlanguage: en\n---\n\nNotes stay.\n", encoding="utf-8"
    )

    write_wps_measured(channel_md, 2.73)

    assert read_front_matter(channel_md) == {
        "id": "youtube-acme",
        "language": "en",
        "voice": {"wps_measured": 2.73},
    }
    assert channel_md.read_text(encoding="utf-8").endswith("\nNotes stay.\n")


def test_write_wps_measured_keeps_other_voice_fields(tmp_path):
    channel_md = tmp_path / "channel.md"
    channel_md.write_text("---\nvoice:\n  tts: chatterbox\n---\n", encoding="utf-8")

    write_wps_measured(channel_md, 3.1)

    assert read_front_matter(channel_md)["voice"] == {"tts": "chatterbox", "wps_measured": 3.1}


def test_write_wps_keeps_comments_and_null_voice(tmp_path):
    channel_md = tmp_path / "channel.md"
    channel_md.write_text("---\nid: x  # keep me\nvoice:\n---\nbody\n", encoding="utf-8")

    write_wps_measured(channel_md, 2.5)

    text = channel_md.read_text(encoding="utf-8")
    assert "# keep me" in text
    assert read_front_matter(channel_md)["voice"] == {"wps_measured": 2.5}


def test_write_wps_replaces_existing_value(tmp_path):
    channel_md = tmp_path / "channel.md"
    channel_md.write_text(
        "---\nvoice:\n  tts: chatterbox  # engine\n  wps_measured: null\n---\n", encoding="utf-8"
    )

    write_wps_measured(channel_md, 3.0)

    assert read_front_matter(channel_md)["voice"] == {"tts": "chatterbox", "wps_measured": 3.0}
    assert "# engine" in channel_md.read_text(encoding="utf-8")


def test_listen_with_zero_span_has_no_rate():
    spoken = [
        {"word": "Trees", "start": 1.0, "end": 1.0},
        {"word": "talk", "start": 1.0, "end": 1.0},
    ]

    assert (
        listen_report({"beats": [{"index": 1, "voiceover": "Trees talk"}]}, result(spoken))[
            "words_per_second"
        ]
        is None
    )
