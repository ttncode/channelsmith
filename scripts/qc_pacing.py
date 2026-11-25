"""`qc_pacing.py`: hard fails that block the queue, warnings that only inform (design §8.5 step 3).

Hard limits are house defaults with no platform source, to be re-tuned after 20 videos.
Checks only a person or the LLM can judge arrive as verdicts; a missing verdict fails.
"""

import json
from pathlib import Path

HARD_LIMITS = {
    "short": {"first_word_s": 0.3, "gap_s": 0.7, "tail_s": 1.0, "wer": 0.05},
    "long": {"first_word_s": 2.0, "gap_s": 1.5, "tail_s": 1.0, "wer": 0.05},
}
TARGET_LUFS = -14.0
LUFS_TOLERANCE = 1.0
MAX_TRUE_PEAK_DBTP = -1.5
VERTICAL_SIZE = (1080, 1920)
LANDSCAPE_SIZE = (1920, 1080)
OVERRIDES_HEADING = "## Overrides"
CREATOR_REWARDS_MIN_SECONDS = 60
REQUIRED_VERDICTS = ("captions_safe_zone", "originality", "policy")
# measure.json field → benchmark feature, and whether only the p90 bound warns
WARNING_BANDS = {
    "duration_s": ("length_s", False),
    "words_per_minute": ("words_per_minute", False),
    "payoff_s": ("time_to_first_payoff_s", False),
    "visual_events_per_10s": ("visual_events_per_10s", False),
    "longest_static_s": ("longest_static_s", True),
    "caption_words_per_line": ("caption_words_per_line", False),
    "music_under_voice_db": ("music_under_voice_db", False),
}


def qc_report(
    measure: dict,
    *,
    format: str,
    platform: str,
    benchmark: dict | None,
    intentional_gaps: list[dict],
    loops: bool,
    verdicts: dict,
    creator_rewards: bool,
    payoff_s: float | None,
) -> dict:
    """`status` is `fail` when any hard check fails; warnings never block."""
    vertical = format == "short" or platform == "tiktok"
    limits = HARD_LIMITS["short" if vertical else "long"]
    hard_fails = [
        *timing_fails(measure, limits, intentional_gaps, loops),
        *audio_fails(measure, limits),
        *render_fails(measure, vertical),
        *verdict_fails(verdicts),
    ]
    if (
        platform == "tiktok"
        and creator_rewards
        and measure["duration_s"] <= CREATOR_REWARDS_MIN_SECONDS
    ):
        hard_fails.append(
            fail(
                "creator-rewards-length",
                measure["duration_s"],
                f"> {CREATOR_REWARDS_MIN_SECONDS} s",
            )
        )

    return {
        "status": "fail" if hard_fails else "pass",
        "hard_fails": hard_fails,
        "warnings": warnings({**measure, "payoff_s": payoff_s}, benchmark),
        "warnings_not_evaluated": not_evaluated({**measure, "payoff_s": payoff_s}, benchmark),
        "benchmark_used": benchmark is not None,
        "benchmark_low_confidence": bool(benchmark and benchmark.get("low_confidence")),
    }


def fail(check: str, value, limit) -> dict:
    return {"check": check, "value": value, "limit": limit}


def timing_fails(
    measure: dict, limits: dict, intentional_gaps: list[dict], loops: bool
) -> list[dict]:
    fails = []
    first_word = measure.get("first_word_s")
    if first_word is None or first_word > limits["first_word_s"]:
        fails.append(
            fail(
                "first-word",
                first_word if first_word is not None else "no speech",
                f"≤ {limits['first_word_s']} s",
            )
        )
    fails += [
        fail("gap", gap, f"≤ {limits['gap_s']} s")
        for gap in measure.get("gaps", [])
        if gap["seconds"] > limits["gap_s"] and not inside_any(gap, intentional_gaps)
    ]
    tail = measure.get("tail_s")
    if not loops and (tail is None or tail > limits["tail_s"]):
        fails.append(
            fail("tail", tail if tail is not None else "no speech", f"≤ {limits['tail_s']} s")
        )
    return fails


def inside_any(gap: dict, intentional_gaps: list[dict]) -> bool:
    return any(
        marked["start"] <= gap["start"] and gap["end"] <= marked["end"]
        for marked in intentional_gaps
    )


