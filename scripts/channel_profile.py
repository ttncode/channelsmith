"""Load, inherit and validate a channel profile: the front matter of `channel.md` (design §3)."""

import copy
import re
from pathlib import Path

import yaml

FRONT_MATTER_FENCE = "---"

# Only the defaults the design states: §5.2 (replies stay off) and decision 9 (transcripts).
DEFAULTS = {
    "auto_approve": {"replies": []},
    "providers": {"transcripts": "auto"},
}

CHOICES = {
    "platform": {"youtube", "tiktok", "instagram", "bluesky", "mastodon"},
    "presentation": {"faceless", "on-camera", "hybrid"},
    "auto_approve.publish": {"after-batch", "never"},
    "notify": {"slack", "ntfy", "none"},
    "providers.research": {"yt-official", "scrapecreators", "apify", "tiktok-api", "manual"},
    "providers.transcripts": {"auto", "manual"},
}
FORMATS = {"short", "long"}
REPLY_KINDS = {"faq"}
TIKTOK_ACCOUNT_TYPES = {"personal", "business"}
LANGUAGE_PATTERN = re.compile(r"[a-z]{2,3}(-[A-Za-z0-9]{2,8})*")
REGION_PATTERN = re.compile(r"[A-Z]{2}")
VIDEO_PLATFORMS = ("youtube", "tiktok", "instagram")
SOCIAL_PLATFORMS = ("bluesky", "mastodon")
# The token goes to this host: a plain DNS name only, no IP address, port, path or user info.
INSTANCE_PATTERN = re.compile(
    r"(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}"
)

# channel.md sits at <workspace>/brands/<brand>/channels/<id>/channel.md
WORKSPACE_LEVELS_ABOVE_CHANNEL_DIR = 3


class ChannelProfileError(ValueError):
    """A channel or brand file is unreadable, or the merged profile breaks the schema."""


def load_channel_profile(channel_md: Path) -> dict:
    """Return the channel profile merged over its `extends` brand front matter, with defaults.

    Raises ChannelProfileError listing every problem found.
    """
    channel_md = channel_md.absolute()
    channel = read_front_matter(channel_md)
    brand = read_brand(channel_md, channel.get("extends"))
    profile = merge_profile(brand, channel)

    problems = validate_channel_profile(profile, channel_md.parent)
    if problems:
        raise ChannelProfileError(f"{channel_md}: " + "; ".join(problems))
    return profile


def read_brand(channel_md: Path, extends: object) -> dict:
    if extends is None:
        return {}
    if not isinstance(extends, str):
        raise ChannelProfileError(f"{channel_md}: extends must be a file path, got {extends!r}")

    brand_md = channel_md.parent / extends
    if not brand_md.is_file():
        raise ChannelProfileError(f"{channel_md}: extends points at a missing file: {brand_md}")
    return read_front_matter(brand_md)


