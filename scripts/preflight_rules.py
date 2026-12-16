"""The preflight checks code can measure. Each rule returns (passed, what was measured)."""

import hashlib
import re
import unicodedata
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

import approval_queue
import yaml
from ideas import find_idea
from metrics import video_format
from script_process import script_is_approved
from tools import Runner, ffmpeg_argv, run_tool

MEGABYTE = 1024 * 1024
PLACEHOLDER = re.compile(
    r"\bTODO\b|\bTBD\b|\bFIXME\b|\{\{"
    r"|(?i:lorem ipsum|\[(?:link|title)\]|\[(?:your|insert|add)\b[^\]]*\])"
)
INTEGRATED = re.compile(r"\bI:\s*(-?[\d.]+|-inf)\s*LUFS")
TRUE_PEAK = re.compile(r"\bPeak:\s*(-?[\d.]+|-inf)\s*dBFS")
RIGHTS_FIELDS = ("asset", "source", "licence")
UNKNOWN_LICENCE = re.compile(
    r"\b(unknown|unclear|unsure|unverified|unconfirmed|pending|tbd|tbc|todo)\b"
    r"|\bnot (yet )?(known|sure|clear|checked|verified|confirmed)\b|^\W*$",
    re.IGNORECASE,
)
NEVER_POSTED = ("rejected", "failed")


@dataclass(frozen=True)
class Facts:
    channel_dir: Path
    video: Path
    idea_id: str
    package: dict
    probe: dict
    runner: Runner | None

    @cached_property
    def seconds(self) -> float:
        return float((self.probe.get("format") or {}).get("duration") or 0)

    def stream(self, kind: str) -> dict | None:
        streams = self.probe.get("streams") or []
        return next((stream for stream in streams if stream.get("codec_type") == kind), None)

    @cached_property
    def size(self) -> tuple[int, int]:
        """Width and height as shown; phones store vertical video sideways with a rotation."""
        stream = self.stream("video") or {}
        width, height = stream.get("width") or 0, stream.get("height") or 0
        turns = [data.get("rotation", 0) for data in stream.get("side_data_list") or []]
        return (
            (height, width)
            if any(abs(int(turn)) % 180 == 90 for turn in turns)
            else (width, height)
        )

    @cached_property
    def loudness_report(self) -> str:
        argv = ffmpeg_argv(
            "-nostats", "-i", str(self.video), "-af", "ebur128=peak=true", "-f", "null", "-"
        )
        return run_tool(argv, step="loudness", runner=self.runner, output="stderr")

    @cached_property
    def text(self) -> str:
        fields = (self.package.get(name) for name in ("title", "description", "caption"))
        lists = [*self.package.get("tags", []), *self.package.get("hashtags", [])]
        # Text pasted from a Mac often holds each accent apart from its letter.
        joined = "\n".join([*(field for field in fields if field), *lists])
        return unicodedata.normalize("NFC", joined)


def min_seconds(facts: Facts, value: float) -> tuple[bool, str]:
    return facts.seconds >= value, f"{facts.seconds:.1f} s"


def max_seconds(facts: Facts, value: float) -> tuple[bool, str]:
    return facts.seconds <= value, f"{facts.seconds:.1f} s"


def max_megabytes(facts: Facts, value: float) -> tuple[bool, str]:
    megabytes = facts.video.stat().st_size / MEGABYTE
    return megabytes <= value, f"{megabytes:.0f} MB"


def shape(facts: Facts, value: list[str]) -> tuple[bool, str]:
    width, height = facts.size
    if not width or not height:
        return False, "no picture size found"
    name = "square" if width == height else "landscape" if width > height else "vertical"
    return name in value, f"{name} ({width}x{height})"


def min_short_side(facts: Facts, value: int) -> tuple[bool, str]:
    return min(facts.size) >= value, "{}x{}".format(*facts.size)


def video_codec(facts: Facts, value: list[str]) -> tuple[bool, str]:
    codec = (facts.stream("video") or {}).get("codec_name")
    return codec in value, str(codec)


def has_audio(facts: Facts, value: object) -> tuple[bool, str]:
    stream = facts.stream("audio")
    return stream is not None, stream.get("codec_name", "audio") if stream else "no audio track"


def loudness_lufs(facts: Facts, value: list[float]) -> tuple[bool, str]:
    """`value` is [quietest, loudest] integrated loudness."""
    return measured(INTEGRATED, facts.loudness_report, "LUFS", *value)


def max_true_peak(facts: Facts, value: float) -> tuple[bool, str]:
    return measured(TRUE_PEAK, facts.loudness_report, "dBFS", float("-inf"), value)


