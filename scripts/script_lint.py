"""`script_lint.py`: the code check of a script before it is produced (design §8.4 step 6).

Marker lists are tt-humanizer's, vendored; the verdict per beat follows its `score_beat` rule.
"""

import re

from script_features import counting_unit, tokens
from script_format import voiceover_text
from vendor import tt_humanizer

DEFAULT_SENTENCE_WORD_CAP = 25
DEFAULT_WPS = 2.5
MARKERS_TO_REWRITE = 3
MARKERS_TO_FLAG = 2
OVERLAP_WORDS = 8
SHORT_MAX_SECONDS = 180
SINGLE_HIT_REPLACE = {"reveal_bridge", "sincerity_marker", "dead_filler"}
SINGLE_HIT_REWRITE = {"dead_closer"}
GREETINGS = (
    "hey guys",
    "what's up everyone",
    "hi everyone",
    "hello everyone",
    "welcome back",
    "welcome to my channel",
    "welcome to the channel",
    "my name is",
    "in this video",
    "today i want to talk about",
)
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
WORD = re.compile(r"[\w']+", re.UNICODE)
VOWEL_GROUPS = re.compile(r"[aeiouy]+")
REGEX_CATEGORIES = (
    ("staccato_tell", tt_humanizer.STACCATO_TELLS),
    ("sincerity_marker", tt_humanizer.SINCERITY_MARKERS[:1]),
    # inserted hedges are scrubbed only when not in the speaker's voice, so they only add density
    ("hedge", tt_humanizer.SINCERITY_MARKERS[1:]),
    ("reveal_bridge", [pattern for pattern, _ in tt_humanizer.REVEAL_BRIDGES]),
)


def lint_script(script: dict, *, profile: dict, references: list[dict]) -> dict:
    """The `script.check.json` report; `status` is `fail` when any failure is listed."""
    last = script["beats"][-1]["index"] if script["beats"] else None
    beats = [beat_report(beat, is_last=beat["index"] == last) for beat in script["beats"]]
    cap = (profile.get("script") or {}).get("max_sentence_words", DEFAULT_SENTENCE_WORD_CAP)
    long_sentences = sentences_over_cap(script, cap)
    wps, wps_source = speaking_rate(profile)
    text = voiceover_text(script)
    estimated = spoken_units(text) / wps
    greeting = has_greeting(script)
    overlaps = reference_overlaps(text, references)

    failures = [
        f"beat {beat['index']}: {beat['verdict']}"
        for beat in beats
        if beat["verdict"] in {"rewrite", "replace"}
    ]
    failures += [
        f"beat {item['beat']}: sentence of {item['words']} words (cap {cap})"
        for item in long_sentences
    ]
    if greeting:
        failures.append("greeting or channel intro before the payoff")
    failures += [f"8-word overlap with {item['video_id']}: {item['phrase']}" for item in overlaps]
    if script["format"] == "short" and estimated > SHORT_MAX_SECONDS:
        failures.append(
            f"estimated {estimated:.0f} s is over the {SHORT_MAX_SECONDS} s Short limit"
        )

    return {
        "status": "fail" if failures else "pass",
        "failures": failures,
        "beats": beats,
        "long_sentences": long_sentences,
        "estimated_seconds": round(estimated, 1),
        "wps": wps,
        "wps_source": wps_source,
        "greeting_before_payoff": greeting,
        "overlaps": overlaps,
        "overlap_checked": bool(references),
        "reading_grade": reading_grade(text),
    }


def spoken_units(text: str) -> int:
    """Words, or characters for scripts written without spaces (Chinese, Japanese)."""
    unit = counting_unit([{"text": text}])
    return len(tokens(text, unit))


def beat_report(beat: dict, *, is_last: bool) -> dict:
    markers = find_markers(beat["voiceover"], closers=is_last)
    categories = {marker["category"] for marker in markers}
    if len(markers) >= MARKERS_TO_REWRITE or categories & SINGLE_HIT_REWRITE:
        verdict = "rewrite"
    elif categories & SINGLE_HIT_REPLACE:
        verdict = "replace"
    elif len(markers) >= MARKERS_TO_FLAG:
        verdict = "flag"
    else:
        verdict = "ok"
    return {"index": beat["index"], "markers": markers, "verdict": verdict}


