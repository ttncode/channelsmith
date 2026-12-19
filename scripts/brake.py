"""The safety brake (design §5.2): one file per channel that stops its autopilot jobs.

Code sets it on a policy flag, quota error or token error during an autopilot run.
Only the owner clears it, in their own terminal (touchpoint O3). The first reason is kept.
"""

import json
import re
from datetime import datetime
from pathlib import Path
from typing import TextIO

from snapshot import format_instant

BRAKE_DIR = Path(".channelsmith") / "brake"
CHANNEL_ID = re.compile(r"(youtube|tiktok|instagram|bluesky|mastodon)-[\w.@-]+")


def brake_path(workspace: Path, channel_id: str) -> Path:
    if not CHANNEL_ID.fullmatch(channel_id) or ".." in channel_id:
        raise ValueError(f"not a channel id: {channel_id!r}")
    return workspace / BRAKE_DIR / f"{channel_id}.json"


def set_brake(workspace: Path, channel_id: str, reason: str, *, now: datetime) -> dict:
    path = brake_path(workspace, channel_id)
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {"reason": reason, "at": format_instant(now)}
    path.write_text(json.dumps(record), encoding="utf-8")
    return record


def brake_status(workspace: Path, channel_id: str) -> dict | None:
    path = brake_path(workspace, channel_id)
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def clear_brake(workspace: Path, channel_id: str, *, tty: TextIO) -> None:
    """Show the reason and clear the brake on the owner's `y`. Raises ValueError otherwise."""
    status = brake_status(workspace, channel_id)
    if status is None:
        return
    tty.write(
        f"{channel_id} stopped at {status['at']}: {status['reason']}\nClear the brake? y / n: "
    )
    tty.flush()
    if tty.readline().strip().lower() not in {"y", "yes"}:
        raise ValueError(f"the brake on {channel_id} is still on")
    brake_path(workspace, channel_id).unlink()


def ensure_not_braked(workspace: Path, channel_id: str) -> None:
    """Raise ValueError while the channel's brake is on: nothing posts or moderates then."""
    status = brake_status(workspace, channel_id)
    if status:
        raise ValueError(
            f"the safety brake stops {channel_id}: {status['reason']} (only the owner clears it: ask them, then `channelsmith brake clear --answer <their words>`)"
        )
