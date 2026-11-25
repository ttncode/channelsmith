"""`analyze`: pull the owner's YouTube Analytics into `analytics/` and flag drop-offs (design §8.8).

`pull_week` writes `analytics/youtube-<week>.json` and the retention curve of each long video
live for 7 days or more (`analytics/retention/<video_id>.csv`, fetched once). `write_dropoffs`
writes `analytics/dropoffs-<week>.md` for the curves no earlier report covered, one empty
`label:` line per drop for the analyze skill to fill.
"""

import csv
import json
import re
import wave
from datetime import datetime, timedelta
from pathlib import Path

from dropoffs import find_dropoffs, median_curve
from package import format_timestamp
from script_format import parse_script
from snapshot import parse_instant
from weekly_review import published_videos, week_period
from youtube_analytics import VIDEO_ID

CURVE_AGE = timedelta(days=7)
CURVE_COLUMNS = ("elapsedVideoTimeRatio", "audienceWatchRatio", "relativeRetentionPerformance")
NO_LABEL = "  label:"
WAITING = "Waiting (judged on a later run):"
IDEA_ID = re.compile(r"\d{4}-\d{2}-\d{2}-[a-z0-9][a-z0-9-]*")


def pull_week(channel_dir: Path, client, *, week: str, now: datetime) -> dict:
    start, end = week_period(week)
    analytics = channel_dir / "analytics"
    analytics.mkdir(parents=True, exist_ok=True)
    data = {
        "week": week,
        "period": {"start": start.isoformat(), "end": end.isoformat()},
        "videos": client.video_stats(start, end),
        "traffic": client.traffic_sources(start, end),
        "countries": client.countries(start, end),
    }
    path = analytics / f"youtube-{week}.json"
    path.write_text(json.dumps(data, indent=1), encoding="utf-8")
    return {"file": str(path), **pull_curves(channel_dir, client, now)}


def pull_curves(channel_dir: Path, client, now: datetime) -> dict:
    written, skipped = [], []
    for record in published_videos(channel_dir, "youtube", now):
        video_id = str(record.get("video_id"))
        reason = curve_skip_reason(channel_dir, record, now)
        if reason:
            skipped.append({"video_id": video_id, "reason": reason})
            continue
        path = curve_path(channel_dir, video_id)
        if path.is_file():
            continue
        rows = client.retention_curve(video_id)
        if not rows:
            skipped.append({"video_id": video_id, "reason": "no retention data yet"})
            continue
        write_curve(path, rows)
        written.append(str(path))
    return {"retention": written, "skipped": skipped}


def curve_skip_reason(channel_dir: Path, record: dict, now: datetime) -> str | None:
    if not VIDEO_ID.fullmatch(str(record.get("video_id"))):
        return "not a YouTube video id"
    if not IDEA_ID.fullmatch(str(record.get("idea_id"))):
        return "no idea id in its publish record"
    video_format = script_format(channel_dir, record["idea_id"])
    if video_format != "long":
        return (
            "short: loops inflate the curve (open question 10)"
            if video_format
            else "no script.md to tell its format"
        )
    if now - parse_instant(str(record["go_live_at"])) < CURVE_AGE:
        return "live under 7 days"
    return None


def script_format(channel_dir: Path, idea_id: str) -> str | None:
    script = read_script(channel_dir, idea_id)
    return script["format"] if script else None


def read_script(channel_dir: Path, idea_id: str) -> dict | None:
    path = channel_dir / "scripts" / idea_id / "script.md"
    try:
        return parse_script(path) if path.is_file() else None
    except ValueError:
        return None


def curve_path(channel_dir: Path, video_id: str) -> Path:
    return channel_dir / "analytics" / "retention" / f"{video_id}.csv"