def find_markers(text: str, *, closers: bool) -> list[dict]:
    """Every tell in `text`, each occurrence counted once; dead closers only when `closers`."""
    lowered = text.lower()
    hits = [
        (category, match.start(), match.end(), match.group(0).strip())
        for category, patterns in REGEX_CATEGORIES
        for pattern in patterns
        for match in re.finditer(pattern, text)
    ]
    hits += [
        ("dead_filler", match.start(), match.end(), phrase)
        for phrase in tt_humanizer.DEAD_FILLER
        for match in re.finditer(rf"(?<!\w){re.escape(phrase)}(?!\w)", lowered)
    ]
    if closers:
        hits += [
            ("dead_closer", match.start(), match.end(), phrase)
            for phrase in tt_humanizer.DEAD_CLOSERS
            for match in re.finditer(
                rf"(?<!\w){re.escape(phrase.rstrip('.!?'))}[.!?]*\s*$", lowered
            )
        ]
    return [
        {"category": category, "match": matched}
        for category, start, end, matched in without_doubles(hits)
    ]


def without_doubles(hits: list[tuple]) -> list[tuple]:
    """One phrase counts once: a staccato hit on the same words as a reveal bridge is dropped."""
    bridges = [(start, end) for category, start, end, _ in hits if category == "reveal_bridge"]
    return [
        hit
        for hit in hits
        if not (
            hit[0] == "staccato_tell"
            and any(hit[1] < end and start < hit[2] for start, end in bridges)
        )
    ]


def sentences_over_cap(script: dict, cap: int) -> list[dict]:
    return [
        {"beat": beat["index"], "words": len(sentence.split()), "sentence": sentence}
        for beat in script["beats"]
        for sentence in SENTENCE_END.split(beat["voiceover"])
        if len(sentence.split()) > cap
    ]


def speaking_rate(profile: dict) -> tuple[float, str]:
    """Words per second: the channel's measured rate, else the house default (flagged)."""
    measured = (profile.get("voice") or {}).get("wps_measured")
    return (measured, "measured") if measured else (DEFAULT_WPS, "default")


def has_greeting(script: dict) -> bool:
    """A greeting or channel intro in the first beat, before any payoff can land."""
    first = script["beats"][0]["voiceover"].lower() if script["beats"] else ""
    return any(re.search(rf"(?<!\w){re.escape(greeting)}(?!\w)", first) for greeting in GREETINGS)


def reference_overlaps(text: str, references: list[dict]) -> list[dict]:
    """The longest run of 8+ words this script shares with each reference transcript."""
    words = WORD.findall(text.lower())
    overlaps = []
    for reference in references:
        reference_words = WORD.findall(" ".join(cue["text"] for cue in reference["cues"]).lower())
        run = longest_shared_run(words, reference_words)
        if len(run) >= OVERLAP_WORDS:
            overlaps.append({"video_id": reference["video_id"], "phrase": " ".join(run)})
    return overlaps


def longest_shared_run(words: list[str], other: list[str]) -> list[str]:
    """The longest run of words shared by both, found from their common 8-word shingles."""
    starts: dict[tuple, list[int]] = {}
    for j in range(len(other) - OVERLAP_WORDS + 1):
        starts.setdefault(tuple(other[j : j + OVERLAP_WORDS]), []).append(j)

    best_start, best_length = 0, 0
    for i in range(len(words) - OVERLAP_WORDS + 1):
        for j in starts.get(tuple(words[i : i + OVERLAP_WORDS]), []):
            length = OVERLAP_WORDS
            while (
                i + length < len(words)
                and j + length < len(other)
                and words[i + length] == other[j + length]
            ):
                length += 1
            if length > best_length:
                best_start, best_length = i, length
    return words[best_start : best_start + best_length]


def reading_grade(text: str) -> float:
    """Flesch–Kincaid grade, syllables estimated by vowel groups. Advisory only, never a gate."""
    sentences = max(1, len([part for part in SENTENCE_END.split(text) if part.strip()]))
    words = WORD.findall(text.lower()) or ["a"]
    syllables = sum(max(1, len(VOWEL_GROUPS.findall(word))) for word in words)
    return round(0.39 * len(words) / sentences + 11.8 * syllables / len(words) - 15.59, 1)
