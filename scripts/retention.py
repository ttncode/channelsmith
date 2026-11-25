"""Delete raw data of other channels after 30 days (design §7, YouTube's derived-data policy)."""

import re
from datetime import date
from pathlib import Path

RETENTION_DAYS = 30
RAW_DIRS = (
    "research/snapshots",
    "research/transcripts",
    "research/reference-scripts",
    "comments/raw",
)
DATE_PREFIX = re.compile(r"^(\d{4}-\d{2}-\d{2})")


def purge_expired(channel_dir: Path, today: date) -> list[Path]:
    """Delete files in the raw dirs older than 30 days; return the deleted paths, sorted.

    A file's date is its `YYYY-MM-DD` name prefix, else its modification time.
    Derived files (outliers, patterns, FAQ) and `analytics/` are never touched.
    """
    expired = [
        path
        for raw_dir in RAW_DIRS
        for path in (channel_dir / raw_dir).rglob("*")
        if path.is_file() and (today - file_date(path)).days > RETENTION_DAYS
    ]
    for path in expired:
        path.unlink()
    return sorted(expired)


def file_date(path: Path) -> date:
    match = DATE_PREFIX.match(path.name)
    if match:
        try:
            return date.fromisoformat(match.group(1))
        except ValueError:
            pass  # a prefix like 2026-13-45 is not a date; the file's mtime decides
    return date.fromtimestamp(path.stat().st_mtime)
