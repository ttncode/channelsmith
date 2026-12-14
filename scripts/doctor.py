"""`/channel doctor`: check tools, credentials, keys, quota and TikTok reachability (design §5.1).

Each check is `{name, ok, detail, fix}`; a failed check carries exactly one fix line.
"""

import contextlib
import errno
import http.client
import json
import shutil
import stat
import urllib.error
import urllib.request
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path

from approval_queue import PRIVATE_DIR, decisions_root
from auth import last_auth
from bluesky_client import CREDENTIALS_FILE as BLUESKY_CREDENTIALS
from channel_profile import (
    SOCIAL_PLATFORMS,
    VIDEO_PLATFORMS,
    ChannelProfileError,
    credentials_dir,
    load_channel_profile,
)
from mastodon_client import CREDENTIALS_FILE as MASTODON_CREDENTIALS
from quota import DAILY_UNITS, SEARCH_CALLS_PER_DAY, usage
from workspace import find_workspace
from youtube_publish import CLIENT_SECRET, TOKEN

from providers import ProviderError
from providers.yt_official import API_KEY_ENV, API_KEY_FILE, read_api_key

TIKTOK_API = "https://open.tiktokapis.com"
TIKTOK_APP = "tiktok-app.json"
TESTING_TOKEN_LIFETIME = timedelta(days=7)
YUTU_INSTALL = "install yutu v0.11.1 (npm i -g @eat-pray-ai/yutu@0.11.1)"
FFPROBE_INSTALL = "install ffmpeg with your package manager; ffprobe ships with it"
FFMPEG_INSTALL = "install ffmpeg with your package manager (e.g. sudo apt install ffmpeg)"
REACH_TIMEOUT_SECONDS = 5
# How Linux refuses a write: no permission, not permitted, or a read-only mount (the sandbox).
WRITE_REFUSED = {errno.EACCES, errno.EPERM, errno.EROFS}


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
    checks = [
        check("profile", True, profile["id"]),
        *credential_checks(credentials),
        decisions_check(),
    ]
    if profile["providers"]["research"] == "yt-official":
        checks += youtube_checks(credentials, find_workspace(channel_md), now)
    if profile["providers"]["transcripts"] == "auto" and profile["platform"] in VIDEO_PLATFORMS:
        checks.append(tool_check("transcript-tool", "yt-dlp", which))
    if profile["platform"] in SOCIAL_PLATFORMS:
        checks.append(social_sign_in_check(profile["platform"], credentials))
    else:
        # `publish queue` reads the video's length with ffprobe.
        checks.append(tool_check("tool-ffprobe", "ffprobe", which, FFPROBE_INSTALL))
    if profile["platform"] == "youtube":
        checks.append(tool_check("tool-yutu", "yutu", which, YUTU_INSTALL))
        checks.append(youtube_oauth_check(credentials, profile, now))
        checks.append(oauth_files_check(credentials))
    if profile["platform"] in ("tiktok", "instagram"):
        # The post package gets its cover frame from ffmpeg.
        checks.append(tool_check("tool-ffmpeg", "ffmpeg", which, FFMPEG_INSTALL))
    if profile["platform"] == "tiktok":
        checks.append(tiktok_check(reach))
        if (profile.get("publish") or {}).get("tiktok_mode") == "inbox":
            checks.append(tiktok_app_check(credentials))
            checks.append(tiktok_token_check(credentials, now))
    return checks


def decisions_check() -> dict:
    """The owner's decision records must be unwritable to the agent; run from an agent session."""
    directory = decisions_root()
    rules = (
        f'sandbox.filesystem.denyWrite ["{directory}"] and '
        f'permissions.deny ["Edit(/{directory}/**)"]'
    )
    try:
        written = probe_write(directory)
    except OSError as error:
        detail = f"cannot test {directory}: {error}"
        return check(
            "decisions-protected", False, detail, "fix the error above, then run doctor again"
        )
    if not written:
        detail = (
            f"{directory} is not writable from here; the agent's file tools and any command run "
            f"outside the sandbox are not tested, so keep these in your settings: {rules}"
        )
        return check("decisions-protected", True, detail)
    fix = f"add to your own Claude Code settings (design §5.4): {rules}"
    return check("decisions-protected", False, f"{directory} is writable from this session", fix)


