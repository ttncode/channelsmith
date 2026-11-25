import csv
from datetime import date

import pytest
import yaml
from benchmark import benchmark_bands, benchmark_features, write_benchmark

REFERENCE = {
    "video_id": "v1",
    "platform": "youtube",
    "cues": [
        {"start": 0.5, "end": 2.0, "text": "one two three"},
        {"start": 3.0, "end": 6.0, "text": "four five six seven"},
        {"start": 6.2, "end": 8.0, "text": "eight"},
    ],
}


def test_features_from_transcript_and_marks():
    row = benchmark_features(REFERENCE, {"intro_end_s": 2.0, "payoff_s": 6.5})

    assert row["format"] == "short"
    assert row["length_s"] == 8.0
    assert row["time_to_first_word_s"] == 0.5
    assert row["words_per_minute"] == pytest.approx(8 / (8 / 60))
    assert row["gaps_per_minute"] == pytest.approx(1 / (8 / 60))
    assert row["intro_share"] == pytest.approx(0.25)
    assert row["time_to_first_payoff_s"] == 6.5


def test_features_without_marks():
    row = benchmark_features(REFERENCE, None)

    assert row["intro_share"] is None
    assert row["time_to_first_payoff_s"] is None


def rows(count):
    return [
        {"video_id": f"v{n}", "length_s": float(n), "words_per_minute": 150.0}
        for n in range(1, count + 1)
    ]


def test_bands():
    bands = benchmark_bands(rows(16), outliers=16, computed_on=date(2026, 11, 25))

    assert bands["n"] == 16
    assert bands["low_confidence"] is False
    assert bands["computed_on"] == "2026-11-25"
    assert bands["features"]["length_s"]["p50"] == pytest.approx(8.5)
    assert bands["features"]["words_per_minute"] == {
        "p25": 150.0,
        "p50": 150.0,
        "p75": 150.0,
        "p90": 150.0,
    }


def test_few_outliers_low_confidence():
    assert (
        benchmark_bands(rows(16), outliers=14, computed_on=date(2026, 11, 25))["low_confidence"]
        is True
    )


def test_missing_values_skipped():
    data = [*rows(3), {"video_id": "x", "length_s": None, "words_per_minute": 150.0}]

    assert (
        benchmark_bands(data, outliers=4, computed_on=date(2026, 11, 25))["features"]["length_s"][
            "p50"
        ]
        == 2.0
    )


def test_write_benchmark(tmp_path):
    data = [benchmark_features(REFERENCE, None)]
    bands = benchmark_bands(data, outliers=1, computed_on=date(2026, 11, 25))

    write_benchmark(tmp_path / "short", data, bands)

    with (tmp_path / "short" / "features.csv").open(encoding="utf-8") as file:
        assert next(csv.DictReader(file))["video_id"] == "v1"
    assert (
        yaml.safe_load((tmp_path / "short" / "benchmark.yaml").read_text(encoding="utf-8"))["n"]
        == 1
    )


def test_empty_reference_gives_no_row():
    assert benchmark_features({"video_id": "e", "platform": "youtube", "cues": []}, None) is None
