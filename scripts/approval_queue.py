"""The approval queue: one YAML file per item in a channel's `queue/` (design §5.1, §5.3).

Named `approval_queue` because `queue` is a standard-library module.
"""

import re
from datetime import UTC, datetime
from pathlib import Path

import yaml
from snapshot import format_instant

KINDS = ("decision", "publish", "reply")
VERDICTS = {"approve": "approved", "reject": "rejected"}
SLUG_MAX_LENGTH = 60


def add_item(
    channel_dir: Path,
    *,
    kind: str,
    title: str,
    body: str,
    options: list[str] | None = None,
    origin: str | None = None,
) -> Path:
    """Write a pending item to `queue/<kind>-<slug>.yaml` and return its path.

    `origin` names the skill step that acts on the decision, e.g. `channel-launch:P0`.
    Raises ValueError for an unknown kind.
    """
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {list(KINDS)}, got {kind!r}")

    item = {
        "kind": kind,
        "title": title,
        "origin": origin,
        "body": body,
        "options": options or [],
        "status": "pending",
        "created_at": format_instant(datetime.now(UTC)),
    }
    path = unique_path(channel_dir / "queue", f"{kind}-{slugify(title)}")
    path.parent.mkdir(parents=True, exist_ok=True)
    write_item(path, item)
    return path


def slugify(title: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return slug[:SLUG_MAX_LENGTH].rstrip("-") or "item"


def unique_path(directory: Path, stem: str) -> Path:
    path = directory / f"{stem}.yaml"
    number = 2
    while path.exists():
        path = directory / f"{stem}-{number}.yaml"
        number += 1
    return path


def list_pending(channel_dirs: list[Path]) -> list[dict]:
    """Return every pending item in the channels' queues, each with its `path`."""
    items = []
    for channel_dir in channel_dirs:
        for path in sorted((channel_dir / "queue").glob("*.yaml")):
            item = read_item(path)
            if item.get("status") == "pending":
                items.append({**item, "path": str(path)})
    return items


def read_item(path: Path) -> dict:
    """Raises ValueError when the file is not a YAML mapping."""
    try:
        item = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as error:
        raise ValueError(f"{path}: invalid YAML: {error}") from error
    if isinstance(item, dict):
        return item
    raise ValueError(f"{path}: a queue item must be a mapping")


def write_item(path: Path, item: dict) -> None:
    path.write_text(yaml.safe_dump(item, sort_keys=False, allow_unicode=True), encoding="utf-8")


def read_pending_item(item_path: Path) -> dict:
    if item_path.parent.name != "queue":
        raise ValueError(f"{item_path} is not in a channel's queue/ directory")
    item = read_item(item_path)
    if item.get("status") != "pending":
        raise ValueError(f"{item_path} was already {item.get('status')}")
    return item


def edit_item(item_path: Path, *, body: str) -> dict:
    """Replace the body of a pending item (`/channel approve` `edit <n>`)."""
    item = read_pending_item(item_path)
    item["body"] = body
    write_item(item_path, item)
    return item


def decide(item_path: Path, verdict: str, *, choice: int | None = None, now: datetime) -> dict:
    """Record `approve` or `reject` (and an option number, from 1) on a pending item.

    Approving an item that has options needs a choice. Raises ValueError for an unknown
    verdict, a missing or out-of-range choice, a file outside `queue/`, or an item that was
    already decided.
    """
    if verdict not in VERDICTS:
        raise ValueError(f"verdict must be one of {list(VERDICTS)}, got {verdict!r}")

    item = read_pending_item(item_path)
    options = item.get("options") or []
    if verdict == "approve" and options and choice is None:
        raise ValueError(
            f"{item_path} has options: approve it with a choice from 1 to {len(options)}"
        )
    if choice is not None and not 1 <= choice <= len(options):
        raise ValueError(f"choice must be between 1 and {len(options)}")

    item.update(status=VERDICTS[verdict], choice=choice, decided_at=format_instant(now))
    write_item(item_path, item)
    return item
