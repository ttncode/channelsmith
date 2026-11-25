"""The publish log: `published/<idea-id>.yaml` per post and `published/publish-log.md` (design §8.6).

The go-live time triggers the early comment passes (design §5.1, phase 5).
"""

from datetime import datetime
from pathlib import Path

import approval_queue
import yaml
from snapshot import format_instant

LOG = "publish-log.md"
OWNER_POSTED_FROM = ("packaged", "inboxed")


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
    return path


def record_owner_post(
    channel_dir: Path, idea_id: str, *, url: str, video_id: str, now: datetime
) -> Path:
    """The owner posted a packaged or inboxed TikTok: record its URL, id and go-live time.

    Raises LookupError when the idea was never packaged or published.
    """
    path = channel_dir / "published" / f"{idea_id}.yaml"
    if not path.is_file():
        raise LookupError(f"no publish record for {idea_id}: package or publish it first")
    record = read_record(path)
    if record.get("status") not in OWNER_POSTED_FROM:
        raise ValueError(
            f"{idea_id} is {record.get('status')}: only packaged or inboxed posts are recorded"
        )
    mark_queue_item_posted(channel_dir, idea_id, url=url, now=now)
    details = {"url": url, "video_id": video_id, "go_live_at": format_instant(now)}
    return record_publication(
        channel_dir,
        idea_id,
        platform=record["platform"],
        status="published",
        details=details,
        now=now,
    )


def mark_queue_item_posted(channel_dir: Path, idea_id: str, *, url: str, now: datetime) -> None:
    for item in approval_queue.items(channel_dir, kind="publish"):
        if (item.get("payload") or {}).get("idea_id") == idea_id and item[
            "status"
        ] in OWNER_POSTED_FROM:
            approval_queue.mark_posted(Path(item["path"]), url=url, now=now)


def read_record(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}
