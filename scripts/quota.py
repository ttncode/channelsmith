"""YouTube Data API quota log, one JSONL file per Pacific day (design §6.1).

Quota resets at midnight Pacific time, so the day is taken in America/Los_Angeles.
"""

import json
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

DAILY_UNITS = 10_000
SEARCH_CALLS_PER_DAY = 100
QUOTA_TIMEZONE = ZoneInfo("America/Los_Angeles")
QUOTA_DIR = Path(".channel-manager") / "quota"


def quota_day(now: datetime) -> date:
    return now.astimezone(QUOTA_TIMEZONE).date()


def record_usage(workspace: Path, *, bucket: str, units: int, now: datetime) -> None:
    path = quota_log(workspace, now)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as file:
        file.write(json.dumps({"bucket": bucket, "units": units, "at": now.isoformat()}) + "\n")


def usage(workspace: Path, *, bucket: str, now: datetime) -> int:
    """Units (for `search`, calls) used in `bucket` on the Pacific day of `now`."""
    path = quota_log(workspace, now)
    if not path.exists():
        return 0
    entries = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    return sum(entry["units"] for entry in entries if entry["bucket"] == bucket)


def quota_log(workspace: Path, now: datetime) -> Path:
    return workspace / QUOTA_DIR / f"{quota_day(now).isoformat()}.jsonl"
