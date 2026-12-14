"""The publish log: `published/<idea-id>.yaml` per post and `published/publish-log.md` (design §8.6).

The go-live time triggers the early comment passes (design §5.1, phase 5).
"""

from datetime import datetime
from pathlib import Path

import approval_queue
import ideas
import yaml
from snapshot import format_instant

LOG = "publish-log.md"


def record_publication(
    channel_dir: Path, idea_id: str, *, platform: str, status: str, details: dict, now: datetime
) -> Path:
    """Write or update the idea's record and append one log line; returns the record path."""
    folder = channel_dir / "published"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{idea_id}.yaml"
    record = read_record(path) if path.is_file() else {"idea_id": idea_id, "platform": platform}
    record.update(details, status=status, updated_at=format_instant(now))
    path.write_text(yaml.safe_dump(record, sort_keys=False, allow_unicode=True), encoding="utf-8")

    where = details.get("url") or details.get("package") or details.get("publish_id") or ""
    with (folder / LOG).open("a", encoding="utf-8") as log:
        log.write(f"- {format_instant(now)} {platform} {idea_id} {status} {where}\n")
    if status == "published":
        ideas.mark_published(channel_dir, idea_id)
    return path


def record_owner_post(
    channel_dir: Path,
    idea_id: str,
    *,
    platform: str,
    url: str,
    video_id: str,
    now: datetime,
    published_at: datetime | None = None,
    duration_s: float | None = None,
    sha256: str | None = None,
) -> Path:
    """The owner posted this video themselves: record its URL, id and go-live time.

    `published_at` is when it went live (default: now). Recording the same video id again
    corrects an earlier record. Raises LookupError when the channel has neither a record nor a
    `videos/<idea-id>/` folder for the idea, ValueError for a go-live time in the future or an
    idea already published as another video.
    """
    path = channel_dir / "published" / f"{idea_id}.yaml"
    if not path.is_file() and not (channel_dir / "videos" / idea_id).is_dir():
        raise LookupError(f"no publish record and no videos/{idea_id}/ folder: check the idea id")
    if published_at and published_at > now:
        raise ValueError(f"--published-at {format_instant(published_at)} is in the future")
    record = read_record(path) if path.is_file() else {}
    if record.get("status") == "published" and str(record.get("video_id")) != video_id:
        raise ValueError(f"{idea_id} is already published as {record.get('video_id')}")

    go_live_at = format_instant(published_at) if published_at else record.get("go_live_at")
    details = {"url": url, "video_id": video_id, "go_live_at": go_live_at or format_instant(now)}
    if duration_s and "duration_s" not in record:
        details["duration_s"] = duration_s
    if sha256 and "sha256" not in record:
        details["sha256"] = sha256
    mark_queue_item_posted(channel_dir, idea_id, url=url, now=now)
    return record_publication(
        channel_dir,
        idea_id,
        platform=record.get("platform", platform),
        status="published",
        details=details,
        now=now,
    )


def mark_queue_item_posted(channel_dir: Path, idea_id: str, *, url: str, now: datetime) -> None:
    for item in approval_queue.items(channel_dir, kind="publish"):
        if (item.get("payload") or {}).get("idea_id") == idea_id and item[
            "status"
        ] in approval_queue.OWNER_POSTABLE:
            approval_queue.mark_posted(Path(item["path"]), url=url, now=now)


def is_published(channel_dir: Path, idea_id: str) -> bool:
    path = channel_dir / "published" / f"{idea_id}.yaml"
    return path.is_file() and read_record(path).get("status") == "published"


def read_record(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}
