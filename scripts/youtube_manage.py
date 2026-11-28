"""Channel management on YouTube through yutu: one approved queue item per action (design §8.9).

The owner approves each action in their own terminal (`channel-manager approve`); `apply_action`
runs yutu only for an item stored with `confirmed_by: terminal`. That approval is the "specific
and express consent" YouTube's API policy asks for before an automated like or edit.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import approval_queue
import yaml
from brake import ensure_not_braked
from channel_profile import credentials_dir, load_channel_profile
from engage import posting_lock
from quota import DAILY_UNITS, record_usage, usage
from terminal_approval import CONFIRMED_BY
from tools import Runner, ToolError, run_tool
from workspace import find_workspace
from youtube_publish import AUTH_HINT, json_starts, resource_id, yutu_env

from providers import ProviderError

KIND = "manage"
# Every API write these actions make costs 50 units of the daily Data API quota (design §6.1).
WRITE_UNITS = 50
TITLE_MAX = 100
DESCRIPTION_MAX = 5000
CHANNEL_DESCRIPTION_MAX = 1000
WORDS_MAX = 500
# YouTube refuses these in titles and descriptions; yutu's comma-separated flags break on a quote.
FORBIDDEN_IN_TEXT = "<>"
FORBIDDEN_IN_WORDS = ',"'
WORDS_RULE = f"a list of words without commas or quotes, up to {WORDS_MAX} characters in all"
PRIVACY = ("private", "unlisted", "public")
RATINGS = ("like", "none")
CHANNEL_ID = re.compile(r"UC[A-Za-z0-9_-]{22}")
VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}")
PLAYLIST_ID = re.compile(r"PL[A-Za-z0-9_-]{10,62}")
COUNTRY = re.compile(r"[A-Z]{2}")
LANGUAGE = re.compile(r"[a-z]{2,3}(-[A-Za-z0-9]{2,8})*")
Check = Callable[[object], bool]


def matches(pattern: re.Pattern) -> Check:
    return lambda value: isinstance(value, str) and bool(pattern.fullmatch(value))


def line_up_to(limit: int) -> Check:
    """One printable line: no control character can hide the rest of the owner's approval card."""
    return lambda value: is_text(value, limit) and str(value).isprintable()


def text_up_to(limit: int) -> Check:
    """Printable text that may span lines. YouTube counts a description's limit in bytes."""
    return lambda value: is_text(value, limit) and str(value).replace("\n", "").isprintable()


def is_text(value: object, limit: int) -> bool:
    return (
        isinstance(value, str)
        and bool(value.strip())
        and len(value.encode()) <= limit
        and not set(FORBIDDEN_IN_TEXT) & set(value)
    )


def one_of(choices: tuple[str, ...]) -> Check:
    return lambda value: isinstance(value, str) and value in choices


def words(value: object) -> bool:
    """A list of keywords or tags. yutu takes them as one comma-separated flag."""
    return (
        isinstance(value, list)
        and bool(value)
        and all(is_word(word) for word in value)
        and len(",".join(value)) <= WORDS_MAX
    )


def is_word(word: object) -> bool:
    return (
        isinstance(word, str)
        and bool(word.strip())
        and word.isprintable()
        and not set(FORBIDDEN_IN_WORDS) & set(word)
    )


