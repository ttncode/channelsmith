"""The approval queue: one YAML file per item in a channel's `queue/` (design §5.1, §5.3).

Named `approval_queue` because `queue` is a standard-library module.
"""

import hashlib
import json
import os
import pwd
import re
import unicodedata
from datetime import UTC, datetime
from pathlib import Path

import yaml
from snapshot import format_instant

KINDS = ("decision", "publish", "reply", "faq", "moderation", "manage")
VERDICTS = {"approve": "approved", "reject": "rejected"}
OUTCOMES = ("published", "packaged", "inboxed", "failed")
STATUSES = ("pending", *VERDICTS.values(), *OUTCOMES)
# The owner posting the video by hand closes an item in any of these.
OWNER_POSTABLE = ("pending", "approved", "packaged", "inboxed", "failed")
SLUG_MAX_LENGTH = 60


def add_item(
    channel_dir: Path,
    *,
    kind: str,
    title: str,
    body: str,
    options: list[str] | None = None,
    origin: str | None = None,
    payload: dict | None = None,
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
        "payload": payload,
        "status": "pending",
        "created_at": format_instant(datetime.now(UTC)),
    }
    path = unique_path(channel_dir / "queue", f"{kind}-{slugify(title)}")
    path.parent.mkdir(parents=True, exist_ok=True)
    write_item(path, item)
    return path


def slugify(title: str) -> str:
    # "đ" has no decomposition; every other Vietnamese letter splits into a base and marks.
    letters = unicodedata.normalize("NFKD", title.lower().replace("đ", "d"))
    plain = "".join(char for char in letters if not unicodedata.combining(char))
    slug = re.sub(r"[^a-z0-9]+", "-", plain).strip("-")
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
    return [item for channel_dir in channel_dirs for item in items(channel_dir, status="pending")]


def items(channel_dir: Path, *, kind: str | None = None, status: str | None = None) -> list[dict]:
    """Queue items of a channel, each with its `path`, filtered by kind and status."""
    found = []
    for path in sorted((channel_dir / "queue").glob("*.yaml")):
        item = read_item(path)
        if (kind is None or item.get("kind") == kind) and (
            status is None or item.get("status") == status
        ):
            found.append({**item, "path": str(path)})
    return found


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
    """Replace the body of a pending decision (`/channel approve` `edit <n>`).

    Items that post a payload (publish, reply, faq, moderation) cannot be edited: the owner
    approves what will post, so a change means rejecting the item and queueing a new one.
    """
    item = read_pending_item(item_path)
    if item.get("payload") is not None:
        raise ValueError(
            f"{item_path} posts its payload, not its body: reject it and queue a new one"
        )
    item["body"] = body
    write_item(item_path, item)
    return item


def decide(
    item_path: Path,
    verdict: str,
    *,
    answer: str,
    confirmed_by: str,
    choice: int | None = None,
    now: datetime,
) -> dict:
    """Record `approve` or `reject` (and an option number, from 1) with the owner's answer.

    Approving an item that has options needs a choice. Raises ValueError for an unknown
    verdict, a missing or out-of-range choice, a file outside `queue/`, or an item that was
    already decided.
    """
    if verdict not in VERDICTS:
        raise ValueError(f"verdict must be one of {list(VERDICTS)}, got {verdict!r}")
    if not answer.strip():
        raise ValueError("a decision needs the owner's answer, in their words")

    item = read_pending_item(item_path)
    options = item.get("options") or []
    if verdict == "approve" and options and choice is None:
        raise ValueError(
            f"{item_path} has options: approve it with a choice from 1 to {len(options)}"
        )
    if choice is not None and not 1 <= choice <= len(options):
        raise ValueError(f"choice must be between 1 and {len(options)}")

    item.update(
        status=VERDICTS[verdict],
        choice=choice,
        answer=answer.strip(),
        confirmed_by=confirmed_by,
        decided_at=format_instant(now),
        payload_sha256=payload_digest(item.get("payload")),
    )
    write_item(item_path, item)
    return item


# Written only by the owner's terminal program; the owner denies it to the agent's sandbox (§5.4).
DECISIONS_UNDER_HOME = Path(".config") / "channelsmith" / "decisions"
PRIVATE_DIR = 0o700
PRIVATE_FILE = 0o600
APPROVED_AGAIN_HINT = (
    "if it was approved before decision records existed, or changed since, delete it from "
    "queue/ in your own terminal and queue it again"
)


def owner_home() -> Path:
    """The account's home from the password database: `$HOME` is set by whoever runs us."""
    return Path(pwd.getpwuid(os.getuid()).pw_dir)


def decisions_root() -> Path:
    return owner_home() / DECISIONS_UNDER_HOME


def decisions_dir(channel_id: str) -> Path:
    return decisions_root() / channel_id


def decision_record_path(item_path: Path) -> Path:
    """`<decisions>/<channel-id>/<item stem>.json`; the channel directory is named by its id."""
    return decisions_dir(item_path.parent.parent.name) / f"{item_path.stem}.json"


