"""One video, many posts: copy a finished video to another channel of the same brand.

Each channel then writes its own package.yaml (title, caption, cover, settings), passes its own
preflight and gets its own approval and publish record.
"""

import shutil
from datetime import datetime
from pathlib import Path

import ideas
import yaml
from channel_profile import VIDEO_PLATFORMS, load_channel_profile
from preflight import VIDEO_FILE
from script_process import BRIEF_FILE, SCRIPT_NAMES, SHARED_FILE
from snapshot import format_instant

SHARED_SUFFIXES = (".srt", ".vtt")
SHARED_NAMES = (VIDEO_FILE, BRIEF_FILE, *SCRIPT_NAMES, "rights.yaml")


def share_video(source_md: Path, idea_id: str, target_md: Path, *, now: datetime) -> Path:
    """Copy `videos/<idea-id>/` without its package; returns the new folder.

    Raises ValueError for another brand, a platform without videos or a video already there,
    LookupError when the source has no finished video.
    """
    source, target = source_md.parent, target_md.parent
    if source == target or source.parent != target.parent:
        raise ValueError("share a video only with another channel of the same brand")
    platform = load_channel_profile(target_md)["platform"]
    if platform not in VIDEO_PLATFORMS:
        raise ValueError(f"{platform} channels have no videos to publish")
    original, copy = source / "videos" / idea_id, target / "videos" / idea_id
    if not (original / VIDEO_FILE).is_file():
        raise LookupError(f"no finished {VIDEO_FILE} in {original}")
    if copy.exists():
        raise ValueError(f"{copy} already exists")

    copy.mkdir(parents=True)
    for path in sorted(original.iterdir()):
        if path.is_file() and (path.name in SHARED_NAMES or path.suffix in SHARED_SUFFIXES):
            shutil.copyfile(path, copy / path.name)
    record = {"from_channel": source.name, "shared_at": format_instant(now)}
    (copy / SHARED_FILE).write_text(yaml.safe_dump(record, sort_keys=False), encoding="utf-8")

    idea = ideas.find_idea(source, idea_id)
    if idea and not ideas.find_idea(target, idea_id):
        shared = {**idea, "status": "ready", "source": f"shared from {source.name}"}
        ideas.write_ideas(target, [*ideas.list_ideas(target), shared])
    return copy
