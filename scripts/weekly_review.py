"""The weekly review's numbers (design §8.8 step 3); the analyze skill writes the prose under them.

Reads what `analyze pull` and the owner's TikTok export left in `analytics/`, the publish records
and the own-channel snapshots. Every figure is computed here; nothing is estimated by the LLM.
"""

import csv
import json
import re
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from statistics import mean, median

import yaml
from channel_profile import VIDEO_PLATFORMS
from metrics import latest_records, outlier_scores
from snapshot import parse_instant, read_snapshots
from tiktok_export import REWARDS_COUNTRIES, read_countries, read_videos, rewards_share
from youtube_analytics import VIDEO_ID

WEEK = re.compile(r"(\d{4})-W(\d{2})")
NUMBERS_END = "<!-- numbers end -->"
SHOWN = 3
LEARNING_MIN = 3
UPLOAD_TARGET = 10
VIEWS_TARGET = 1000
RETENTION_TARGET = 0.5
DAY_30, DAY_60 = timedelta(days=30), timedelta(days=60)
NOT_AVAILABLE = {
    "youtube": ["CTR and impressions: only in the YouTube Reporting API, which is not built"],
    "tiktok": ["retention curve, traffic source: in TikTok Studio only (open question 3)"],
}


def weekly_review(channel_dir: Path, *, week: str, platform: str, now: datetime) -> dict:
    """KPIs against the §8.1 targets, top and bottom videos, outliers, drop labels, reach."""
    if platform not in VIDEO_PLATFORMS:
        raise ValueError(f"{platform} channels have no videos to review")
    if platform not in NOT_AVAILABLE:
        raise ValueError(f"no {platform} numbers reach this plugin: note views with `lessons add`")
    _, sunday = week_period(week)
    cutoff = min(now, datetime.combine(sunday, time.max, tzinfo=UTC))
    analytics = channel_dir / "analytics"
    published = published_videos(channel_dir, platform, cutoff)
    videos = week_videos(analytics, week, platform, published)
    labels = drop_labels(analytics)
    outliers = own_outliers(channel_dir)
    ranked = sorted(videos, key=lambda video: video["views"], reverse=True)
    views = [video["views"] for video in videos] + lifetime_views(channel_dir)
    return {
        "week": week,
        "platform": platform,
        "kpis": kpis(published, views, retention_scores(analytics, published), outliers),
        "top": ranked[:SHOWN],
        "bottom": ranked[max(SHOWN, len(ranked) - SHOWN) :],
        "outliers": outliers,
        "drop_labels": labels,
        "learning_candidates": new_learnings(channel_dir, labels),
        "rewards_share": reach(analytics, week, platform),
        "not_available": NOT_AVAILABLE[platform],
    }


def week_period(week: str) -> tuple[date, date]:
    """Monday and Sunday of an ISO week `YYYY-Www`. Raises ValueError otherwise."""
    match = WEEK.fullmatch(week)
    if not match:
        raise ValueError(f"week must be YYYY-Www, got {week!r}")
    monday = date.fromisocalendar(int(match.group(1)), int(match.group(2)), 1)
    return monday, monday + timedelta(days=6)


def published_videos(channel_dir: Path, platform: str, now: datetime) -> list[dict]:
    """Live posts on `platform`, oldest first."""
    records = [
        yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        for path in sorted((channel_dir / "published").glob("*.yaml"))
    ]
    live = [
        record
        for record in records
        if record.get("platform") == platform
        and record.get("status") == "published"
        and record.get("go_live_at")
        and parse_instant(str(record["go_live_at"])) <= now
    ]
    return sorted(live, key=lambda record: parse_instant(str(record["go_live_at"])))


def week_videos(analytics: Path, week: str, platform: str, published: list[dict]) -> list[dict]:
    if platform == "tiktok":
        export = analytics / "tiktok-export" / f"videos-{week}.csv"
        return read_videos(export) if export.is_file() else []
    path = analytics / f"youtube-{week}.json"
    if not path.is_file():
        return []
    ideas = {str(record.get("video_id")): record["idea_id"] for record in published}
    rows = json.loads(path.read_text(encoding="utf-8")).get("videos", [])
    return [youtube_row(row, ideas) for row in rows]


