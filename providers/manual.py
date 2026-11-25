"""Import a CSV of video stats written by the owner or by a provider skill (ScrapeCreators, Apify).

Every provider without a Python client (design §4) writes this one format.
"""

import csv
from datetime import datetime
from pathlib import Path

from snapshot import format_instant, make_record

MANUAL_COLUMNS = (
    "platform",
    "channel_handle",
    "video_id",
    "title",
    "published_at",
    "duration_s",
    "views",
    "likes",
    "comments",
    "subscribers",
)
REQUIRED_NUMBERS = ("duration_s", "views")
OPTIONAL_NUMBERS = ("likes", "comments", "subscribers")


def read_manual_csv(path: Path, *, source: str, fetched_at: datetime) -> list[dict]:
    """Snapshot records from `path`. Raises ValueError for a missing column or a bad number.

    An optional `channel_id` column is used when present; otherwise the handle stands in.
    """
    with path.open(encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        missing = [column for column in MANUAL_COLUMNS if column not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"{path}: missing column {', '.join(missing)}")
        rows = list(reader)

    return [
        row_record(row, number, source, format_instant(fetched_at))
        for number, row in enumerate(rows, 2)
    ]


def row_record(row: dict, number: int, source: str, fetched_at: str) -> dict:
    try:
        numbers = {column: int(row[column]) for column in REQUIRED_NUMBERS}
        numbers |= {
            column: int(row[column]) if row[column] else None for column in OPTIONAL_NUMBERS
        }
        return make_record(
            platform=row["platform"],
            channel_id=row.get("channel_id") or row["channel_handle"],
            channel_handle=row["channel_handle"],
            video_id=row["video_id"],
            title=row["title"],
            published_at=row["published_at"],
            source=source,
            fetched_at=fetched_at,
            **numbers,
        )
    except (ValueError, TypeError) as error:
        raise ValueError(f"row {number}: {error}") from error