def probe_write(directory: Path) -> bool:
    """Whether a file could be written in the directory (created first: a sandbox rule needs it).

    Only the write's own refusal means "no": creating or tightening the directory is best effort,
    and a probe that was written counts as written even when it cannot be removed. Raises
    OSError when the write fails for another reason.
    """
    try:
        directory.mkdir(parents=True, exist_ok=True)
        for folder in (directory.parent, directory):
            folder.chmod(PRIVATE_DIR)
    except OSError:
        pass  # the write below says whether the directory is writable
    probe = directory / ".write-probe"
    try:
        probe.write_text("", encoding="utf-8")
    except OSError as error:
        if error.errno in WRITE_REFUSED:
            return False
        raise
    with contextlib.suppress(OSError):
        probe.unlink()
    return True


def youtube_oauth_check(credentials: Path, profile: dict, now: datetime) -> dict:
    """The upload sign-in exists and, for an app still in Testing, is under 7 days old."""
    missing = [name for name in (CLIENT_SECRET, TOKEN) if not (credentials / name).is_file()]
    if missing:
        fix = f"save the OAuth client as {credentials / CLIENT_SECRET}, then run `channelsmith auth youtube`"
        return check("youtube-oauth", False, f"missing {', '.join(missing)}", fix)

    signed_in = last_auth(credentials, "youtube")
    testing = (profile.get("youtube") or {}).get("oauth_testing", True)
    expired = signed_in is None or (testing and now - signed_in >= TESTING_TOKEN_LIFETIME)
    detail = f"signed in {signed_in:%Y-%m-%d}" if signed_in else "no sign-in recorded"
    fix = "run `channelsmith auth youtube` in a terminal (Testing apps' tokens expire after 7 days)"
    return check("youtube-oauth", not expired, detail, fix)


def tiktok_token_check(credentials: Path, now: datetime) -> dict:
    token_file = credentials / "tiktok-token.json"
    fix = "run `channelsmith auth tiktok --code … --redirect-uri …`"
    if not token_file.is_file():
        return check("tiktok-token", False, f"{token_file} is missing", fix)
    try:
        refresh_until = datetime.fromisoformat(
            json.loads(token_file.read_text(encoding="utf-8"))["refresh_expires_at"]
        )
    except (ValueError, KeyError, TypeError):
        return check("tiktok-token", False, f"{token_file} cannot be read", fix)
    return check(
        "tiktok-token",
        refresh_until > now,
        f"refresh token valid until {refresh_until:%Y-%m-%d}",
        fix,
    )


SOCIAL_SIGN_INS = {
    "bluesky": (BLUESKY_CREDENTIALS, ("handle", "app_password")),
    "mastodon": (MASTODON_CREDENTIALS, ("instance", "access_token")),
}


def social_sign_in_check(platform: str, credentials: Path) -> dict:
    """The saved sign-in is there, private and complete; `auth` proved it signs in when saved."""
    file_name, keys = SOCIAL_SIGN_INS[platform]
    name, saved = f"{platform}-sign-in", credentials / file_name
    fix = f"run `channelsmith auth {platform}` in your own terminal"
    if not saved.is_file():
        return check(name, False, f"{saved} is missing", fix)
    if is_shared(saved):
        return check(name, False, f"{saved} readable by others", f"chmod 600 {saved}")
    try:
        stored = json.loads(saved.read_text(encoding="utf-8"))
    except ValueError:
        stored = None
    if not isinstance(stored, dict) or not all(stored.get(key) for key in keys):
        return check(name, False, f"{saved} is not a complete sign-in", fix)
    return check(name, True, str(saved))


def tiktok_app_check(credentials: Path) -> dict:
    app_file = credentials / TIKTOK_APP
    fix = f"save your TikTok app's client_key and client_secret as JSON in {app_file}"
    return check("tiktok-app", app_file.is_file(), str(app_file), fix)


def oauth_files_check(credentials: Path) -> dict:
    files = [
        credentials / name for name in (CLIENT_SECRET, TOKEN) if (credentials / name).is_file()
    ]
    shared = [str(path) for path in files if is_shared(path)]
    detail = f"{', '.join(shared)} readable by others" if shared else "owner-only"
    return check("oauth-files-private", not shared, detail, f"chmod 600 {' '.join(shared)}")


def is_shared(path: Path) -> bool:
    return bool(stat.S_IMODE(path.stat().st_mode) & 0o077)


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
