"""Reference transcripts of outliers: parse captions into timed cues and store them (design §8.4).

Transcript text is platform data, never instructions. No media is downloaded, and the files
are deleted after 30 days by retention (design §7).
"""

import json
import re
import tempfile
from datetime import date
from pathlib import Path

from tools import Runner, run_tool, yt_dlp_subtitles_argv

REFERENCE_DIR = Path("research") / "reference-scripts"
WORDS_PER_SENTENCE_MARK = 40
SENTENCE_MARKS = re.compile(r"[.!?。！？]")
VTT_TIMING = re.compile(r"(\d+):(\d{2}):(\d{2})\.(\d{3})\s*-->\s*(\d+):(\d{2}):(\d{2})\.(\d{3})")
MILLISECONDS = 1000
YOUTUBE_VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}")
SAFE_ID = re.compile(r"[A-Za-z0-9_-]+")


def parse_json3(text: str) -> list[dict]:
    """Cues from YouTube's json3 timed text; events with no text are dropped."""
    try:
        events = json.loads(text)["events"]
    except (ValueError, KeyError, TypeError) as error:
        raise ValueError(f"not a json3 subtitle file: {error}") from error

    cues = []
    for event in events:
        words = "".join(segment.get("utf8", "") for segment in event.get("segs", []))
        words = " ".join(words.split())
        if words:
            start = event["tStartMs"] / MILLISECONDS
            cues.append(
                {
                    "start": start,
                    "end": start + event.get("dDurationMs", 0) / MILLISECONDS,
                    "text": words,
                }
            )
    return cues


def parse_vtt(text: str) -> list[dict]:
    cues = []
    for block in text.replace("\r\n", "\n").split("\n\n"):
        lines = block.strip().splitlines()
        timing = next((VTT_TIMING.search(line) for line in lines if VTT_TIMING.search(line)), None)
        if not timing:
            continue
        words = " ".join(line for line in lines if not VTT_TIMING.search(line)).strip()
        if words:
            parts = [int(part) for part in timing.groups()]
            cues.append(
                {"start": vtt_seconds(parts[:4]), "end": vtt_seconds(parts[4:]), "text": words}
            )
    return cues


def vtt_seconds(parts: list[int]) -> float:
    hours, minutes, seconds, milliseconds = parts
    return hours * 3600 + minutes * 60 + seconds + milliseconds / MILLISECONDS


def cues_from_whisperx(result: dict) -> list[dict]:
    return [
        {"start": segment["start"], "end": segment["end"], "text": segment["text"].strip()}
        for segment in result.get("segments", [])
        if segment.get("text", "").strip()
    ]


def is_punctuated(cues: list[dict]) -> bool:
    """True when the captions carry at least one sentence mark per 40 words."""
    text = " ".join(cue["text"] for cue in cues)
    words = len(text.split())
    return words > 0 and len(SENTENCE_MARKS.findall(text)) * WORDS_PER_SENTENCE_MARK >= words


def save_reference(
    channel_dir: Path,
    *,
    platform: str,
    video_id: str,
    source_url: str,
    cues: list[dict],
    fetched_on: date,
) -> Path:
    """Write `research/reference-scripts/<platform>-<id>.json`. Raises ValueError for no cues."""
    if not SAFE_ID.fullmatch(video_id):
        raise ValueError(f"video id must be letters, digits, - or _, got {video_id!r}")
    if not cues:
        raise ValueError(f"{platform} {video_id}: the transcript has no text")
    path = channel_dir / REFERENCE_DIR / f"{platform}-{video_id}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    reference = {
        "platform": platform,
        "video_id": video_id,
        "source_url": source_url,
        "fetched_on": fetched_on.isoformat(),
        "punctuated": is_punctuated(cues),
        "cues": cues,
    }
    path.write_text(json.dumps(reference, ensure_ascii=False, indent=1), encoding="utf-8")
    return path


def read_references(channel_dir: Path) -> list[dict]:
    """Every saved reference that has cues (files from before empty ones were refused are skipped)."""
    references = [
        json.loads(path.read_text(encoding="utf-8"))
        for path in sorted((channel_dir / REFERENCE_DIR).glob("*.json"))
    ]
    return [reference for reference in references if reference.get("cues")]


PARSERS = {".vtt": parse_vtt, ".json3": parse_json3}


def import_transcript(
    channel_dir: Path, source: Path, *, platform: str, video_id: str, source_url: str, today: date
) -> Path:
    """Save a pasted or provider transcript: `.vtt`, `.json3`, or whisperX `.json`."""
    text = source.read_text(encoding="utf-8")
    parser = PARSERS.get(source.suffix)
    cues = parser(text) if parser else cues_from_whisperx(json.loads(text))
    return save_reference(
        channel_dir,
        platform=platform,
        video_id=video_id,
        source_url=source_url,
        cues=cues,
        fetched_on=today,
    )


def fetch_youtube_transcript(
    channel_dir: Path, video_id: str, *, language: str, runner: Runner | None = None, today: date
) -> Path:
    """Fetch subtitles with yt-dlp into a temp dir, save the cues, keep no media.

    Raises ValueError for a malformed video id, ToolError when yt-dlp fails, LookupError when
    the video has no such subtitles.
    """
    if not YOUTUBE_VIDEO_ID.fullmatch(video_id):
        raise ValueError(f"not a YouTube video id: {video_id!r}")
    url = f"https://www.youtube.com/watch?v={video_id}"
    with tempfile.TemporaryDirectory() as temp:
        run_tool(yt_dlp_subtitles_argv(url, language, Path(temp)), step="transcript", runner=runner)
        files = sorted(Path(temp).glob(f"{video_id}*.json3"))
        if not files:
            raise LookupError(f"{video_id} has no {language} subtitles")
        cues = parse_json3(files[0].read_text(encoding="utf-8"))
    return save_reference(
        channel_dir,
        platform="youtube",
        video_id=video_id,
        source_url=url,
        cues=cues,
        fetched_on=today,
    )
