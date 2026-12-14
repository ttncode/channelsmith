"""Deterministic channel metrics: outlier score, VPH, VSR, likes per 1k, cadence (design §8.2).

Every number the plugin reports comes from here, never from the LLM (principle 5).
"""

import csv
import itertools
import statistics
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

from snapshot import parse_instant

SHORT_MAX_SECONDS = 180
NOTABLE = 3.0
STUDY = 5.0
MIN_PEERS = 5
PEER_WINDOW = 30
BOUGHT_TRAFFIC_LIKES_PER_1K = 1.5
CADENCE_WINDOW = timedelta(days=28)
SECONDS_PER_HOUR = 3600
SECONDS_PER_DAY = 86_400
OUTLIER_COLUMNS = (
    "video_id",
    "channel_id",
    "channel_handle",
    "subscribers",
    "format",
    "age_hours",
    "views",
    "score",
    "peers",
    "age_matched",
    "level",
    "reason",
    "vph",
    "vsr",
    "likes_per_1k",
    "possibly_bought",
    "title",
    "url",
    "published_at",
    "duration_s",
)


def video_format(duration_s: int) -> str:
    """A video of 180 s or less is a Short (design §6.1)."""
    return "short" if duration_s <= SHORT_MAX_SECONDS else "long"


def views_at_age(
    observations: list[tuple[float, int]], age_hours: float
) -> tuple[float | None, bool]:
    """Return (views at `age_hours`, exact) from (age_hours, views) points sorted by age.

    Between two points the views are interpolated (exact). Before the first point they are
    scaled linearly from (0, 0), an estimate. After the last point they are unknown (None).
    """
    first_age, first_views = observations[0]
    if age_hours == first_age:
        return float(first_views), True
    if age_hours < first_age:
        return first_views * age_hours / first_age, False

    for (start_age, start_views), (end_age, end_views) in itertools.pairwise(observations):
        if start_age < end_age and start_age <= age_hours <= end_age:
            share = (age_hours - start_age) / (end_age - start_age)
            return start_views + share * (end_views - start_views), True
    return None, False


def outlier_scores(records: list[dict]) -> list[dict]:
    """Score each video's latest views against the median of its channel's recent uploads.

    Peers are the 30 most recent other uploads of the same channel, format and viewCount epoch,
    compared at the video's age. Fewer than 5 comparable peers gives no score.
    """
    latest = latest_records(records)
    histories = observation_histories(records)
    hourly_views = views_per_hour(records)

    return [
        {**score_video(record, latest, histories), **video_rates(record, hourly_views)}
        for record in latest.values()
    ]


def latest_records(records: list[dict]) -> dict[str, dict]:
    latest: dict[str, dict] = {}
    for record in records:
        current = latest.get(record["video_id"])
        if current is None or record["fetched_at"] > current["fetched_at"]:
            latest[record["video_id"]] = record
    return latest


def observation_histories(records: list[dict]) -> dict[tuple[str, str], list[tuple[float, int]]]:
    histories: dict[tuple[str, str], list[tuple[float, int]]] = defaultdict(list)
    for record in records:
        key = (record["video_id"], record["view_definition_epoch"])
        histories[key].append((age_hours(record), record["views"]))
    return {key: sorted(points) for key, points in histories.items()}


def age_hours(record: dict) -> float:
    age = parse_instant(record["fetched_at"]) - parse_instant(record["published_at"])
    return age.total_seconds() / SECONDS_PER_HOUR


def score_video(record: dict, latest: dict[str, dict], histories: dict) -> dict:
    age = age_hours(record)
    peer_views = []
    all_exact = True
    for peer in recent_peers(record, latest):
        history = histories.get((peer["video_id"], record["view_definition_epoch"]))
        views, exact = views_at_age(history, age) if history else (None, False)
        if views is not None:
            peer_views.append(views)
            all_exact = all_exact and exact

    result = {
        "video_id": record["video_id"],
        "channel_id": record["channel_id"],
        "channel_handle": record["channel_handle"],
        "subscribers": record["subscribers"],
        "format": video_format(record["duration_s"]),
        "age_hours": round(age, 1),
        "views": record["views"],
        "score": None,
        "peers": len(peer_views),
        "age_matched": None,
        "level": None,
        "reason": None,
        "title": record["title"],
        "url": video_url(record),
        "published_at": record["published_at"],
        "duration_s": record["duration_s"],
    }
    rating = rate(record["views"], peer_views)
    if "score" in rating:
        rating["age_matched"] = "exact" if all_exact else "estimated"
    return {**result, **rating}