def audio_fails(measure: dict, limits: dict) -> list[dict]:
    fails = []
    wer = measure.get("wer")
    if wer is None or wer > limits["wer"]:
        fails.append(
            fail("wer", wer if wer is not None else "not measured", f"≤ {limits['wer']:.0%}")
        )

    lufs, peak = measure.get("integrated_lufs"), measure.get("true_peak_dbtp")
    loud_ok = lufs is not None and abs(lufs - TARGET_LUFS) <= LUFS_TOLERANCE
    peak_ok = peak is not None and peak <= MAX_TRUE_PEAK_DBTP
    if not (loud_ok and peak_ok):
        fails.append(
            fail(
                "loudness",
                {"lufs": lufs, "true_peak_dbtp": peak},
                "−14 ±1 LUFS, true peak ≤ −1.5 dBTP",
            )
        )
    return fails


def render_fails(measure: dict, vertical: bool) -> list[dict]:
    fails = []
    errors = measure.get("check_errors")
    if errors != 0:
        fails.append(fail("hyperframes-check", "not run" if errors is None else errors, "0 errors"))
    size = (measure.get("width"), measure.get("height"))
    expected = VERTICAL_SIZE if vertical else LANDSCAPE_SIZE
    if size != expected:
        fails.append(fail("spec", f"{size[0]}x{size[1]}", f"{expected[0]}x{expected[1]}"))
    return fails


def verdict_fails(verdicts: dict) -> list[dict]:
    return [
        fail(name, verdicts.get(name, "not checked"), "pass")
        for name in REQUIRED_VERDICTS
        if verdicts.get(name) != "pass"
    ]


def warnings(values: dict, benchmark: dict | None) -> list[dict]:
    """Values outside the benchmark's p25–p75 band (the longest static stretch: above p90).

    A low-confidence benchmark (fewer than 15 outliers) raises none: house limits only.
    """
    if not benchmark or benchmark.get("low_confidence"):
        return []
    found = []
    for key, (feature, p90_only) in WARNING_BANDS.items():
        band, value = benchmark["features"].get(feature), values.get(key)
        if band is None or value is None:
            continue
        outside = value > band["p90"] if p90_only else not band["p25"] <= value <= band["p75"]
        if outside:
            found.append({"check": key, "value": value, "band": band})
    return found


def not_evaluated(values: dict, benchmark: dict | None) -> list[str]:
    """Warning checks that could not run: no measured value, or no benchmark band for them."""
    if not benchmark or benchmark.get("low_confidence"):
        return list(WARNING_BANDS)
    features = benchmark.get("features", {})
    return [
        key
        for key, (feature, _) in WARNING_BANDS.items()
        if values.get(key) is None or feature not in features
    ]


def write_qc_report(render_dir: Path, report: dict) -> None:
    """Write the JSON and Markdown reports; overrides the owner recorded are kept."""
    render_dir.mkdir(parents=True, exist_ok=True)
    markdown_path = render_dir / "qc-report.md"
    overrides = recorded_overrides(markdown_path)
    (render_dir / "qc-report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    markdown_path.write_text(markdown(report, overrides), encoding="utf-8")


def recorded_overrides(path: Path) -> str:
    if not path.is_file():
        return "- none recorded"
    text = path.read_text(encoding="utf-8")
    return (
        text.split(OVERRIDES_HEADING, 1)[1].strip()
        if OVERRIDES_HEADING in text
        else "- none recorded"
    )


def markdown(report: dict, overrides: str) -> str:
    lines = [f"# QC report — {report['status']}", "", "## Hard fails", ""]
    lines += [
        f"- **{item['check']}**: {item['value']} (limit {item['limit']})"
        for item in report["hard_fails"]
    ] or ["- none"]
    lines += ["", "## Warnings", ""]
    lines += [
        f"- {item['check']}: {item['value']} (band {item['band']})" for item in report["warnings"]
    ] or ["- none"]
    if not report["benchmark_used"]:
        lines += ["", "No benchmark yet: only the house hard limits applied."]
    elif report["benchmark_low_confidence"]:
        lines += ["", "Benchmark is low-confidence (fewer than 15 outliers)."]
    if report["warnings_not_evaluated"]:
        lines += ["", "Not evaluated: " + ", ".join(report["warnings_not_evaluated"])]
    lines += ["", OVERRIDES_HEADING, "", overrides]
    return "\n".join(lines) + "\n"
