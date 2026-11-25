"""The listen pass: what the voice actually said, against the script (design §8.4 step 8)."""

import itertools
import re
from pathlib import Path

from channel_profile import read_front_matter

MAX_WER = 0.05
FENCE = "---"
WPS_LINE = re.compile(r"^(\s+)wps_measured:.*$")
VOICE_LINE = re.compile(r"^voice:([^#\n]*)(#.*)?$")
WORD = re.compile(r"[\w']+", re.UNICODE)


def normalise_words(text: str) -> list[str]:
    return WORD.findall(text.lower())


def word_error_rate(reference: list[str], hypothesis: list[str]) -> float:
    """Edit distance over words divided by the reference length. Raises ValueError if empty."""
    if not reference:
        raise ValueError("the reference has no words")
    previous = list(range(len(hypothesis) + 1))
    for i, word in enumerate(reference, 1):
        current = [i]
        for j, spoken in enumerate(hypothesis, 1):
            current.append(
                min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (word != spoken))
            )
        previous = current
    return previous[-1] / len(reference)


def errors_per_reference_word(reference: list[str], hypothesis: list[str]) -> list[int]:
    """Full edit table with backtrace, for per-beat WER only (O(n·m) memory). Errors charged to each reference word: substitution or deletion there, insertion before it."""
    rows, columns = len(reference) + 1, len(hypothesis) + 1
    cost = [[0] * columns for _ in range(rows)]
    for i in range(rows):
        cost[i][0] = i
    for j in range(columns):
        cost[0][j] = j
    for i in range(1, rows):
        for j in range(1, columns):
            same = reference[i - 1] == hypothesis[j - 1]
            cost[i][j] = min(
                cost[i - 1][j] + 1, cost[i][j - 1] + 1, cost[i - 1][j - 1] + (0 if same else 1)
            )

    errors = [0] * len(reference)
    i, j = len(reference), len(hypothesis)
    while i > 0 or j > 0:
        if (
            i > 0
            and j > 0
            and cost[i][j] == cost[i - 1][j - 1] + (reference[i - 1] != hypothesis[j - 1])
        ):
            errors[i - 1] += reference[i - 1] != hypothesis[j - 1]
            i, j = i - 1, j - 1
        elif i > 0 and cost[i][j] == cost[i - 1][j] + 1:
            errors[i - 1] += 1
            i -= 1
        else:
            errors[min(i, len(reference) - 1)] += 1
            j -= 1
    return errors


def whisperx_words(result: dict) -> list[dict]:
    """Words from whisperX JSON; a word it could not align keeps no `start`/`end`."""
    words = result.get("word_segments") or [
        word for segment in result.get("segments", []) for word in segment.get("words", [])
    ]
    return [{key: word[key] for key in ("word", "start", "end") if key in word} for word in words]


def listen_report(script: dict, result: dict) -> dict:
    """WER overall and per beat (beats over 5 % are flagged), words/s and the longest pause."""
    beat_words = [(beat["index"], normalise_words(beat["voiceover"])) for beat in script["beats"]]
    reference = [word for _, words in beat_words for word in words]
    if not reference:
        raise ValueError("the script has no voiceover words")
    spoken = whisperx_words(result)
    hypothesis = [token for word in spoken for token in normalise_words(word["word"])]
    errors = errors_per_reference_word(reference, hypothesis)

    flagged, position = [], 0
    for index, words in beat_words:
        beat_errors = sum(errors[position : position + len(words)])
        position += len(words)
        if words and beat_errors / len(words) > MAX_WER:
            flagged.append({"index": index, "wer": beat_errors / len(words)})

    timed = [word for word in spoken if "start" in word and "end" in word]
    return {
        "wer": sum(errors) / len(reference),
        "flagged_beats": flagged,
        "words_per_second": words_per_second(timed),
        "longest_pause_s": longest_pause(timed),
    }


def words_per_second(timed: list[dict]) -> float | None:
    span = timed[-1]["end"] - timed[0]["start"] if len(timed) >= 2 else 0
    return len(timed) / span if span > 0 else None


def longest_pause(timed: list[dict]) -> float:
    gaps = [after["start"] - before["end"] for before, after in itertools.pairwise(timed)]
    return round(max(gaps, default=0.0), 3)


def write_wps_measured(channel_md: Path, value: float) -> None:
    """Set `voice.wps_measured` in channel.md, editing only that line so comments survive."""
    lines = channel_md.read_text(encoding="utf-8").splitlines(keepends=True)
    closing = next(n for n, line in enumerate(lines[1:], 1) if line.strip() == FENCE)
    front = lines[1:closing]
    entry = f"  wps_measured: {round(value, 2)}\n"

    existing = next((n for n, line in enumerate(front) if WPS_LINE.match(line)), None)
    voice = next((n for n, line in enumerate(front) if VOICE_LINE.match(line)), None)
    if existing is not None:
        front[existing] = (
            WPS_LINE.match(front[existing]).group(1) + f"wps_measured: {round(value, 2)}\n"
        )
    elif voice is not None and VOICE_LINE.match(front[voice]).group(1).strip() in {"", "null", "~"}:
        front[voice] = "voice:\n"
        front.insert(voice + 1, entry)
    elif voice is None:
        front.append(f"voice:\n{entry}")
    else:
        raise ValueError(f"{channel_md}: write voice as a block mapping to record wps_measured")

    channel_md.write_text("".join([lines[0], *front, *lines[closing:]]), encoding="utf-8")
    if read_front_matter(channel_md)["voice"].get("wps_measured") != round(value, 2):
        raise ValueError(f"{channel_md}: could not record voice.wps_measured")
