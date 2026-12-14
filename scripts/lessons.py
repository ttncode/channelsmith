"""The learning loop: 48 hours and 28 days after a post, note what its hook, topic and length did.

`analytics/lessons.yaml` is read before the next brief. Views are typed from Studio or taken
from a snapshot; they are never estimated.
"""

from datetime import datetime, timedelta
from pathlib import Path

import yaml
from ideas import find_idea
from script_process import BRIEF_FILE, read_mapping
from snapshot import format_instant, parse_instant
from weekly_review import published_videos

LESSONS = Path("analytics") / "lessons.yaml"
STAGES = {"48h": timedelta(hours=48), "28d": timedelta(days=28)}


def read_lessons(channel_dir: Path) -> list[dict]:
    path = channel_dir / LESSONS
    return (yaml.safe_load(path.read_text(encoding="utf-8")) or []) if path.is_file() else []


def lessons_due(channel_dir: Path, platform: str, *, now: datetime) -> list[dict]:
    """Live posts old enough for a stage they have no lesson for; a late post owes only 28d."""
    done = {(lesson["idea_id"], lesson["stage"]) for lesson in read_lessons(channel_dir)}
    due = []
    for record in published_videos(channel_dir, platform, now):
        age = now - parse_instant(str(record["go_live_at"]))
        reached = [stage for stage, after in STAGES.items() if age >= after]
        if reached and (record["idea_id"], reached[-1]) not in done:
            due.append(
                {"idea_id": record["idea_id"], "stage": reached[-1], "url": record.get("url")}
            )
    return due


def record_lesson(
    channel_dir: Path,
    platform: str,
    idea_id: str,
    *,
    stage: str,
    views: int,
    lesson: str,
    now: datetime,
) -> dict:
    """Append one lesson with the post's own facts. Raises LookupError for a post not live."""
    posts = {record["idea_id"]: record for record in published_videos(channel_dir, platform, now)}
    if idea_id not in posts:
        raise LookupError(f"{idea_id} is not live on this channel: record its post first")
    if views < 0 or not lesson.strip():
        raise ValueError("a lesson needs views of 0 or more and what you learned")
    entry = {
        "idea_id": idea_id,
        "stage": stage,
        "views": views,
        "hook": chosen_hook(channel_dir / "videos" / idea_id),
        "topic": (find_idea(channel_dir, idea_id) or {}).get("title"),
        "duration_s": posts[idea_id].get("duration_s"),
        "lesson": lesson.strip(),
        "recorded_at": format_instant(now),
    }
    kept = [
        old
        for old in read_lessons(channel_dir)
        if (old["idea_id"], old["stage"]) != (idea_id, stage)
    ]
    path = channel_dir / LESSONS
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        yaml.safe_dump([*kept, entry], sort_keys=False, allow_unicode=True), encoding="utf-8"
    )
    return entry


def chosen_hook(video_dir: Path) -> str | None:
    if not (video_dir / BRIEF_FILE).is_file():
        return None
    brief = read_mapping(video_dir / BRIEF_FILE)
    hooks, chosen = brief.get("hooks") or [], brief.get("hook")
    return hooks[chosen - 1] if isinstance(chosen, int) and 1 <= chosen <= len(hooks) else None