def read_front_matter(path: Path) -> dict:
    """Return the YAML block between the first two `---` lines. Raises ChannelProfileError."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError) as error:
        raise ChannelProfileError(f"{path}: cannot read: {error}") from error

    if not lines or lines[0].strip() != FRONT_MATTER_FENCE:
        raise ChannelProfileError(f"{path}: no front matter (first line must be ---)")

    closing = next(
        (n for n, line in enumerate(lines[1:], 1) if line.strip() == FRONT_MATTER_FENCE), None
    )
    if closing is None:
        raise ChannelProfileError(f"{path}: front matter is not closed by ---")

    try:
        front_matter = yaml.safe_load("\n".join(lines[1:closing]))
    except yaml.YAMLError as error:
        raise ChannelProfileError(f"{path}: invalid YAML in front matter: {error}") from error

    if not isinstance(front_matter, dict):
        raise ChannelProfileError(f"{path}: front matter must be a mapping")
    return front_matter


def merge_profile(brand: dict, channel: dict) -> dict:
    """Deep-merge mappings (channel wins over brand, brand over defaults); lists are replaced."""
    return merge_mappings(merge_mappings(copy.deepcopy(DEFAULTS), brand), channel)


def merge_mappings(base: dict, override: dict) -> dict:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = merge_mappings(merged[key], value)
        else:
            merged[key] = copy.deepcopy(value)
    return merged


TIKTOK_MODES = ("package", "inbox")


def validate_channel_profile(profile: dict, channel_dir: Path) -> list[str]:
    """Return one message per schema problem; an empty list means the profile is valid.

    `channel_dir` must be absolute and sit at `<workspace>/brands/<brand>/channels/<id>/`.
    """
    if not is_in_channel_layout(channel_dir):
        return [f"channel.md must sit in brands/<brand>/channels/<id>/, got {channel_dir}"]

    workspace = channel_dir.parents[WORKSPACE_LEVELS_ABOVE_CHANNEL_DIR]
    return [
        *check_choices(profile),
        *check_identity(profile, channel_dir),
        *check_audience(profile),
        *check_voice(profile),
        *check_account(profile),
        *check_auto_approve(profile),
        *check_publish_settings(profile),
        *check_credentials(profile, channel_dir, workspace),
    ]


def is_in_channel_layout(channel_dir: Path) -> bool:
    return (
        len(channel_dir.parents) > WORKSPACE_LEVELS_ABOVE_CHANNEL_DIR
        and channel_dir.parent.name == "channels"
        and channel_dir.parents[2].name == "brands"
    )


def lookup(profile: dict, field: str):
    value = profile
    for key in field.split("."):
        if not isinstance(value, dict):
            return None
        value = value.get(key)
    return value


def check_choices(profile: dict) -> list[str]:
    return [
        f"{field} must be one of {sorted(allowed)}, got {lookup(profile, field)!r}"
        for field, allowed in CHOICES.items()
        if not isinstance(lookup(profile, field), str) or lookup(profile, field) not in allowed
    ]


def check_identity(profile: dict, channel_dir: Path) -> list[str]:
    handle = profile.get("handle")
    if not isinstance(handle, str) or not handle.startswith("@") or len(handle) < 2:
        return [f"handle must start with @, got {handle!r}"]

    if profile.get("platform") == "mastodon":
        try:
            mastodon_instance(handle)
        except ValueError as error:
            return [str(error)]

    expected_id = f"{profile.get('platform')}-{handle[1:]}"
    if profile.get("id") != expected_id or channel_dir.name != expected_id:
        return [f"id must be {expected_id!r} and match the directory name {channel_dir.name!r}"]
    return []


def mastodon_instance(handle: str) -> str:
    """The instance domain of a Mastodon handle `@user@instance`, lower-cased.

    Raises ValueError when the handle names no user or no plain instance domain.
    """
    user, _, instance = handle.removeprefix("@").partition("@")
    if not user or not INSTANCE_PATTERN.fullmatch(instance.lower()):
        raise ValueError(
            f"a Mastodon handle is @user@instance with the instance a plain domain name, got {handle!r}"
        )
    return instance.lower()


def check_audience(profile: dict) -> list[str]:
    problems = []
    language = profile.get("language")
    if not isinstance(language, str) or not LANGUAGE_PATTERN.fullmatch(language):
        problems.append(f"language must be a BCP 47 tag such as en or pt-BR, got {language!r}")

    regions = profile.get("regions")
    if not is_list_of(regions, lambda region: bool(REGION_PATTERN.fullmatch(region))):
        problems.append(f"regions must be a non-empty list of country codes, got {regions!r}")

    formats = profile.get("formats")
    if not is_list_of(formats, lambda format_name: format_name in FORMATS):
        problems.append(f"formats must be a non-empty list of {sorted(FORMATS)}, got {formats!r}")
    return problems


def is_list_of(value, is_valid) -> bool:
    return (
        isinstance(value, list)
        and bool(value)
        and all(isinstance(item, str) and is_valid(item) for item in value)
    )


def check_voice(profile: dict) -> list[str]:
    if not isinstance(lookup(profile, "voice.persona"), str):
        return ["voice.persona must be text"]
    return []


def check_account(profile: dict) -> list[str]:
    if profile.get("platform") != "tiktok":
        return []

    account_type = lookup(profile, "account.type")
    if not isinstance(account_type, str) or account_type not in TIKTOK_ACCOUNT_TYPES:
        allowed = sorted(TIKTOK_ACCOUNT_TYPES)
        return [f"account.type must be one of {allowed} on tiktok, got {account_type!r}"]
    return []


def check_auto_approve(profile: dict) -> list[str]:
    replies = lookup(profile, "auto_approve.replies")
    if not isinstance(replies, list) or not all(
        isinstance(reply, str) and reply in REPLY_KINDS for reply in replies
    ):
        return [f"auto_approve.replies may only contain faq, got {replies!r}"]
    return []


def check_publish_settings(profile: dict) -> list[str]:
    """The optional `publish.tiktok_mode` and `youtube.oauth_testing`, when present."""
    problems = []
    mode = lookup(profile, "publish.tiktok_mode")
    if mode is not None and mode not in TIKTOK_MODES:
        problems.append(f"publish.tiktok_mode must be one of {list(TIKTOK_MODES)}, got {mode!r}")
    testing = lookup(profile, "youtube.oauth_testing")
    if testing is not None and not isinstance(testing, bool):
        problems.append(f"youtube.oauth_testing must be true or false, got {testing!r}")
    return problems


def credentials_dir(credentials: str, channel_dir: Path) -> Path:
    """The absolute credentials directory; a relative path is read from the channel directory."""
    return (channel_dir.absolute() / Path(credentials).expanduser()).resolve()


def check_credentials(profile: dict, channel_dir: Path, workspace: Path) -> list[str]:
    credentials = profile.get("credentials")
    if not isinstance(credentials, str):
        return [f"credentials must be a directory path, got {credentials!r}"]

    if credentials_dir(credentials, channel_dir).is_relative_to(workspace.resolve()):
        return [f"credentials must live outside the workspace (principle 7), got {credentials!r}"]
    return []
