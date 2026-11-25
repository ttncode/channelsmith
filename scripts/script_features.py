"""Measured features of reference scripts (design §8.4 step 3).

Word times are estimated by spreading each caption cue's duration evenly over its words.
For scripts written without spaces (Chinese, Japanese) the unit is characters.
"""

import csv
import itertools
import math
import re
import statistics
from pathlib import Path

from metrics import video_format

BEAT_GAP_SECONDS = 0.6
HOOK_SECONDS = 3
INTRO_SECONDS = 30
SENTENCE_MARKS = re.compile(r"[.!?。！？]")
NO_SPACE_SCRIPT = re.compile(r"[぀-ヿ㐀-鿿]")
PUNCTUATION = re.compile(r"[\s\W_]+", re.UNICODE)
PRONOUN_I = re.compile(r"I('[a-z]+)?[.,!?]*")
YOU_WORDS = {"you", "you're", "your", "yours", "yourself", "you'll", "you've", "you'd"}
YOU_FORMS = {word.replace("'", "") for word in YOU_WORDS}
FEATURE_COLUMNS = (
    "video_id",
    "platform",
    "format",
    "unit",
    "words_per_second",
    "wps_0_3",
    "wps_0_30",
    "mean_words_per_sentence",
    "p90_words_per_sentence",
    "questions_per_minute",
    "you_per_100_words",
    "beat_boundaries",
    "time_to_first_number_or_entity",
)


def counting_unit(cues: list[dict]) -> str:
    text = "".join(cue["text"] for cue in cues)
    return "chars" if NO_SPACE_SCRIPT.search(text) and " " not in text.strip() else "words"


def tokens(text: str, unit: str) -> list[str]:
    if unit == "chars":
        return [char for char in text if not PUNCTUATION.fullmatch(char)]
    return text.split()


def timed_words(cues: list[dict], unit: str = "words") -> list[tuple[float, str]]:
    """(time, token) for every token, each cue's duration split evenly over its tokens."""
    timed = []
    for cue in cues:
        parts = tokens(cue["text"], unit)
        step = (cue["end"] - cue["start"]) / len(parts) if parts else 0
        timed += [(cue["start"] + step * (n + 0.5), part) for n, part in enumerate(parts)]
    return timed


def script_features(reference: dict) -> dict:
    """§8.4 features for one reference transcript; figures that need punctuation may be None."""
    cues = reference["cues"]
    unit = counting_unit(cues)
    words = timed_words(cues, unit)
    span = cues[-1]["end"] - cues[0]["start"]
    text = " ".join(cue["text"] for cue in cues)
    sentence_lengths = sentence_word_counts(text, unit) if reference.get("punctuated") else []

    return {
        "video_id": reference["video_id"],
        "platform": reference["platform"],
        "format": video_format(round(cues[-1]["end"])),
        "unit": unit,
        "words_per_second": len(words) / span if span else None,
        "wps_0_3": rate_until(words, HOOK_SECONDS, span),
        "wps_0_30": rate_until(words, INTRO_SECONDS, span),
        "mean_words_per_sentence": statistics.mean(sentence_lengths) if sentence_lengths else None,
        "p90_words_per_sentence": nearest_rank(sentence_lengths, 0.9),
        "questions_per_minute": text.count("?") / (span / 60) if span else None,
        "you_per_100_words": you_share(words) if unit == "words" else None,
        "beat_boundaries": beat_boundaries(cues),
        "time_to_first_number_or_entity": first_number_or_entity(words)
        if unit == "words"
        else None,
    }


def rate_until(words: list[tuple[float, str]], seconds: float, span: float) -> float | None:
    window = min(seconds, span)
    if window <= 0:
        return None
    return sum(1 for time, _ in words if time < window) / window


def sentence_word_counts(text: str, unit: str) -> list[int]:
    sentences = [part for part in SENTENCE_MARKS.split(text) if part.strip()]
    return [len(tokens(sentence, unit)) for sentence in sentences]


def nearest_rank(values: list[int], share: float) -> int | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[math.ceil(share * len(ordered)) - 1]


def you_share(words: list[tuple[float, str]]) -> float | None:
    if not words:
        return None
    you = sum(1 for _, word in words if PUNCTUATION.sub("", word.lower()) in YOU_FORMS)
    return you / len(words) * 100


def beat_boundaries(cues: list[dict]) -> list[float]:
    """Times where the gap before the next cue is over 0.6 s."""
    return [
        current["end"]
        for current, following in itertools.pairwise(cues)
        if following["start"] - current["end"] > BEAT_GAP_SECONDS
    ]


def first_number_or_entity(words: list[tuple[float, str]]) -> float | None:
    """Time of the first token with a digit, or a capitalised word that does not start a sentence."""
    sentence_start = True
    for time, word in words:
        if any(char.isdigit() for char in word):
            return time
        if word[:1].isupper() and not sentence_start and not PRONOUN_I.fullmatch(word):
            return time
        sentence_start = bool(SENTENCE_MARKS.search(word[-1:]))
    return None


def write_features_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=FEATURE_COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {**row, "beat_boundaries": " ".join(str(t) for t in row["beat_boundaries"])}
            )
