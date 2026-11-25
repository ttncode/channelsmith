"""`/channel doctor`: check tools, credentials, keys, quota and TikTok reachability (design §5.1).

Each check is `{name, ok, detail, fix}`; a failed check carries exactly one fix line.
"""

import http.client
import shutil
import stat
import urllib.error
import urllib.request
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from channel_profile import ChannelProfileError, credentials_dir, load_channel_profile
from quota import DAILY_UNITS, SEARCH_CALLS_PER_DAY, usage
from workspace import find_workspace

from providers import ProviderError
from providers.yt_official import API_KEY_ENV, API_KEY_FILE, read_api_key

TIKTOK_API = "https://open.tiktokapis.com"
# The faceless pipeline's tools (design §8.5 step 2) and the fix for each one missing.
RENDER_TOOLS = {
    "ffmpeg": "install ffmpeg with your package manager (e.g. sudo apt install ffmpeg)",
    "ffprobe": "install ffmpeg with your package manager; ffprobe ships with it",
    "npx": "install Node.js 22 or newer; hyperframes runs through npx",
    "whisperx": "pipx install whisperx",
    "uv": "install uv (https://docs.astral.sh/uv/); it runs the TTS engine",
}
REACH_TIMEOUT_SECONDS = 5


def reach_url(url: str) -> bool:
    """True when the host answers at all; an HTTP error status still means it is reachable."""
    try:
        with urllib.request.urlopen(url, timeout=REACH_TIMEOUT_SECONDS):
            return True
    except urllib.error.HTTPError:
        return True
    except (OSError, http.client.HTTPException):
        return False


def run_checks(
    channel_md: Path,
    *,
    now: datetime,
    reach: Callable[[str], bool] = reach_url,
    which: Callable[[str], str | None] = shutil.which,
) -> list[dict]:
    """Run every check that applies to the channel. A bad profile stops the rest."""
    try:
        profile = load_channel_profile(channel_md)
    except ChannelProfileError as error:
        return [check("profile", False, str(error), "fix the field named above in channel.md")]

    credentials = credentials_dir(profile["credentials"], channel_md.parent)
    checks = [check("profile", True, profile["id"]), *credential_checks(credentials)]
    if profile["providers"]["research"] == "yt-official":
        checks += youtube_checks(credentials, find_workspace(channel_md), now)
    if profile["providers"]["transcripts"] == "auto":
        checks.append(tool_check("transcript-tool", "yt-dlp", which))
    if profile["presentation"] == "faceless":
        checks += [
            tool_check(f"tool-{tool}", tool, which, fix) for tool, fix in RENDER_TOOLS.items()
        ]
    if profile["platform"] == "tiktok":
        checks.append(tiktok_check(reach))
    return checks


def check(name: str, ok: bool, detail: str, fix: str | None = None) -> dict:
    return {"name": name, "ok": ok, "detail": detail, "fix": None if ok else fix}


def credential_checks(credentials: Path) -> list[dict]:
    if not credentials.is_dir():
        return [
            check(
                "credentials-dir",
                False,
                f"{credentials} is missing",
                f"mkdir -p -m 700 {credentials}",
            )
        ]

    shared_bits = stat.S_IMODE(credentials.stat().st_mode) & 0o077
    return [
        check("credentials-dir", True, str(credentials)),
        check(
            "credentials-private",
            shared_bits == 0,
            f"mode {stat.S_IMODE(credentials.stat().st_mode):o}",
            f"chmod 700 {credentials}",
        ),
    ]


def youtube_checks(credentials: Path, workspace: Path, now: datetime) -> list[dict]:
    try:
        read_api_key(credentials)
        key_check = check("youtube-api-key", True, "found")
    except ProviderError as error:
        key_check = check(
            "youtube-api-key",
            False,
            str(error),
            f"write the key to {credentials / API_KEY_FILE} (chmod 600) or set {API_KEY_ENV}",
        )

    units_left = DAILY_UNITS - usage(workspace, bucket="data", now=now)
    searches_left = SEARCH_CALLS_PER_DAY - usage(workspace, bucket="search", now=now)
    reset = "wait for the quota reset at midnight Pacific time"
    return [
        key_check,
        *key_file_checks(credentials / API_KEY_FILE),
        check("youtube-quota", units_left > 0, f"{units_left} units left today", reset),
        check(
            "youtube-search-quota", searches_left > 0, f"{searches_left} searches left today", reset
        ),
    ]


def key_file_checks(key_file: Path) -> list[dict]:
    if not key_file.is_file():
        return []
    mode = stat.S_IMODE(key_file.stat().st_mode)
    return [
        check(
            "youtube-api-key-private", mode & 0o077 == 0, f"mode {mode:o}", f"chmod 600 {key_file}"
        )
    ]


def tool_check(
    name: str, tool: str, which: Callable[[str], str | None], fix: str | None = None
) -> dict:
    path = which(tool)
    return check(
        name, path is not None, path or f"{tool} not on PATH", fix or f"pipx install {tool}"
    )


def tiktok_check(reach: Callable[[str], bool]) -> dict:
    return check(
        "tiktok-reachable",
        reach(TIKTOK_API),
        TIKTOK_API,
        "connect a VPN that also covers WSL; TikTok is blocked on the work network",
    )