def write_curve(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=CURVE_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def read_curve(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def write_dropoffs(channel_dir: Path, *, week: str, now: datetime) -> dict:
    """Add the curves no report covered yet to `dropoffs-<week>.md`, keeping what it holds.

    A curve that cannot be judged yet (too few other curves, no render duration) is listed as
    waiting, without a `## ` heading, so a later run judges it.
    """
    week_period(week)
    analytics = channel_dir / "analytics"
    path = analytics / f"dropoffs-{week}.md"
    ideas = {
        str(record.get("video_id")): record["idea_id"]
        for record in published_videos(channel_dir, "youtube", now)
        if IDEA_ID.fullmatch(str(record.get("idea_id")))
    }
    curves = {
        csv_path.stem: read_curve(csv_path)
        for csv_path in sorted((analytics / "retention").glob("*.csv"))
        if csv_path.stem in ideas
    }
    covered = reported_videos(analytics)
    sections, waiting = [], []
    for video_id in curves:
        if video_id in covered:
            continue
        section, reason = video_section(channel_dir, video_id, ideas[video_id], curves)
        if section:
            sections.append(section)
        else:
            waiting.append({"video_id": video_id, "reason": reason})
    if sections or waiting or path.is_file():
        write_report(path, week, sections, waiting)
    return {
        "file": str(path) if path.is_file() else None,
        "videos": len(sections),
        "waiting": waiting,
    }


def reported_videos(analytics: Path) -> set[str]:
    """Video ids with a `## ` section in any drop-off report."""
    return {
        line[3:].split()[0]
        for report in analytics.glob("dropoffs-*.md")
        for line in report.read_text(encoding="utf-8").splitlines()
        if line.startswith("## ") and line[3:].split()
    }


def write_report(path: Path, week: str, sections: list[str], waiting: list[dict]) -> None:
    """Keep every section already written (and its labels), add the new ones, list the waiting."""
    kept = (
        path.read_text(encoding="utf-8").split(WAITING, 1)[0].rstrip("\n")
        if path.is_file()
        else f"# Drop-offs {week}"
    )
    parts = [kept, *sections]
    if waiting:
        parts.append(
            WAITING
            + "\n"
            + "".join(f"- {item['video_id']}: {item['reason']}\n" for item in waiting)
        )
    path.write_text("\n\n".join(part.rstrip("\n") for part in parts) + "\n", encoding="utf-8")


def video_section(
    channel_dir: Path, video_id: str, idea_id: str, curves: dict
) -> tuple[str | None, str | None]:
    """The video's section, or None and why it must wait."""
    others = [rows for other, rows in curves.items() if other != video_id]
    baseline = median_curve(others)
    if baseline is None:
        return None, "fewer than 3 other long videos with a curve"
    render_dir = channel_dir / "renders" / idea_id
    measure = read_measure(render_dir / "measure.json")
    if not measure.get("duration_s"):
        return None, "no readable duration in measure.json"
    script = read_script(channel_dir, idea_id) or {"beats": []}
    report = find_dropoffs(
        curves[video_id],
        baseline,
        duration_s=measure["duration_s"],
        beats=rendered_beats(script["beats"], render_dir),
        measure=measure,
    )
    lines = [f"## {video_id} {idea_id}", ""]
    lines += [drop_line(drop) for drop in report["drops"]] or [
        "No drop beyond the channel's median."
    ]
    return "\n".join(lines) + "\n", None


def read_measure(path: Path) -> dict:
    try:
        measure = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    except ValueError:
        return {}
    return measure if isinstance(measure, dict) else {}


def rendered_beats(beats: list[dict], render_dir: Path) -> list[dict]:
    """Beats with `start_s` from the spoken audio (`audio/beat-N.wav`) when every spoken beat has
    one; the script's planned `time` cells otherwise."""
    durations = [
        spoken_seconds(render_dir / "audio" / f"beat-{beat['index']}.wav")
        if beat.get("voiceover")
        else 0.0
        for beat in beats
    ]
    if any(duration is None for duration in durations):
        return beats
    starts = [sum(durations[:index]) for index in range(len(beats))]
    return [{**beat, "start_s": round(start, 2)} for beat, start in zip(beats, starts, strict=True)]


def spoken_seconds(path: Path) -> float | None:
    if not path.is_file():
        return None
    try:
        with wave.open(str(path), "rb") as audio:
            return audio.getnframes() / audio.getframerate()
    except (wave.Error, EOFError):
        return None


def drop_line(drop: dict) -> str:
    beat = drop["beat"] or {}
    events = "; ".join(
        f"{event['kind']} {event['start']}–{event['end']} s" for event in drop["events"]
    )
    where = (
        f"beat {beat.get('index')} “{beat.get('voiceover')}”" if beat else "before the first beat"
    )
    return (
        f"- {format_timestamp(drop['at_s'])} {where} — fell {drop['fall']} vs median {drop['median_fall']}"
        f"{'; ' + events if events else ''}\n{NO_LABEL}"
    )
