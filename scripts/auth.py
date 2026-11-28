"""OAuth for publishing: the owner signs in once per channel; channel-manager records when.

YouTube goes through `yutu auth` (browser sign-in, token saved in the credentials dir). Apps in
Google's Testing status get refresh tokens that expire after 7 days (design §6.1, open question 2),
so doctor asks for a new sign-in a week after the last one.
"""

import json
import os
from datetime import datetime
from pathlib import Path

from channel_profile import credentials_dir, load_channel_profile
from youtube_publish import CLIENT_SECRET, TOKEN, yutu_env

AUTH_LOG = "auth-log.json"


def youtube_auth_argv(credentials: Path) -> list[str]:
    return ["yutu", "auth", "-c", str(credentials / CLIENT_SECRET), "-t", str(credentials / TOKEN)]


def record_auth(credentials: Path, platform: str, now: datetime) -> None:
    credentials.mkdir(mode=0o700, parents=True, exist_ok=True)
    log = credentials / AUTH_LOG
    entries = json.loads(log.read_text(encoding="utf-8")) if log.is_file() else {}
    entries[platform] = now.isoformat()
    log.write_text(json.dumps(entries), encoding="utf-8")


def save_secret(path: Path, data: dict) -> None:
    """Write `data` as JSON only the owner can read.

    The file is written beside `path` and renamed over it: a link planted at `path` is replaced,
    never followed, and a stopped write leaves the old file.
    """
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.new")
    temporary.unlink(missing_ok=True)
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as file:
        json.dump(data, file)
    os.replace(temporary, path)


def last_auth(credentials: Path, platform: str) -> datetime | None:
    log = credentials / AUTH_LOG
    if not log.is_file():
        return None
    value = json.loads(log.read_text(encoding="utf-8")).get(platform)
    return datetime.fromisoformat(value) if value else None


def mcp_config(workspace: Path) -> dict:
    """A `.mcp.json` with one yutu server per YouTube channel, for interactive use (design §4)."""
    servers = {}
    for channel_md in sorted(workspace.glob("brands/*/channels/*/channel.md")):
        profile = load_channel_profile(channel_md)
        if profile["platform"] == "youtube":
            credentials = credentials_dir(profile["credentials"], channel_md.parent)
            servers[f"yutu-{profile['id']}"] = {
                "command": "yutu",
                "args": ["mcp", "-m", "stdio"],
                "env": yutu_env(credentials),
            }
    return {"mcpServers": servers}
