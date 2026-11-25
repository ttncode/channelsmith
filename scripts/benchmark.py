"""The niche benchmark, transcript-only mode (design §8.5 step 1).

The LLM marks where each video's intro ends and its payoff lands (`marks`); code computes
every number and the p25/p50/p75/p90 bands QC warns against.
"""

import csv
import itertools
import statistics
from datetime import date
from pathlib import Path

import yaml
from metrics import video_format

MIN_OUTLIERS = 15
GAP_SECONDS = 0.5
PERCENTILES = {"p25": 25, "p50": 50, "p75": 75, "p90": 90}
FEATURES = (
    "length_s",
    "words_per_minute",
    "time_to_first_word_s",
    "gaps_per_minute",
    "intro_share",
    "time_to_first_payoff_s",
)


def benchmark_features(reference: dict, marks: dict | None) -> dict | None:
    """One benchmark row, None for a transcript without cues.

    `intro_share` and `time_to_first_payoff_s` need the LLM's marks. Words per minute is over
    the whole length, the same way `measure_render` counts it for a render.
    """
    cues = reference["cues"]
    if not cues:
        return None
    length = cues[-1]["end"]
    words = sum(len(cue["text"].split()) for cue in cues)
    gaps = sum(
        1
        for before, after in itertools.pairwise(cues)
        if after["start"] - before["end"] > GAP_SECONDS
    )
    marks = marks or {}
    return {
        "video_id": reference["video_id"],
        "platform": reference["platform"],
        "format": video_format(round(length)),
        "length_s": length,
        "words_per_minute": words / (length / 60) if length else None,
        "time_to_first_word_s": cues[0]["start"],
        "gaps_per_minute": gaps / (length / 60) if length else None,
        "intro_share": marks["intro_end_s"] / length
        if marks.get("intro_end_s") is not None
        else None,
        "time_to_first_payoff_s": marks.get("payoff_s"),
    }


def benchmark_bands(rows: list[dict], *, outliers: int, computed_on: date) -> dict:
    """Percentile bands per feature; fewer than 15 outliers is `low_confidence`."""
    return {
        "n": len(rows),
        "outliers": outliers,
        "computed_on": computed_on.isoformat(),
        "low_confidence": outliers < MIN_OUTLIERS,
        "features": {
            feature: band(values)
            for feature in FEATURES
            if (values := [row[feature] for row in rows if row.get(feature) is not None])
        },
    }


def band(values: list[float]) -> dict:
    if len(values) == 1:
        return dict.fromkeys(PERCENTILES, float(values[0]))
    cuts = statistics.quantiles(values, n=100, method="inclusive")
    return {name: round(cuts[point - 1], 3) for name, point in PERCENTILES.items()}


def write_benchmark(directory: Path, rows: list[dict], bands: dict) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / "features.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=["video_id", "platform", "format", *FEATURES])
        writer.writeheader()
        writer.writerows(rows)
    (directory / "benchmark.yaml").write_text(
        yaml.safe_dump(bands, sort_keys=False), encoding="utf-8"
    )
