import shutil
import subprocess

import pytest
from measure_render import (
    confirm_gaps,
    measure_loudness,
    measure_render,
    measure_silences,
    parse_ebur128_summary,
    parse_silencedetect,
    speech_gaps,
)

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")

SUMMARY = """[Parsed_ebur128_0 @ 0x1] t: 2.9  M: -18.1 S:-18.0 I: -18.0 LUFS
[Parsed_ebur128_0 @ 0x1] Summary:

  Integrated loudness:
    I:         -14.2 LUFS
    Threshold: -24.4 LUFS

  Loudness range:
    LRA:         0.0 LU

  True peak:
    Peak:       -1.8 dBFS
"""

PROBE = {
    "format": {"duration": "20.0"},
    "streams": [{"codec_type": "audio"}, {"codec_type": "video", "width": 1080, "height": 1920}],
}
WORDS = [
    {"word": "Trees", "start": 0.2, "end": 0.5},
    {"word": "talk.", "start": 0.6, "end": 1.0},
    {"word": "1969"},
    {"word": "Really", "start": 2.0, "end": 2.4},
    {"word": "now.", "start": 2.5, "end": 19.4},
]


def test_parse_summary_only():
    assert parse_ebur128_summary(SUMMARY) == {"integrated_lufs": -14.2, "true_peak_dbtp": -1.8}


def test_parse_silence_is_none():
    silent = "Summary:\n  Integrated loudness:\n    I:         -inf LUFS\n  True peak:\n    Peak:       -inf dBFS\n"

    assert parse_ebur128_summary(silent) == {"integrated_lufs": None, "true_peak_dbtp": None}


def test_speech_gaps_between_timed_words():
    words = [{"word": "a", "start": 0.0, "end": 1.0}, {"word": "b", "start": 2.0, "end": 2.4}]

    assert speech_gaps(words, min_gap=0.5) == [{"start": 1.0, "end": 2.0, "seconds": 1.0}]


def test_measure_render_fields():
    check = {"ok": False, "lint": {"errorCount": 1, "findings": []}, "audio": {"errorCount": 0}}
    events = {
        "ok": True,
        "events": [{"type": "cut", "t": 1}, {"type": "appear", "t": 3}, {"type": "hold", "t": 4}],
        "holds": {"longest_s": 6.5},
    }
    script = {"beats": [{"index": 1, "voiceover": "Trees talk. 1969 really now."}]}

    measure = measure_render(
        probe=PROBE,
        words=WORDS,
        loudness={"integrated_lufs": -14.2, "true_peak_dbtp": -1.8},
        check=check,
        events=events,
        script=script,
        captions=["Trees talk", "1969 really now"],
    )

    assert measure["duration_s"] == 20.0
    assert (measure["width"], measure["height"]) == (1080, 1920)
    assert measure["first_word_s"] == 0.2
    assert measure["tail_s"] == pytest.approx(0.6)
    assert measure["wer"] == 0.0
    assert measure["words_per_minute"] == pytest.approx(5 / (20 / 60))
    assert measure["check_errors"] == 1
    assert measure["visual_events_per_10s"] == pytest.approx(1.0)
    assert measure["longest_static_s"] == 6.5
    assert measure["caption_words_per_line"] == pytest.approx(2.5)


def test_measure_render_without_speech():
    measure = measure_render(
        probe=PROBE, words=[], loudness={}, check=None, events=None, script=None, captions=None
    )

    assert measure["first_word_s"] is None
    assert measure["tail_s"] is None
    assert measure["check_errors"] is None


@needs_ffmpeg
def test_measure_loudness_real_ffmpeg(tmp_path):
    tone = tmp_path / "tone.wav"
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=3",
            str(tone),
        ],
        check=True,
        capture_output=True,
    )

    loudness = measure_loudness(tone)

    assert -30 < loudness["integrated_lufs"] < 0
    assert loudness["true_peak_dbtp"] < 0


def test_untimed_word_bridges_the_gap():
    words = [
        {"word": "In", "start": 0.0, "end": 0.2},
        {"word": "1969"},
        {"word": "NASA", "start": 1.5, "end": 1.9},
    ]

    assert speech_gaps(words, min_gap=0.5) == []


