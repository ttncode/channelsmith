"""The idea backlog, `ideas/backlog.yaml` (design §8.4 step 1)."""

import re
from datetime import date
from pathlib import Path

import yaml
from approval_queue import slugify

BACKLOG = Path("ideas") / "backlog.yaml"
STATUSES = ("proposed", "approved", "ready", "published", "dropped")
FORMATS = ("short", "long")
PILLARS = ("hub", "hero", "help")
# Also the folder name under `videos/`, so no dots or slashes. The owner may bring their own ids.
IDEA_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,99}")


def list_ideas(channel_dir: Path, status: str | None = None) -> list[dict]:
    path = channel_dir / BACKLOG
    if not path.is_file():
        return []
    ideas = yaml.safe_load(path.read_text(encoding="utf-8")) or []
    if isinstance(ideas, list):
        for idea in ideas:
            # An unquoted date in hand-edited YAML loads as a date, not text.
            if "target_date" in idea:
                idea["target_date"] = str(idea["target_date"])
        return [idea for idea in ideas if status is None or idea["status"] == status]
    raise ValueError(f"{path} must hold a list of ideas")


def find_idea(channel_dir: Path, idea_id: str) -> dict | None:
    return next((idea for idea in list_ideas(channel_dir) if idea["id"] == idea_id), None)


def add_idea(
    channel_dir: Path,
    *,
    title: str,
    pillar: str,
    format: str,
    target_date: str,
    source: str,
    series: str | None = None,
    idea_id: str | None = None,
) -> dict:
    """Add a `proposed` idea with id `<target date>-<slug>`, or the owner's own `idea_id`.

    `series` is the owner's name for a running series, kept next to the pillar. Raises
    ValueError for a format, pillar (Hub, Hero, Help) or ISO target date it does not know, or
    an `idea_id` that is taken or cannot be a folder name.
    """
    if format not in FORMATS:
        raise ValueError(f"format must be one of {list(FORMATS)}, got {format!r}")
    if pillar.lower() not in PILLARS:
        raise ValueError(f"pillar must be one of Hub, Hero, Help, got {pillar!r}")
    try:
        target_date = date.fromisoformat(target_date).isoformat()
    except ValueError as error:
        raise ValueError(f"target_date must be YYYY-MM-DD, got {target_date!r}") from error

    ideas = list_ideas(channel_dir)
    idea = {
        "id": own_id(idea_id, ideas) if idea_id else free_id(target_date, title, ideas),
        "title": title,
        "pillar": pillar,
        **({"series": series} if series else {}),
        "format": format,
        "target_date": target_date,
        "source": source,
        "status": "proposed",
    }
    write_ideas(channel_dir, [*ideas, idea])
    return idea


def own_id(idea_id: str, ideas: list[dict]) -> str:
    if not IDEA_ID.fullmatch(idea_id):
        raise ValueError(f"an idea id is letters, digits, - and _, got {idea_id!r}")
    if any(idea["id"] == idea_id for idea in ideas):
        raise ValueError(f"idea {idea_id} is already in the backlog")
    return idea_id


def free_id(target_date: str, title: str, ideas: list[dict]) -> str:
    taken = {idea["id"] for idea in ideas}
    base = f"{target_date}-{slugify(title)}"
    idea_id, number = base, 2
    while idea_id in taken:
        idea_id, number = f"{base}-{number}", number + 1
    return idea_id


def set_status(channel_dir: Path, idea_id: str, status: str) -> dict:
    """Raises ValueError for an unknown status, LookupError for an unknown idea."""
    if status not in STATUSES:
        raise ValueError(f"status must be one of {list(STATUSES)}, got {status!r}")
    ideas = list_ideas(channel_dir)
    idea = next((idea for idea in ideas if idea["id"] == idea_id), None)
    if idea is None:
        raise LookupError(f"no idea {idea_id!r} in {channel_dir / BACKLOG}")
    idea["status"] = status
    write_ideas(channel_dir, ideas)
    return idea


def mark_published(channel_dir: Path, idea_id: str) -> None:
    """Close the idea once its video is live; a video that never was in the backlog is fine."""
    if find_idea(channel_dir, idea_id):
        set_status(channel_dir, idea_id, "published")


def write_ideas(channel_dir: Path, ideas: list[dict]) -> None:
    path = channel_dir / BACKLOG
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(ideas, sort_keys=False, allow_unicode=True), encoding="utf-8")
