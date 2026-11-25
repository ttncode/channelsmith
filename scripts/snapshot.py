"""The snapshot store: JSONL files, one line per video per pull (design §7)."""

import json
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path

RECORD_FIELDS = (
    "platform",
    "channel_id",
    "channel_handle",
    "video_id",
    "title",
    "published_at",
    "duration_s",
    "views",
    "likes",
    "comments",
    "subscribers",
    "source",
    "fetched_at",
    "view_definition_epoch",
)
OPTIONAL_FIELDS = {"likes", "comments", "subscribers"}
COUNT_FIELDS = ("duration_s", "views", "likes", "comments", "subscribers")
INSTANT_FIELDS = ("published_at", "fetched_at")

# YouTube changed what viewCount counts on these dates (design §6.1); never compare across them.
EPOCH_STARTS = (
    (datetime(2026, 11, 16, tzinfo=UTC), "2026-11-16"),
    (datetime(2026, 8, 27, tzinfo=UTC), "2026-08-27"),
)
FIRST_EPOCH = "pre-2026-08-27"


def view_definition_epoch(fetched_at: datetime) -> str:
    """Return the viewCount definition in force at `fetched_at`. Raises ValueError if naive."""
    if fetched_at.tzinfo is None:
        raise ValueError("fetched_at needs a timezone")
    for start, epoch in EPOCH_STARTS:
        if fetched_at >= start:
            return epoch
    return FIRST_EPOCH


def parse_instant(text: str) -> datetime:
    """Parse an ISO 8601 instant such as `2026-11-25T08:00:00Z`. Raises ValueError if naive."""
    instant = datetime.fromisoformat(text)
    if instant.tzinfo is None:
        raise ValueError(f"{text!r} needs a timezone")
    return instant


def format_instant(instant: datetime) -> str:
    return instant.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def make_record(**fields) -> dict:
    """Return a validated snapshot record, instants normalised to UTC `Z`, epoch filled in.

    Raises ValueError naming the field that is missing, empty, negative or not an instant.
    """
    record = {name: fields.get(name) for name in RECORD_FIELDS}
    missing = [
        name
        for name in RECORD_FIELDS
        if name not in OPTIONAL_FIELDS
        and name != "view_definition_epoch"
        and record[name] in (None, "")
    ]
    if missing:
        raise ValueError(f"snapshot record is missing {', '.join(missing)}")

    for name in COUNT_FIELDS:
        if record[name] is not None and (not isinstance(record[name], int) or record[name] < 0):
            raise ValueError(f"{name} must be a whole number of 0 or more, got {record[name]!r}")
    for name in INSTANT_FIELDS:
        try:
            record[name] = format_instant(parse_instant(record[name]))
        except ValueError as error:
            raise ValueError(f"{name}: {error}") from error

    record["view_definition_epoch"] = view_definition_epoch(parse_instant(record["fetched_at"]))
    return record


def snapshot_path(directory: Path, fetched_at: datetime) -> Path:
    return directory / f"{fetched_at.astimezone(UTC):%Y-%m-%d}.jsonl"


def append_snapshots(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as file:
        for record in records:
            file.write(json.dumps(record, ensure_ascii=False) + "\n")


def read_snapshots(paths: Iterable[Path]) -> list[dict]:
    """Return every record in `paths`, in order. Raises ValueError `<file>:<line>` if corrupt."""
    records = []
    for path in paths:
        lines = path.read_text(encoding="utf-8").splitlines()
        for number, line in enumerate(lines, 1):
            if line.strip():
                records.append(parse_line(path, number, line))
    return records


def parse_line(path: Path, number: int, line: str) -> dict:
    try:
        record = json.loads(line)
    except json.JSONDecodeError as error:
        raise ValueError(f"{path}:{number}: not a JSON record: {error}") from error
    if isinstance(record, dict):
        return record
    raise ValueError(f"{path}:{number}: not a JSON object")
