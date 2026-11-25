"""The owner's weekly TikTok Studio numbers, in a fixed CSV layout (design §6.2, touchpoint W4).

The Display API is not counted on (open question 3: TikTok does not approve apps for personal
use), so the owner copies Studio's figures into `analytics/tiktok-export/` in these columns.
"""

import csv
from pathlib import Path

VIDEO_COLUMNS = (
    "video_id",
    "title",
    "published_at",
    "duration_s",
    "views",
    "average_watch_time_s",
    "watched_full_pct",
    "new_followers",
)
WHOLE_NUMBERS = ("views", "new_followers")
DECIMALS = ("duration_s", "average_watch_time_s", "watched_full_pct")
COUNTRY_COLUMNS = ("country", "share_pct")
# Creator Rewards qualified-view countries (design §6.2), as ISO 3166 codes.
REWARDS_COUNTRIES = ("US", "GB", "DE", "JP", "KR", "FR", "MX", "BR")


def read_videos(path: Path) -> list[dict]:
    """One row per video. Raises ValueError naming a missing column or a bad number."""
    return [video_row(row, path) for row in read_rows(path, VIDEO_COLUMNS)]


def video_row(row: dict, path: Path) -> dict:
    video = {name: row[name].strip() for name in VIDEO_COLUMNS}
    for name in WHOLE_NUMBERS:
        video[name] = number(video[name], int, name, path)
    for name in DECIMALS:
        video[name] = number(video[name], float, name, path)
    return video


def read_countries(path: Path) -> dict[str, float]:
    """Audience share in percent by country code, upper-cased."""
    return {
        row["country"].strip().upper(): number(row["share_pct"].strip(), float, "share_pct", path)
        for row in read_rows(path, COUNTRY_COLUMNS)
    }


def rewards_share(countries: dict[str, float]) -> float:
    """Percent of the audience in the eight Creator Rewards countries."""
    return round(sum(countries.get(code, 0.0) for code in REWARDS_COUNTRIES), 2)


def read_rows(path: Path, columns: tuple[str, ...]) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        missing = [name for name in columns if name not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"{path} is missing column(s) {', '.join(missing)}")
        return [row for row in reader if any((value or "").strip() for value in row.values())]


def number(text: str, kind: type, name: str, path: Path):
    try:
        return kind(text)
    except ValueError:
        raise ValueError(f"{path}: {name} must be a number, got {text!r}") from None