def video_url(record: dict) -> str | None:
    video_id = record["video_id"]
    if record["platform"] == "youtube":
        return f"https://youtu.be/{video_id}"
    if record["platform"] == "tiktok":
        return f"https://www.tiktok.com/@{record['channel_handle'].lstrip('@')}/video/{video_id}"
    return None


def video_rates(record: dict, hourly_views: dict[str, float]) -> dict:
    return {
        "vph": hourly_views.get(record["video_id"]),
        "vsr": views_per_subscriber(record["views"], record["subscribers"]),
        "likes_per_1k": likes_per_1k(record["likes"], record["views"]),
        "possibly_bought": is_possibly_bought(record["likes"], record["views"]),
    }


def recent_peers(record: dict, latest: dict[str, dict]) -> list[dict]:
    peers = [
        other
        for other in latest.values()
        if other["video_id"] != record["video_id"]
        and other["channel_id"] == record["channel_id"]
        and video_format(other["duration_s"]) == video_format(record["duration_s"])
    ]
    peers.sort(key=lambda other: parse_instant(other["published_at"]), reverse=True)
    return peers[:PEER_WINDOW]


def rate(views: int, peer_views: list[float]) -> dict:
    if len(peer_views) < MIN_PEERS:
        return {"reason": "few-peers"}

    median = statistics.median(peer_views)
    if median == 0:
        return {"reason": "zero-median"}

    score = views / median
    level = "study" if score >= STUDY else "notable" if score >= NOTABLE else None
    return {"score": round(score, 3), "level": level}


def views_per_hour(records: list[dict]) -> dict[str, float]:
    """Return VPH per video from its two latest snapshots in the same epoch."""
    by_video: dict[str, list[dict]] = defaultdict(list)
    for record in records:
        by_video[record["video_id"]].append(record)

    rates = {}
    for video_id, snapshots in by_video.items():
        snapshots.sort(key=lambda record: record["fetched_at"])
        if (
            len(snapshots) < 2
            or snapshots[-1]["view_definition_epoch"] != snapshots[-2]["view_definition_epoch"]
        ):
            continue
        hours = age_hours(snapshots[-1]) - age_hours(snapshots[-2])
        if hours > 0:
            rates[video_id] = (snapshots[-1]["views"] - snapshots[-2]["views"]) / hours
    return rates


def views_per_subscriber(views: int, subscribers: int | None) -> float | None:
    """VSR; None when the subscriber count is hidden or zero."""
    return views / subscribers if subscribers else None


def likes_per_1k(likes: int | None, views: int) -> float | None:
    """Likes per 1,000 views; None when likes are hidden or there are no views."""
    if likes is None or views == 0:
        return None
    return likes * 1000 / views


def is_possibly_bought(likes: int | None, views: int) -> bool:
    """Under 1.5 likes per 1k views is flagged as possible bought traffic (design §8.2)."""
    rate_per_1k = likes_per_1k(likes, views)
    return rate_per_1k is not None and rate_per_1k < BOUGHT_TRAFFIC_LIKES_PER_1K


def cadence(published_at: list[datetime], now: datetime) -> dict:
    """Uploads per week over the last 28 days, and the median gap in days between uploads."""
    published = [instant for instant in published_at if instant <= now]
    recent = [instant for instant in published if now - instant <= CADENCE_WINDOW]
    ordered = sorted(published)
    gaps = [
        (later - earlier).total_seconds() / SECONDS_PER_DAY
        for earlier, later in itertools.pairwise(ordered)
    ]
    return {
        "uploads_per_week": len(recent) / (CADENCE_WINDOW.days / 7),
        "median_gap_days": statistics.median(gaps) if gaps else None,
    }


def write_outliers_csv(path: Path, scores: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=OUTLIER_COLUMNS)
        writer.writeheader()
        writer.writerows(scores)
