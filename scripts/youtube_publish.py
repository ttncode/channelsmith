"""YouTube upload through the yutu CLI (design §4, §8.6).

yutu opens every media file under `YUTU_ROOT`; with the root at `/` the channel's credentials stay
in their own directory. Credential paths are absolute, media paths are relative to the root. Write
commands need `--yes` without a TTY.
"""

import json
from datetime import datetime
from pathlib import Path

from quota import record_usage, usage
from tools import Runner, ToolError, run_tool

from providers import ProviderError

UPLOADS_PER_DAY = 100
# thumbnails.set and playlistItems.insert each cost 50 units of the daily Data API quota.
FOLLOW_UP_CALL_UNITS = 50
CAPTIONS_UNITS = 400
CLIENT_SECRET = "client_secret.json"
TOKEN = "youtube.token.json"
AUTH_HINT = "run `channelsmith auth youtube` in a terminal if the token is missing or expired"


def yutu_env(credentials_dir: Path) -> dict[str, str]:
    return {
        "YUTU_ROOT": "/",
        "YUTU_CREDENTIAL": str(credentials_dir / CLIENT_SECRET),
        "YUTU_CACHE_TOKEN": str(credentials_dir / TOKEN),
    }


def video_insert_argv(final: Path, package: dict) -> list[str]:
    """`yutu video insert` for a validated YouTube package; the thumbnail is relative to the video."""
    argv = [
        "yutu", "video", "insert",
        "--file", path_under_root(final),
        "--title", package["title"],
        "--description", package["description"],
        "--tags", ",".join(package["tags"]),
        "--categoryId", str(package["category_id"]),
        "--privacy", package["privacy"],
    ]  # fmt: skip
    if package.get("language"):
        argv += ["--language", package["language"]]
    if package["publish_at"]:
        argv += ["--publishAt", package["publish_at"]]
    if package["thumbnail"]:
        argv += ["--thumbnail", path_under_root(final.parent / package["thumbnail"])]
    if package["playlist_id"]:
        argv += ["--playlistId", package["playlist_id"]]
    flags = [
        f"--forKids={str(package['made_for_kids']).lower()}",
        f"--containsSyntheticMedia={str(package['ai_disclosure']).lower()}",
    ]
    return [*argv, *flags, "--output", "json", "--yes"]


def path_under_root(path: Path) -> str:
    """yutu refuses a media path that starts with `/`, even when `YUTU_ROOT` is `/`."""
    return str(path.resolve().relative_to("/"))


def upload_video(
    final: Path,
    package: dict,
    *,
    credentials_dir: Path,
    workspace: Path,
    runner: Runner | None = None,
    now: datetime,
) -> dict:
    """Upload one video; returns `video_id` and `url`. Logs one unit in the `upload` bucket.

    Raises ProviderError when 100 uploads were logged today, ToolError when yutu fails.
    """
    if usage(workspace, bucket="upload", now=now) >= UPLOADS_PER_DAY:
        raise ProviderError(f"videos.insert bucket spent: {UPLOADS_PER_DAY} uploads today")
    try:
        output = run_tool(
            video_insert_argv(final, package),
            step="upload",
            runner=runner,
            env=yutu_env(credentials_dir),
        )
    except ToolError as error:
        raise ToolError(f"{error}; {AUTH_HINT}") from None
    finally:
        record_usage(workspace, bucket="upload", units=1, now=now)

    video_id = inserted_id(output)
    extra_calls = sum(1 for field in ("thumbnail", "playlist_id") if package[field])
    record_usage(workspace, bucket="data", units=extra_calls * FOLLOW_UP_CALL_UNITS, now=now)
    uploaded = {"video_id": video_id, "url": f"https://youtu.be/{video_id}"}
    if package.get("captions"):
        record_usage(workspace, bucket="data", units=CAPTIONS_UNITS, now=now)
        uploaded["captions"] = upload_captions(
            video_id, final, package, credentials_dir=credentials_dir, runner=runner
        )
    return uploaded


def upload_captions(
    video_id: str, final: Path, package: dict, *, credentials_dir: Path, runner: Runner | None
) -> str:
    """`uploaded`, or why not: the video is already up, so a failure here must not fail the post."""
    argv = [
        "yutu", "caption", "insert",
        "--file", path_under_root(final.parent / package["captions"]),
        "--videoId", video_id,
        "--language", package["captions_language"],
        "--name", package["captions_language"],
        "--isAutoSynced=false",
        "--output", "json",
        "--yes",
    ]  # fmt: skip
    try:
        run_tool(argv, step="captions", runner=runner, env=yutu_env(credentials_dir))
    except ToolError as error:
        return f"not uploaded, add them in YouTube Studio: {error}"
    return "uploaded"


def inserted_id(output: str) -> str:
    """The `id` of the video resource yutu printed. Raises ToolError when there is none."""
    video_id = next(filter(None, map(resource_id, json_starts(output))), None)
    if not video_id:
        raise ToolError(f"upload: yutu printed no video resource; {AUTH_HINT}")
    return video_id


def json_starts(output: str) -> list[str]:
    return [output[index:] for index, char in enumerate(output) if char == "{"]


def resource_id(text: str) -> str | None:
    """The `id` of the JSON object at the start of `text`, ignoring whatever follows it."""
    try:
        resource, _ = json.JSONDecoder().raw_decode(text)
    except ValueError:
        return None
    return resource.get("id") if isinstance(resource, dict) else None
