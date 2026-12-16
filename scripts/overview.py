"""Every channel on one page: what posts next, what waits on the owner, and what is overdue."""

from datetime import datetime, timedelta
from pathlib import Path

import approval_queue
import ideas
from auth import last_auth
from brake import brake_status
from channel_profile import VIDEO_PLATFORMS, credentials_dir, load_channel_profile
from channel_status import channel_status
from doctor import TESTING_TOKEN_LIFETIME
from lessons import lessons_due, read_lessons
from metrics import latest_records
from platform_rules import rules_to_recheck
from published import is_published, read_record
from script_process import PHRASE_WORDS, phrases, words
from snapshot import format_instant, parse_instant, read_snapshots
from weekly_review import published_videos

CALENDAR_DAYS = 14
OPEN_IDEAS = ("proposed", "approved", "ready")


def overview(root: Path, channels: list[Path], *, now: datetime) -> dict:
    profiles = {channel_md: load_channel_profile(channel_md) for channel_md in channels}
    planned = [post for channel_md in channels for post in planned_posts(channel_md.parent, now)]
    planned.sort(key=lambda post: (post["date"], post["channel"]))
    return {
        "channels": [channel_row(root, path, profiles[path], now) for path in channels],
        "calendar": planned,
        "clashes": clashes(planned),
        "rules_to_recheck": rules_to_recheck(
            {"common", *(profile["platform"] for profile in profiles.values())}, now.date()
        ),
    }


def channel_row(root: Path, channel_md: Path, profile: dict, now: datetime) -> dict:
    channel_dir, status = channel_md.parent, channel_status(channel_md)
    has_videos = profile["platform"] in VIDEO_PLATFORMS
    posts = published_videos(channel_dir, profile["platform"], now) if has_videos else []
    coming = planned_posts(channel_dir, now)
    return {
        "channel": status["channel"],
        "platform": profile["platform"],
        "launch_phase": status["launch_phase"],
        "pending_approvals": sum(status["pending"].values()),
        "next_post": coming[0] if coming else None,
        "overdue_ideas": overdue_ideas(channel_dir, now),
        "live_posts": len(posts),
        "last_post": last_post(channel_dir, posts[-1]) if posts else None,
        "lessons_due": lessons_due(channel_dir, profile["platform"], now=now) if posts else [],
        "go_live_unknown": go_live_unknown(channel_dir),
        "sign_in_expires": sign_in_expiry(channel_dir, profile),
        "brake": brake_status(root, profile["id"]),
    }


def last_post(channel_dir: Path, record: dict) -> dict:
    """The newest post with its last known views; `views` is None when nothing measured them."""
    snapshots = read_snapshots(sorted((channel_dir / "analytics" / "snapshots").glob("*.jsonl")))
    measured = latest_records(snapshots).get(str(record.get("video_id")))
    noted = [
        lesson["views"]
        for lesson in read_lessons(channel_dir)
        if lesson["idea_id"] == record["idea_id"]
    ]
    return {
        "idea_id": record["idea_id"],
        "go_live_at": record["go_live_at"],
        "views": measured["views"] if measured else noted[-1] if noted else None,
    }


def go_live_unknown(channel_dir: Path) -> list[str]:
    """Uploaded ideas with no go-live time: comment passes, lessons and reviews skip them."""
    records = map(read_record, sorted((channel_dir / "published").glob("*.yaml")))
    return [
        record["idea_id"]
        for record in records
        if record.get("status") == "published" and not record.get("go_live_at")
    ]


def sign_in_expiry(channel_dir: Path, profile: dict) -> str | None:
    """When a YouTube sign-in of an app still in Testing runs out; None when that is not known."""
    testing = (profile.get("youtube") or {}).get("oauth_testing", True)
    if profile["platform"] != "youtube" or not testing:
        return None
    signed_in = last_auth(credentials_dir(profile["credentials"], channel_dir), "youtube")
    return format_instant(signed_in + TESTING_TOKEN_LIFETIME) if signed_in else None


def overdue_ideas(channel_dir: Path, now: datetime) -> list[str]:
    today = local_day(now)
    return [
        idea["id"]
        for idea in ideas.list_ideas(channel_dir)
        if is_open(channel_dir, idea) and idea["target_date"] < today
    ]


def is_open(channel_dir: Path, idea: dict) -> bool:
    """Version 0.1.0 left the idea of a live video open, so the publish record decides."""
    return idea["status"] in OPEN_IDEAS and not is_published(channel_dir, idea["id"])


def planned_posts(channel_dir: Path, now: datetime) -> list[dict]:
    """Open ideas and queued posts dated in the next two weeks, soonest first."""
    queued = {
        item["payload"]["idea_id"]: item
        for item in approval_queue.items(channel_dir, kind="publish")
        if item["status"] in ("pending", "approved") and (item.get("payload") or {}).get("idea_id")
    }
    dated = {
        idea["id"]: {"date": idea["target_date"], "title": idea["title"], "status": idea["status"]}
        for idea in ideas.list_ideas(channel_dir)
        if is_open(channel_dir, idea)
    }
    for idea_id, item in queued.items():
        package = item["payload"].get("package") or {}
        planned = dated.get(idea_id, {})
        date = package.get("publish_at") or planned.get("date")
        if date:
            title = planned.get("title") or package.get("title") or package.get("caption")
            dated[idea_id] = {"date": date, "title": title, "status": f"queued, {item['status']}"}
    last_day = local_day(now + timedelta(days=CALENDAR_DAYS))
    posts = [
        {"channel": channel_dir.name, "idea_id": idea_id, **post}
        for idea_id, post in dated.items()
        if local_day(now) <= day(post["date"]) <= last_day
    ]
    return sorted(posts, key=lambda post: post["date"])


def day(date: str) -> str:
    return local_day(parse_instant(date)) if "T" in date else date


def local_day(instant: datetime) -> str:
    """The owner plans by their own calendar, which UTC trails by hours in Vietnam."""
    return instant.astimezone().date().isoformat()


def clashes(planned: list[dict]) -> list[str]:
    """Two posts on one channel the same day, or two titles that share a phrase.

    The same idea id on two channels is one shared video, so it is not a clash.
    """
    found = []
    for at, post in enumerate(planned):
        for other in planned[at + 1 :]:
            if post["idea_id"] == other["idea_id"]:
                continue
            pair = f"{post['channel']} {post['idea_id']} and {other['channel']} {other['idea_id']}"
            if post["channel"] == other["channel"] and day(post["date"]) == day(other["date"]):
                found.append(f"same day: {pair}")
            if set(title_phrases(post)) & set(title_phrases(other)):
                found.append(f"same topic: {pair}")
    return found


def title_phrases(post: dict) -> list[tuple[str, ...]]:
    return phrases(words(post["title"] or ""), PHRASE_WORDS)