def measured(
    pattern: re.Pattern, report: str, unit: str, low: float, high: float
) -> tuple[bool, str]:
    found = pattern.findall(report)
    if not found:
        return False, "ffmpeg reported no loudness"
    # ffmpeg prints running values first; the summary is last.
    number = float(found[-1])
    return low <= number <= high, f"{number} {unit}"


def has_thumbnail(facts: Facts, value: object) -> tuple[bool, str]:
    return attached(facts, "thumbnail")


def has_captions(facts: Facts, value: object) -> tuple[bool, str]:
    return attached(facts, "captions")


def attached(facts: Facts, field: str) -> tuple[bool, str]:
    name = facts.package.get(field)
    if not name:
        return False, f"package.yaml has no {field}"
    return (facts.video.parent / name).is_file(), name


def no_placeholders(facts: Facts, value: object) -> tuple[bool, str]:
    found = PLACEHOLDER.search(facts.text)
    return found is None, f"found {found.group()!r}" if found else "none"


def banned_words(facts: Facts, value: list[str]) -> tuple[bool, str]:
    words = "|".join(re.escape(unicodedata.normalize("NFC", word)) for word in value)
    found = sorted(set(re.findall(rf"(?<!\w)(?:{words})(?!\w)", facts.text, re.IGNORECASE)))
    return not found, ", ".join(found) or "none"


def not_posted_before(facts: Facts, value: object) -> tuple[bool, str]:
    with facts.video.open("rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
    for item in approval_queue.items(facts.channel_dir, kind="publish"):
        payload = item.get("payload") or {}
        if (
            payload.get("sha256") == digest
            and payload.get("idea_id") != facts.idea_id
            and item.get("status") not in NEVER_POSTED
        ):
            return False, f"same file as {payload.get('idea_id')}"
    for path in sorted((facts.channel_dir / "published").glob("*.yaml")):
        record = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if record.get("sha256") == digest and path.stem != facts.idea_id:
            return False, f"same file as {path.stem}"
    return True, "new file"


def format_as_planned(facts: Facts, value: object) -> tuple[bool, str]:
    actual, idea = video_format(facts.seconds), find_idea(facts.channel_dir, facts.idea_id)
    if idea is None:
        return True, f"{actual}; not in the backlog"
    return idea["format"] == actual, f"planned {idea['format']}, the video is {actual}"


def script_approved(facts: Facts, value: object) -> tuple[bool, str]:
    approved = script_is_approved(facts.channel_dir, facts.idea_id)
    return approved, "approved" if approved else "no owner approval for this script"


def rights_recorded(facts: Facts, value: object) -> tuple[bool, str]:
    path = facts.video.parent / "rights.yaml"
    if not path.is_file():
        return False, "no rights.yaml"
    assets = yaml.safe_load(path.read_text(encoding="utf-8"))
    complete = (
        isinstance(assets, list)
        and bool(assets)
        and all(
            isinstance(asset, dict) and all(asset.get(field) for field in RIGHTS_FIELDS)
            for asset in assets
        )
    )
    if not complete:
        return False, f"each asset needs {', '.join(RIGHTS_FIELDS)}"
    unknown = [
        str(asset["asset"]) for asset in assets if UNKNOWN_LICENCE.search(str(asset["licence"]))
    ]
    if unknown:
        return False, f"licence not known for: {', '.join(unknown)}"
    return True, f"{len(assets)} assets"


RULES = {
    rule.__name__: rule
    for rule in (
        min_seconds,
        max_seconds,
        max_megabytes,
        shape,
        min_short_side,
        video_codec,
        has_audio,
        loudness_lufs,
        max_true_peak,
        has_thumbnail,
        has_captions,
        no_placeholders,
        banned_words,
        not_posted_before,
        format_as_planned,
        script_approved,
        rights_recorded,
    )
}


def is_number(value: object) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)


def is_texts(value: object) -> bool:
    return isinstance(value, list) and bool(value) and all(isinstance(text, str) for text in value)


def is_range(value: object) -> bool:
    return isinstance(value, list) and len(value) == 2 and all(map(is_number, value))


# What `value` must be; a rule that is not listed takes none.
RULE_VALUES = {
    "min_seconds": (is_number, "a number"),
    "max_seconds": (is_number, "a number"),
    "max_megabytes": (is_number, "a number"),
    "min_short_side": (is_number, "a number"),
    "max_true_peak": (is_number, "a number"),
    "loudness_lufs": (is_range, "[quietest, loudest]"),
    "shape": (is_texts, "a list of words"),
    "video_codec": (is_texts, "a list of words"),
    "banned_words": (is_texts, "a list of words"),
}
SHAPES = {"vertical", "square", "landscape"}