def youtube_row(row: dict, ideas: dict[str, str]) -> dict:
    is_short = row.get("creatorContentType") == "SHORTS"
    result = {
        "video_id": row["video"],
        "idea_id": ideas.get(row["video"]),
        "format": "short" if is_short else "long",
        "views": row["views"],
        "average_view_percentage": row.get("averageViewPercentage"),
        "subscribers_net": row.get("subscribersGained", 0) - row.get("subscribersLost", 0),
    }
    if is_short and row["views"]:
        # Stand-in for Studio's "stayed to watch", which the API does not offer (open question 10).
        result["engaged_share"] = round(row.get("engagedViews", 0) / row["views"], 2)
    return result


def retention_scores(analytics: Path, published: list[dict]) -> list[float]:
    """Mean relativeRetentionPerformance of each published video with a retention curve."""
    scores = []
    for record in published:
        video_id = str(record.get("video_id"))
        path = analytics / "retention" / f"{video_id}.csv"
        if VIDEO_ID.fullmatch(video_id) and path.is_file():
            with path.open(encoding="utf-8", newline="") as file:
                cells = [row.get("relativeRetentionPerformance") for row in csv.DictReader(file)]
            values = [float(cell) for cell in cells if cell not in (None, "")]
            scores += [mean(values)] if values else []
    return scores


def new_learnings(channel_dir: Path, labels: dict[str, list[str]]) -> list[str]:
    """Labels seen in 3+ videos that `learnings.md` does not mention yet."""
    learnings = channel_dir / "learnings.md"
    kept = learnings.read_text(encoding="utf-8").lower() if learnings.is_file() else ""
    return sorted(
        label for label, ids in labels.items() if len(ids) >= LEARNING_MIN and label not in kept
    )


def kpis(
    published: list[dict], views: list[int], scores: list[float], outliers: list
) -> list[dict]:
    """§8.1 early KPIs. Uploads count only those live by day 30 after the first go-live."""
    launch = parse_instant(str(published[0]["go_live_at"])) if published else None
    due_30 = (launch + DAY_30).date().isoformat() if launch else None
    due_60 = (launch + DAY_60).date().isoformat() if launch else None
    uploads = (
        sum(
            1 for record in published if parse_instant(str(record["go_live_at"])) <= launch + DAY_30
        )
        if launch
        else 0
    )
    best = max(views, default=None)
    retention = round(median(scores), 3) if scores else None
    return [
        row("uploads by day 30", UPLOAD_TARGET, uploads, due_30),
        row("a video with 1k+ views by day 30", VIEWS_TARGET, best, due_30, "no view counts yet"),
        row(
            "median relativeRetentionPerformance on long videos by day 60",
            RETENTION_TARGET,
            retention,
            due_60,
            "no retention curve pulled yet (curves come 7 days after go-live)",
        ),
        row("an own outlier by day 60", 1, len(outliers), due_60),
        {
            "name": "a repeatable format by day 90",
            "target": None,
            "value": None,
            "met": None,
            "due": None,
            "reason": "the owner's call, from the patterns below",
        },
    ]


def row(name: str, target: float, value, due: str | None, reason: str = "") -> dict:
    result = {
        "name": name,
        "target": target,
        "value": value,
        "met": None if value is None else value >= target,
        "due": due,
    }
    if value is None:
        result["reason"] = reason
    return result


def own_snapshot_paths(channel_dir: Path) -> list[Path]:
    return sorted((channel_dir / "analytics" / "snapshots").glob("*.jsonl"))


def lifetime_views(channel_dir: Path) -> list[int]:
    """Each own video's latest lifetime view count from `snapshot youtube --own`."""
    paths = own_snapshot_paths(channel_dir)
    return (
        [record["views"] for record in latest_records(read_snapshots(paths)).values()]
        if paths
        else []
    )