def category(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


@dataclass(frozen=True)
class Field:
    flag: str
    is_valid: Check
    rule: str


@dataclass(frozen=True)
class Action:
    """One yutu write: its command, the fields it needs and the fields it may change."""

    command: tuple[str, ...]
    required: dict[str, Field]
    optional: dict[str, Field] = field(default_factory=dict)
    fixed: tuple[str, ...] = ()
    prints_json: bool = True
    is_update: bool = False
    # A field whose flag makes yutu send one more API write, so the action costs 50 units more.
    extra_write: str | None = None


CHANNEL = Field("--channelId", matches(CHANNEL_ID), "a channel id (UC…, 24 characters)")
VIDEO = Field("--id", matches(VIDEO_ID), "an 11-character video id")
TITLE = Field("--title", line_up_to(TITLE_MAX), f"one line up to {TITLE_MAX} bytes, without < or >")
DESCRIPTION = Field(
    "--description",
    text_up_to(DESCRIPTION_MAX),
    f"text up to {DESCRIPTION_MAX} bytes, without < or >",
)
PRIVACY_FIELD = Field("--privacy", one_of(PRIVACY), f"one of {list(PRIVACY)}")
PLAYLIST = Field("--playlistId", matches(PLAYLIST_ID), "a playlist id (PL…)")

ACTIONS = {
    "channel-update": Action(
        command=("channel", "update"),
        is_update=True,
        required={"channel_id": Field("--id", CHANNEL.is_valid, CHANNEL.rule)},
        optional={
            "description": Field(
                "--description",
                text_up_to(CHANNEL_DESCRIPTION_MAX),
                f"text up to {CHANNEL_DESCRIPTION_MAX} bytes, without < or >",
            ),
            "keywords": Field("--keywords", words, WORDS_RULE),
            "country": Field("--country", matches(COUNTRY), "a 2-letter country code"),
            "default_language": Field("--defaultLanguage", matches(LANGUAGE), "a BCP 47 language"),
        },
    ),
    "video-update": Action(
        command=("video", "update"),
        is_update=True,
        extra_write="playlist_id",
        required={"video_id": VIDEO},
        optional={
            "title": TITLE,
            "description": DESCRIPTION,
            "tags": Field("--tags", words, WORDS_RULE),
            "category_id": Field("--categoryId", category, "a YouTube category number"),
            "privacy": PRIVACY_FIELD,
            "playlist_id": PLAYLIST,
        },
    ),
    "video-like": Action(
        command=("video", "rate"),
        required={
            "video_id": Field("--ids", VIDEO.is_valid, VIDEO.rule),
            "rating": Field("--rating", one_of(RATINGS), f"one of {list(RATINGS)}"),
        },
        prints_json=False,
    ),
    "playlist-create": Action(
        command=("playlist", "insert"),
        required={"channel_id": CHANNEL, "title": TITLE, "privacy": PRIVACY_FIELD},
        optional={"description": DESCRIPTION},
    ),
    "playlist-add": Action(
        command=("playlistItem", "insert"),
        required={
            "channel_id": CHANNEL,
            "playlist_id": PLAYLIST,
            "video_id": Field("--kVideoId", VIDEO.is_valid, VIDEO.rule),
        },
        fixed=("--kind=video",),
    ),
}


def queue_action(channel_md: Path, action: dict) -> Path:
    """Queue one management action for the owner's approval.

    Raises ValueError for a channel that is not on YouTube or an action `validate_action` refuses.
    """
    if load_channel_profile(channel_md)["platform"] != "youtube":
        raise ValueError("channel management runs through the YouTube API: YouTube channels only")
    action = validate_action(action)
    return approval_queue.add_item(
        channel_md.parent,
        kind=KIND,
        title=action_title(action),
        body=describe_action(action),
        origin="manage",
        payload={"action": action},
    )


def validate_action(action: object) -> dict:
    """The action with its fields checked. Raises ValueError naming every problem."""
    name = action.get("action") if isinstance(action, dict) else None
    spec = ACTIONS.get(str(name))
    if spec is None:
        raise ValueError(
            f"action must be one of {list(ACTIONS)}, in a mapping with its fields; got {name!r}"
        )

    fields = {**spec.required, **spec.optional}
    given = {name: value for name, value in action.items() if name != "action"}
    problems = [
        f"{name} is not a field of {action['action']}" for name in given if name not in fields
    ]
    problems += [f"{name} is missing" for name in spec.required if name not in given]
    problems += [
        f"{name} must be {fields[name].rule}, got {value!r}"
        for name, value in given.items()
        if name in fields and not fields[name].is_valid(value)
    ]
    if spec.is_update and not any(name in given for name in spec.optional):
        problems.append(f"nothing to change: give one of {list(spec.optional)}")
    if problems:
        raise ValueError(f"{action['action']}: " + "; ".join(problems))
    return action


def action_title(action: dict) -> str:
    target = action.get("video_id") or action.get("playlist_id") or action.get("channel_id")
    return f"{action['action']} {target}"


def describe_action(action: dict) -> str:
    """Every field of the action, as the owner reads it before approving."""
    return yaml.safe_dump(action, sort_keys=False, allow_unicode=True)


def apply_approved(channel_md: Path, *, runner: Runner | None = None, now: datetime) -> dict:
    """Apply every manage item the owner approved in this channel's queue.

    One failure is reported and the others still run.
    """
    approved = approval_queue.items(channel_md.parent, kind=KIND, status="approved")
    results, errors = [], []
    for item in approved:
        try:
            outcome = apply_action(channel_md, Path(item["path"]), runner=runner, now=now)
            results.append({"item": item["path"], **outcome})
        except (ValueError, LookupError, ProviderError, ToolError, OSError) as error:
            errors.append({"item": item["path"], "error": f"{type(error).__name__}: {error}"})
    return {"results": results, "errors": errors}


def apply_action(
    channel_md: Path, item_path: Path, *, runner: Runner | None = None, now: datetime
) -> dict:
    """Run the yutu command of an action the owner approved; record the outcome on the item.

    Raises ValueError when the item is not an approved manage item of this channel's queue, was
    already applied, changed since its approval, or the channel is braked; ProviderError when
    today's quota cannot pay for it. A failed run marks the item failed and raises.
    """
    profile = load_channel_profile(channel_md)
    workspace = find_workspace(channel_md)
    ensure_not_braked(workspace, profile["id"])
    if item_path.resolve().parent != (channel_md.parent / "queue").resolve():
        raise ValueError(f"{item_path} is not in this channel's queue")

    credentials = credentials_dir(profile["credentials"], channel_md.parent)
    with posting_lock(item_path):
        action = approved_action(item_path)
        units = quota_units(action)
        if usage(workspace, bucket="data", now=now) + units > DAILY_UNITS:
            raise ProviderError(f"YouTube quota: fewer than {units} units left today")
        try:
            output = run_tool(
                manage_argv(action), step=KIND, runner=runner, env=yutu_env(credentials)
            )
        except Exception as error:
            failure = f"{error}; {AUTH_HINT}" if isinstance(error, ToolError) else str(error)
            approval_queue.set_outcome(item_path, "failed", details={"error": failure}, now=now)
            raise
        finally:
            record_usage(workspace, bucket="data", units=units, now=now)
        details = {"action": action["action"], "id": changed_resource(output)}
        approval_queue.set_outcome(item_path, "published", details=details, now=now)
    return {"status": "published", **details}


def approved_action(item_path: Path) -> dict:
    """The action of an item the owner approved, checked again: the item is a file.

    Raises ValueError unless it is a manage item approved in the owner's terminal whose payload
    is still the one they approved.
    """
    item = approval_queue.read_item(item_path)
    if item.get("kind") != KIND:
        raise ValueError(f"{item_path} is not a manage item")
    if item.get("status") in approval_queue.OUTCOMES:
        raise ValueError(f"{item_path} is already {item['status']}")
    if item.get("status") != "approved" or item.get("confirmed_by") != CONFIRMED_BY:
        raise ValueError(f"{item_path} is not approved: the owner runs `channel-manager approve`")
    payload = item.get("payload")
    if item.get("payload_sha256") != approval_queue.payload_digest(payload):
        raise ValueError(f"{item_path} changed after the owner approved it: queue it again")
    return validate_action(payload.get("action") if isinstance(payload, dict) else None)


def quota_units(action: dict) -> int:
    extra_write = ACTIONS[action["action"]].extra_write
    return WRITE_UNITS * (2 if extra_write in action else 1)


def manage_argv(action: dict) -> list[str]:
    """The yutu command for a validated action. Each value rides on its flag as `--flag=value`,
    so a value that starts with `-` (video ids may) is never read as a flag."""
    spec = ACTIONS[action["action"]]
    fields = {**spec.required, **spec.optional}
    flags = [
        f"{fields[name].flag}={flag_value(value)}"
        for name, value in action.items()
        if name in fields
    ]
    output = ["--output=json"] if spec.prints_json else []
    return ["yutu", *spec.command, *spec.fixed, *flags, *output, "--yes"]


def flag_value(value: object) -> str:
    return ",".join(value) if isinstance(value, list) else str(value)


def changed_resource(output: str) -> str | None:
    """The id of the resource yutu printed, such as a new playlist; None when it printed none."""
    return next(filter(None, map(resource_id, json_starts(output))), None)
