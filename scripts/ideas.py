"""The idea backlog, `ideas/backlog.yaml` (design §8.4 step 1)."""

from datetime import date
from pathlib import Path

import yaml
from approval_queue import slugify

BACKLOG = Path("ideas") / "backlog.yaml"
STATUSES = ("proposed", "approved", "scripted", "produced", "dropped")
FORMATS = ("short", "long")
PILLARS = ("hub", "hero", "help")


def list_ideas(channel_dir: Path, status: str | None = None) -> list[dict]:
    path = channel_dir / BACKLOG
    if not path.is_file():
        return []
    ideas = yaml.safe_load(path.read_text(encoding="utf-8")) or []
    if isinstance(ideas, list):
        return [idea for idea in ideas if status is None or idea["status"] == status]
    raise ValueError(f"{path} must hold a list of ideas")


def add_idea(
    channel_dir: Path, *, title: str, pillar: str, format: str, target_date: str, source: str
) -> dict:
    """Add a `proposed` idea with id `<target date>-<slug>`.

    Raises ValueError for a format, pillar (Hub, Hero, Help) or ISO target date it does not know.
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
    taken = {idea["id"] for idea in ideas}
    base = f"{target_date}-{slugify(title)}"
    idea_id, number = base, 2
    while idea_id in taken:
        idea_id, number = f"{base}-{number}", number + 1

    idea = {
        "id": idea_id,
        "title": title,
        "pillar": pillar,
        "format": format,
        "target_date": target_date,
        "source": source,
        "status": "proposed",
    }
    write_ideas(channel_dir, [*ideas, idea])
    return idea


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


def write_ideas(channel_dir: Path, ideas: list[dict]) -> None:
    path = channel_dir / BACKLOG
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(ideas, sort_keys=False, allow_unicode=True), encoding="utf-8")