def own_outliers(channel_dir: Path) -> list[dict]:
    """The owner's videos that beat their own channel's median, from `analytics/snapshots/`."""
    paths = own_snapshot_paths(channel_dir)
    if not paths:
        return []
    return [
        {"video_id": score["video_id"], "score": score["score"], "level": score["level"]}
        for score in outlier_scores(read_snapshots(paths))
        if score.get("level")
    ]


def drop_labels(analytics: Path) -> dict[str, list[str]]:
    """Each `label:` the analyze skill wrote in `dropoffs-*.md`, with the videos it was seen in."""
    labels: dict[str, list[str]] = {}
    for path in sorted(analytics.glob("dropoffs-*.md")):
        video = None
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("## "):
                video = line[3:].split()[0] if line[3:].split() else None
            label = line.strip().removeprefix("label:").strip().lower()
            if line.strip().startswith("label:") and label and video:
                seen = labels.setdefault(label, [])
                seen += [video] if video not in seen else []
    return labels


def reach(analytics: Path, week: str, platform: str) -> float | None:
    """Percent of the audience in the Creator Rewards countries; None without country data."""
    if platform == "tiktok":
        export = analytics / "tiktok-export" / f"countries-{week}.csv"
        return rewards_share(read_countries(export)) if export.is_file() else None
    path = analytics / f"youtube-{week}.json"
    countries = (
        json.loads(path.read_text(encoding="utf-8")).get("countries", []) if path.is_file() else []
    )
    total = sum(country["views"] for country in countries)
    if not total:
        return None
    rewarded = sum(
        country["views"] for country in countries if country["country"] in REWARDS_COUNTRIES
    )
    return round(100 * rewarded / total, 2)


def write_review(path: Path, review: dict) -> None:
    """Rewrite the numbers above `<!-- numbers end -->`; the prose below it stays."""
    old = path.read_text(encoding="utf-8") if path.is_file() else ""
    prose = old.split(NUMBERS_END, 1)[1] if NUMBERS_END in old else ("\n" + old if old else "")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(numbers_markdown(review) + NUMBERS_END + (prose or "\n"), encoding="utf-8")


def numbers_markdown(review: dict) -> str:
    lines = [
        f"# Weekly review {review['week']}",
        "",
        "## KPIs",
        "",
        "| KPI | target | value | met | due |",
        "|---|---|---|---|---|",
    ]
    lines += [
        f"| {kpi['name']} | {kpi['target']} | {kpi['value'] if kpi['value'] is not None else kpi.get('reason', '')} | {kpi['met']} | {kpi['due']} |"
        for kpi in review["kpis"]
    ]
    for title, key in (("Top 3", "top"), ("Bottom 3", "bottom"), ("Own outliers", "outliers")):
        lines += ["", f"## {title}", "", *table(review[key])]
    lines += ["", "## Drop-off labels (all weeks)", ""]
    lines += [f"- {label}: {len(ids)} video(s)" for label, ids in review["drop_labels"].items()]
    lines += [
        "",
        f"Learning candidates (seen in {LEARNING_MIN}+ videos): {', '.join(review['learning_candidates']) or 'none'}",
    ]
    lines += [
        f"Audience in Creator Rewards countries: {review['rewards_share']}%"
        if review["rewards_share"] is not None
        else "Audience in Creator Rewards countries: no country data"
    ]
    lines += [f"Not available: {item}" for item in review["not_available"]]
    return "\n".join(lines) + "\n\n"


def table(rows: list[dict]) -> list[str]:
    """A Markdown table with the first row's keys as columns; `none` when there are no rows."""
    if not rows:
        return ["none"]
    columns = list(rows[0])
    lines = ["| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
    return lines + [
        "| " + " | ".join(str(row.get(column, "")) for column in columns) + " |" for row in rows
    ]


def iso_week(moment: datetime) -> str:
    year, week, _ = moment.astimezone(UTC).isocalendar()
    return f"{year}-W{week:02d}"
