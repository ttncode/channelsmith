"""Create the channels workspace layout and find the active channel (design §3)."""

import shutil
from pathlib import Path

import yaml
from channel_profile import (
    ChannelProfileError,
    merge_profile,
    read_front_matter,
    validate_channel_profile,
)

CONFIG = Path(".channel-manager") / "config.yaml"
BRAND_TEMPLATE = Path(__file__).resolve().parent.parent / "templates" / "brand.md"
CHANNEL_DIRS = (
    "research",
    "trends",
    "ideas",
    "assets",
    "videos",
    "queue",
    "published",
    "comments",
    "analytics",
)


def init_workspace(root: Path) -> Path:
    """Create `.channel-manager/config.yaml`, `shared/` and `brands/`. An existing config is kept."""
    (root / CONFIG).parent.mkdir(parents=True, exist_ok=True)
    if not (root / CONFIG).exists():
        (root / CONFIG).write_text("default_channel: null\n", encoding="utf-8")

    (root / "shared").mkdir(exist_ok=True)
    (root / "brands").mkdir(exist_ok=True)
    return root


def add_brand(root: Path, brand: str) -> Path:
    """Create `brands/<brand>/brand.md` from the template unless it exists; return its path.

    Raises ValueError if `brand` is not a single directory name.
    """
    validate_brand_name(brand)
    brand_md = root / "brands" / brand / "brand.md"
    if not brand_md.exists():
        brand_md.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(BRAND_TEMPLATE, brand_md)
    return brand_md


def validate_brand_name(brand: str) -> None:
    if brand in {"", ".", ".."} or Path(brand).name != brand:
        raise ValueError(f"brand must be a single directory name, got {brand!r}")


def add_channel(
    root: Path, brand: str, *, platform: str, handle: str, language: str, presentation: str
) -> Path:
    """Create a channel's directories and `channel.md`; return the `channel.md` path.

    The profile is validated against the brand before anything is written.
    Raises ValueError for a bad brand name, LookupError if the brand has no `brand.md`,
    FileExistsError if the channel exists, ChannelProfileError if the profile is invalid.
    """
    validate_brand_name(brand)
    brand_md = root / "brands" / brand / "brand.md"
    if not brand_md.is_file():
        raise LookupError(f"no brand {brand!r}: {brand_md} does not exist")

    front_matter = build_channel_front_matter(platform, handle, language, presentation)
    channel_dir = root / "brands" / brand / "channels" / front_matter["id"]
    channel_md = channel_dir / "channel.md"
    if channel_md.exists():
        raise FileExistsError(channel_md)

    problems = validate_channel_profile(
        merge_profile(read_front_matter(brand_md), front_matter), channel_dir.absolute()
    )
    if problems:
        raise ChannelProfileError(f"{channel_md}: " + "; ".join(problems))

    for name in CHANNEL_DIRS:
        (channel_dir / name).mkdir(parents=True, exist_ok=True)
    channel_md.write_text(
        f"---\n{yaml.safe_dump(front_matter, sort_keys=False)}---\n", encoding="utf-8"
    )
    return channel_md


def build_channel_front_matter(
    platform: str, handle: str, language: str, presentation: str
) -> dict:
    handle = handle if handle.startswith("@") else f"@{handle}"
    channel_id = f"{platform}-{handle[1:]}"
    front_matter = {
        "id": channel_id,
        "platform": platform,
        "handle": handle,
        "extends": "../../brand.md",
        "language": language,
        "presentation": presentation,
        "credentials": f"~/.config/channel-manager/{channel_id}/",
    }
    if platform == "youtube":
        front_matter["account"] = {"brand_account": True}
    if platform == "tiktok":
        front_matter["account"] = {"type": "personal"}
    return front_matter


def resolve_channels(start: Path) -> list[Path]:
    """Return the `channel.md` files a command run from `start` applies to.

    Order: the nearest `channel.md` walking up; inside `brands/<brand>/`, all that brand's
    channels; otherwise the sticky `default_channel`; otherwise none.
    Raises LookupError outside a workspace or when the default names a missing channel.
    """
    start = start.absolute()
    start = start if start.is_dir() else start.parent
    root = find_workspace(start)

    nearest = find_nearest_channel(start, root)
    if nearest:
        return [nearest]

    brand_dir = find_brand_dir(start, root)
    if brand_dir:
        return sorted(brand_dir.glob("channels/*/channel.md"))

    default_channel = read_config(root).get("default_channel")
    return [find_channel(root, default_channel)] if default_channel else []


def find_workspace(start: Path) -> Path:
    """Return the nearest directory at or above `start` holding `.channel-manager/config.yaml`."""
    for directory in [start, *start.parents]:
        if (directory / CONFIG).is_file():
            return directory
    raise LookupError(f"not inside a channel-manager workspace: no {CONFIG} above {start}")


def find_nearest_channel(start: Path, root: Path) -> Path | None:
    for directory in [start, *start.parents]:
        if (directory / "channel.md").is_file():
            return directory / "channel.md"
        if directory == root:
            return None
    return None


def find_brand_dir(start: Path, root: Path) -> Path | None:
    parts = start.relative_to(root).parts
    if len(parts) >= 2 and parts[0] == "brands":
        return root / "brands" / parts[1]
    return None


def find_channel(root: Path, channel_id: str) -> Path:
    """Return `brands/*/channels/<channel_id>/channel.md`, matched by exact directory name.

    Raises LookupError if no channel, or more than one brand, has that id.
    """
    matches = [
        channel_md
        for channel_md in sorted(root.glob("brands/*/channels/*/channel.md"))
        if channel_md.parent.name == channel_id
    ]
    if not matches:
        raise LookupError(f"no channel {channel_id!r} in {root}")
    if len(matches) > 1:
        raise LookupError(f"more than one channel has id {channel_id!r}: {matches}")
    return matches[0]


def use_channel(root: Path, channel_id: str) -> None:
    """Make `channel_id` the sticky default; other config keys are kept, YAML comments are not."""
    find_channel(root, channel_id)

    config = read_config(root)
    config["default_channel"] = channel_id
    (root / CONFIG).write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")


def read_config(root: Path) -> dict:
    return yaml.safe_load((root / CONFIG).read_text(encoding="utf-8")) or {}
