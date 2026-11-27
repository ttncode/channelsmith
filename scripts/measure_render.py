"""`measure_render.py`: one `measure.json` per render, from what the tools wrote (design §8.5 step 3).

Inputs: ffprobe JSON, whisperX words, ffmpeg `ebur128` loudness, hyperframes `check --json`
and `measure events` JSON. Every value is seconds unless its name says otherwise.
"""

import re
from pathlib import Path

from speech import normalise_words, word_error_rate
from tools import Runner, ffmpeg_argv, run_tool

GAP_RECORD_SECONDS = 0.3
SILENCE_FLOOR_DB = -35
SILENCE_EVENT = r"silence_(start|end): (-?\d+(?:\.\d+)?(?:e[-+]?\d+)?)"
SUMMARY_VALUE = r"{label}:\s+(-?inf|-?\d+(?:\.\d+)?)\s+{unit}"


def parse_ebur128_summary(stderr: str) -> dict:
    """Integrated loudness (LUFS) and true peak (dBTP) from the `Summary:` block; silence is None."""
    summary = stderr.split("Summary:")[-1]
    return {
        "integrated_lufs": summary_number(summary, "I", "LUFS"),
        "true_peak_dbtp": summary_number(summary, "Peak", "dBFS"),
    }


def summary_number(summary: str, label: str, unit: str) -> float | None:
    match = re.search(SUMMARY_VALUE.format(label=label, unit=unit), summary)
    if not match or match.group(1).endswith("inf"):
        return None
    return float(match.group(1))


def measure_loudness(path: Path, runner: Runner | None = None) -> dict:
    """Run ffmpeg's EBU R128 meter with true peak over `path`."""
    argv = ffmpeg_argv("-nostats", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-")
    return parse_ebur128_summary(run_tool(argv, step="loudness", runner=runner, output="stderr"))


def timed(words: list[dict]) -> list[dict]:
    return [word for word in words if "start" in word and "end" in word]


def measure_silences(path: Path, duration: float, runner: Runner | None = None) -> list[dict]:
    """Stretches of `path` quieter than SILENCE_FLOOR_DB for at least GAP_RECORD_SECONDS."""
    detect = f"silencedetect=n={SILENCE_FLOOR_DB}dB:d={GAP_RECORD_SECONDS}"
    argv = ffmpeg_argv("-nostats", "-i", str(path), "-af", detect, "-f", "null", "-")
    return parse_silencedetect(
        run_tool(argv, step="silence", runner=runner, output="stderr"), duration
    )


def parse_silencedetect(stderr: str, duration: float) -> list[dict]:
    """`{start, end}` per silence; one still open when the file ends closes at `duration`."""
    silences, start = [], None
    for kind, value in re.findall(SILENCE_EVENT, stderr):
        if kind == "start":
            start = float(value)
        elif start is not None:
            silences.append({"start": start, "end": float(value)})
            start = None
    if start is not None:
        silences.append({"start": start, "end": duration})
    return silences


def confirm_gaps(gaps: list[dict], silences: list[dict], *, min_gap: float) -> list[dict]:
    """Transcript gaps the audio confirms, each measured by its silent part.

    whisperX's aligner squeezes a spoken number, so the words around it show a gap the voice
    actually fills; only measured silence counts as dead air.
    """
    confirmed = []
    for gap in gaps:
        silent = sum(
            max(0.0, min(gap["end"], silence["end"]) - max(gap["start"], silence["start"]))
            for silence in silences
        )
        if silent >= min_gap:
            confirmed.append({**gap, "seconds": round(silent, 3)})
    return confirmed


def speech_gaps(words: list[dict], *, min_gap: float) -> list[dict]:
    """Silences between timed words longer than `min_gap`.

    A word whisperX could not time (often a number) was still spoken, so no gap is counted
    across it.
    """
    gaps, previous, bridged = [], None, False
    for word in words:
        if "start" not in word or "end" not in word:
            bridged = True
            continue
        if previous is not None and not bridged and word["start"] - previous["end"] > min_gap:
            seconds = round(word["start"] - previous["end"], 3)
            gaps.append({"start": previous["end"], "end": word["start"], "seconds": seconds})
        previous, bridged = word, False
    return gaps


def measure_render(
    *,
    probe: dict,
    words: list[dict],
    loudness: dict,
    check: dict | None,
    events: dict | None,
    script: dict | None,
    captions: list[str] | None,
    silences: list[dict] | None = None,
) -> dict:
    """`silences` from the final audio, when any were measured, confirm the transcript's gaps."""
    gaps = speech_gaps(words, min_gap=GAP_RECORD_SECONDS)
    # Speech always pauses somewhere: no silence at all means the measurement failed, so the
    # transcript's gaps stand rather than all of them passing QC.
    if silences:
        gaps = confirm_gaps(gaps, silences, min_gap=GAP_RECORD_SECONDS)
    duration = float(probe["format"]["duration"])
    video = next(
        (stream for stream in probe.get("streams", []) if stream.get("codec_type") == "video"), {}
    )
    spoken = timed(words)
    return {
        "duration_s": duration,
        "width": video.get("width"),
        "height": video.get("height"),
        "first_word_s": spoken[0]["start"] if spoken else None,
        "tail_s": round(duration - spoken[-1]["end"], 3) if spoken else None,
        "gaps": gaps,
        "wer": script_wer(script, words),
        "words_per_minute": len(words) / (duration / 60) if duration else None,
        "integrated_lufs": loudness.get("integrated_lufs"),
        "true_peak_dbtp": loudness.get("true_peak_dbtp"),
        "check_errors": check_errors(check),
        "visual_events_per_10s": visual_events_per_10s(events, duration),
        "longest_static_s": (events or {}).get("holds", {}).get("longest_s"),
        "caption_words_per_line": caption_words_per_line(captions),
    }


def script_wer(script: dict | None, words: list[dict]) -> float | None:
    if not script:
        return None
    reference = [token for beat in script["beats"] for token in normalise_words(beat["voiceover"])]
    hypothesis = [token for word in words for token in normalise_words(word["word"])]
    return round(word_error_rate(reference, hypothesis), 4) if reference else None


def check_errors(check: dict | None) -> int | None:
    """Sum of `errorCount` over hyperframes `check --json` sections."""
    if check is None:
        return None
    return sum(
        section.get("errorCount", 0) for section in check.values() if isinstance(section, dict)
    )


def visual_events_per_10s(events: dict | None, duration: float) -> float | None:
    """Screen events from hyperframes `measure events`, holds excluded, per 10 s."""
    if events is None or not duration:
        return None
    changes = [event for event in events.get("events", []) if event.get("type") != "hold"]
    return len(changes) / (duration / 10)


def caption_words_per_line(captions: list[str] | None) -> float | None:
    if not captions:
        return None
    return sum(len(line.split()) for line in captions) / len(captions)
