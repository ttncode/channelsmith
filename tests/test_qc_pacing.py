import json

import pytest
from qc_pacing import qc_report, write_qc_report

VERDICTS = {"captions_safe_zone": "pass", "originality": "pass", "policy": "pass"}
BENCHMARK = {
    "low_confidence": False,
    "features": {
        "length_s": {"p25": 30.0, "p50": 40.0, "p75": 50.0, "p90": 55.0},
        "words_per_minute": {"p25": 150.0, "p50": 160.0, "p75": 170.0, "p90": 180.0},
        "time_to_first_payoff_s": {"p25": 3.0, "p50": 5.0, "p75": 8.0, "p90": 10.0},
    },
}


def measure(**overrides):
    base = {
        "duration_s": 40.0,
        "width": 1080,
        "height": 1920,
        "first_word_s": 0.1,
        "tail_s": 0.5,
        "gaps": [{"start": 10.0, "end": 10.5, "seconds": 0.5}],
        "wer": 0.02,
        "words_per_minute": 160.0,
        "integrated_lufs": -14.2,
        "true_peak_dbtp": -1.8,
        "check_errors": 0,
        "visual_events_per_10s": 3.0,
        "longest_static_s": 2.0,
        "caption_words_per_line": 3.0,
    }
    return {**base, **overrides}


def report(values=None, *, format="short", platform="youtube", **options):
    settings = {
        "benchmark": BENCHMARK,
        "intentional_gaps": [],
        "loops": False,
        "verdicts": VERDICTS,
        "creator_rewards": False,
        "payoff_s": 5.0,
        **options,
    }
    return qc_report(values or measure(), format=format, platform=platform, **settings)


def failed(result):
    return {fail["check"] for fail in result["hard_fails"]}


def test_passing_short():
    result = report()

    assert result["status"] == "pass", result["hard_fails"]
    assert result["warnings"] == []


def test_passing_long():
    long_video = measure(
        duration_s=600.0,
        width=1920,
        height=1080,
        first_word_s=1.5,
        gaps=[{"start": 100, "end": 101.2, "seconds": 1.2}],
    )

    assert report(long_video, format="long", benchmark=None)["status"] == "pass"


def test_first_word_late_fails():
    assert "first-word" in failed(report(measure(first_word_s=0.4)))


def test_no_speech_fails_without_crash():
    assert "first-word" in failed(report(measure(first_word_s=None, tail_s=None, wer=None)))


@pytest.mark.parametrize(
    ("intentional", "fails"), [([], True), ([{"start": 20.0, "end": 21.0}], False)]
)
def test_gap_unless_intentional(intentional, fails):
    gappy = measure(gaps=[{"start": 20.1, "end": 21.0, "seconds": 0.9}])

    assert ("gap" in failed(report(gappy, intentional_gaps=intentional))) is fails


def test_tail_skipped_when_looping():
    assert "tail" in failed(report(measure(tail_s=1.5)))
    assert "tail" not in failed(report(measure(tail_s=1.5), loops=True))


def test_wer_over_five_percent_fails():
    assert "wer" in failed(report(measure(wer=0.06)))


@pytest.mark.parametrize(
    ("lufs", "peak", "fails"), [(-14.9, -1.6, False), (-15.2, -1.6, True), (-14.0, -1.2, True)]
)
def test_loudness_window(lufs, peak, fails):
    result = report(measure(integrated_lufs=lufs, true_peak_dbtp=peak))

    assert ("loudness" in failed(result)) is fails


def test_check_errors_fail():
    assert "hyperframes-check" in failed(report(measure(check_errors=2)))


def test_missing_verdict_fails_as_not_checked():
    result = report(verdicts={"captions_safe_zone": "pass", "policy": "pass"})

    assert {"check": "originality", "value": "not checked", "limit": "pass"} in result["hard_fails"]


def test_vertical_spec():
    assert "spec" in failed(report(measure(width=1920, height=1080)))


def test_tiktok_creator_rewards_length():
    result = report(measure(duration_s=60.0), platform="tiktok", creator_rewards=True)

    assert "creator-rewards-length" in failed(result)


def test_warning_outside_band_does_not_fail():
    result = report(measure(words_per_minute=190.0))

    assert result["status"] == "pass"
    assert [warning["check"] for warning in result["warnings"]] == ["words_per_minute"]


def test_no_benchmark_no_warnings():
    result = report(measure(words_per_minute=190.0), benchmark=None)

    assert result["warnings"] == []
    assert result["benchmark_used"] is False


def test_write_report(tmp_path):
    result = report(measure(first_word_s=0.4))

    write_qc_report(tmp_path, result)

    assert json.loads((tmp_path / "qc-report.json").read_text(encoding="utf-8"))["status"] == "fail"
    assert "first-word" in (tmp_path / "qc-report.md").read_text(encoding="utf-8")


def test_low_confidence_benchmark_gives_no_warnings():
    weak = {**BENCHMARK, "low_confidence": True}

    result = report(measure(words_per_minute=190.0), benchmark=weak)

    assert result["warnings"] == []
    assert result["benchmark_low_confidence"] is True


def test_unevaluated_warnings_are_listed():
    assert "visual_events_per_10s" in report()["warnings_not_evaluated"]


def test_long_video_must_be_1920_by_1080():
    long_video = measure(duration_s=600.0, width=1280, height=720, first_word_s=1.0)

    assert "spec" in failed(report(long_video, format="long", benchmark=None))


def test_check_not_run_says_so():
    result = report(measure(check_errors=None))

    assert {"check": "hyperframes-check", "value": "not run", "limit": "0 errors"} in result[
        "hard_fails"
    ]


def test_rewrite_keeps_recorded_overrides(tmp_path):
    write_qc_report(tmp_path, report(measure(first_word_s=0.4)))
    path = tmp_path / "qc-report.md"
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            "- none recorded", "- 2026-11-25 owner: first-word ok"
        ),
        encoding="utf-8",
    )

    write_qc_report(tmp_path, report(measure(first_word_s=0.4)))

    assert "- 2026-11-25 owner: first-word ok" in path.read_text(encoding="utf-8")