def test_words_per_minute_counts_every_word():
    measure = measure_render(
        probe=PROBE, words=WORDS, loudness={}, check=None, events=None, script=None, captions=None
    )

    assert measure["words_per_minute"] == pytest.approx(5 / (20 / 60))


GAP = {"start": 1.0, "end": 2.0, "seconds": 1.0}


def test_gap_over_real_silence_is_kept():
    assert confirm_gaps([GAP], [{"start": 0.9, "end": 2.1}], min_gap=0.3) == [GAP]


def test_gap_without_silence_is_dropped():
    assert confirm_gaps([GAP], [], min_gap=0.3) == []


def test_gap_counts_only_its_silent_part():
    kept = confirm_gaps([GAP], [{"start": 1.2, "end": 1.6}], min_gap=0.3)

    assert kept == [{"start": 1.0, "end": 2.0, "seconds": 0.4}]


def test_silence_under_the_record_floor_is_dropped():
    assert confirm_gaps([GAP], [{"start": 1.0, "end": 1.2}], min_gap=0.3) == []


def test_parse_silencedetect_closes_an_open_silence_at_the_end():
    stderr = (
        "[silencedetect @ 0x1] silence_start: 1.002\n"
        "[silencedetect @ 0x1] silence_end: 2.004 | silence_duration: 1.002\n"
        "[silencedetect @ 0x1] silence_start: 4.5\n"
    )

    assert parse_silencedetect(stderr, duration=5.0) == [
        {"start": 1.002, "end": 2.004},
        {"start": 4.5, "end": 5.0},
    ]


def test_mistimed_number_gap_is_dropped_when_audio_is_measured():
    words = [
        {"word": "In", "start": 0.0, "end": 0.2},
        {"word": "1954,", "start": 0.2, "end": 0.5},
        {"word": "psychologist", "start": 1.3, "end": 1.9},
    ]

    measure = measure_render(
        probe=PROBE,
        words=words,
        loudness={},
        check=None,
        events=None,
        script=None,
        captions=None,
        silences=[{"start": 5.0, "end": 5.6}],
    )

    assert measure["gaps"] == []


def test_without_measured_audio_gaps_come_from_the_transcript():
    words = [{"word": "a", "start": 0.0, "end": 1.0}, {"word": "b", "start": 2.0, "end": 2.4}]

    measure = measure_render(
        probe=PROBE, words=words, loudness={}, check=None, events=None, script=None, captions=None
    )

    assert measure["gaps"] == [GAP]


TONE_SILENCE_TONE = (
    "sine=frequency=440:duration=1,apad=pad_dur=1[a];"
    "sine=frequency=440:duration=1[b];[a][b]concat=n=2:v=0:a=1"
)


def test_parse_silencedetect_reads_scientific_notation():
    stderr = "silence_start: 2.08333e-05\nsilence_end: 0.5 | silence_duration: 0.5\n"

    assert parse_silencedetect(stderr, duration=3.0) == [{"start": 2.08333e-05, "end": 0.5}]


def test_no_silence_measured_keeps_the_transcript_gaps():
    """Speech always pauses somewhere; no silence at all means the measurement failed."""
    words = [{"word": "a", "start": 0.0, "end": 1.0}, {"word": "b", "start": 2.0, "end": 2.4}]

    measure = measure_render(
        probe=PROBE,
        words=words,
        loudness={},
        check=None,
        events=None,
        script=None,
        captions=None,
        silences=[],
    )

    assert measure["gaps"] == [GAP]


@needs_ffmpeg
def test_measure_silences_real_ffmpeg(tmp_path):
    audio = tmp_path / "tone-silence-tone.wav"
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-y",
            "-f",
            "lavfi",
            "-i",
            TONE_SILENCE_TONE,
            str(audio),
        ],
        check=True,
        capture_output=True,
    )

    silences = measure_silences(audio, duration=3.0)

    assert len(silences) == 1
    assert silences[0]["start"] == pytest.approx(1.0, abs=0.05)
    assert silences[0]["end"] == pytest.approx(2.0, abs=0.05)