def record_owner_decision(item_path: Path, decided: dict) -> Path:
    """Write the owner's decision on an item where the agent cannot write (design §5.4)."""
    path = decision_record_path(item_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    for folder in (decisions_root(), path.parent):
        folder.chmod(PRIVATE_DIR)
    record = {
        "item": item_path.name,
        "created_at": decided.get("created_at"),
        "status": decided["status"],
        "choice": decided.get("choice"),
        "item_sha256": shown_digest(decided),
        "payload_sha256": payload_digest(decided.get("payload")),
        "decided_at": decided.get("decided_at"),
    }
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW
    descriptor = os.open(path, flags, PRIVATE_FILE)
    with os.fdopen(descriptor, "w", encoding="utf-8") as file:
        json.dump(record, file, indent=1)
    path.chmod(PRIVATE_FILE)
    return path


def owner_decision(item_path: Path, item: dict) -> dict | None:
    """The owner's approve record for this very item as it is now; None when there is none."""
    try:
        record = json.loads(decision_record_path(item_path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    matches = isinstance(record, dict) and (
        record.get("item") == item_path.name
        and record.get("status") == "approved"
        and record.get("created_at") == item.get("created_at")
        and record.get("item_sha256") == shown_digest(item)
    )
    return record if matches else None


def require_owner_approval(item_path: Path, item: dict) -> None:
    if owner_decision(item_path, item) is None:
        raise ValueError(
            f"{item_path} is not approved: no decision from the owner's terminal "
            f"(`channelsmith approve`) matches it; {APPROVED_AGAIN_HINT}"
        )


def own_item(channel_dir: Path, item_path: Path) -> None:
    """Raise ValueError unless `item_path` sits in this channel's `queue/`.

    Every command that acts on an approved item calls it first: a file written anywhere else
    could carry `status: approved` without the owner ever having seen it.
    """
    if item_path.resolve().parent != (channel_dir / "queue").resolve():
        raise ValueError(f"{item_path} is not in this channel's queue")


def approved_payload(item: dict, item_path: Path) -> object:
    """The payload of a decided item, when it is still the one decided on.

    Raises ValueError when it changed since, has none, or was decided before decisions stored a
    hash.
    """
    payload = item.get("payload")
    if payload is None or item.get("payload_sha256") != payload_digest(payload):
        raise ValueError(f"{item_path} changed after it was approved: queue it again")
    return payload


def shown_digest(item: dict) -> str:
    """A hash of everything the owner's card is built from: kind, words, options and payload."""
    shown = {name: item.get(name) for name in ("kind", "title", "body", "options", "origin")}
    shown["payload"] = item.get("payload")
    canonical = json.dumps(shown, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(canonical.encode()).hexdigest()


def payload_digest(payload: object) -> str | None:
    """A hash of the payload the owner decided on, so a later change to the file is seen."""
    if payload is None:
        return None
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(canonical.encode()).hexdigest()


def set_outcome(item_path: Path, outcome: str, *, details: dict, now: datetime) -> dict:
    """Record what happened to an approved item: published, packaged, inboxed or failed.

    Raises ValueError for another outcome or an item that is not approved.
    """
    if outcome not in OUTCOMES:
        raise ValueError(f"outcome must be one of {list(OUTCOMES)}, got {outcome!r}")
    item = read_item(item_path)
    if item.get("status") != "approved":
        raise ValueError(f"{item_path} is {item.get('status')}, not approved")
    item.update(status=outcome, outcome={**details, "at": format_instant(now)})
    write_item(item_path, item)
    return item


def approve_by_batch(item_path: Path, batch: dict, *, now: datetime) -> dict:
    """Mark a pending item approved because the owner approved the batch that lists it."""
    item = read_pending_item(item_path)
    listed = (batch.get("payload") or {}).get("items", [])
    in_batch = any(
        isinstance(entry, dict) and entry.get("path") == str(item_path) for entry in listed
    )
    if batch.get("status") != "approved" or not in_batch:
        raise ValueError(f"{item_path} is not in an approved batch")
    item.update(
        status="approved",
        answer=batch.get("answer"),
        confirmed_by=batch.get("confirmed_by"),
        approved_by=batch.get("path"),
        decided_at=format_instant(now),
    )
    write_item(item_path, item)
    return item


def mark_posted(item_path: Path, *, url: str, now: datetime) -> dict:
    """The owner posted this item's video themselves: close it, so it is never posted again."""
    item = read_item(item_path)
    if item.get("status") not in OWNER_POSTABLE:
        raise ValueError(f"{item_path} is {item.get('status')}: nothing left to post")
    item.update(status="published", posted={"url": url, "at": format_instant(now)})
    write_item(item_path, item)
    return item


def record_posted(item_path: Path, posted: list[dict]) -> None:
    """Keep the replies already posted from an approved batch, so a re-run never posts them twice."""
    item = read_item(item_path)
    item["posted"] = posted
    write_item(item_path, item)
