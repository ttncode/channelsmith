"""Read and validate `videos/<id>/package.yaml`, the metadata a video is published with.

The LLM writes titles, descriptions and tags; code checks them against the platform's limits
(`platforms/<platform>.yaml`).
"""

import re
from datetime import datetime
from pathlib import Path

import yaml
from platform_rules import platform_rules
from snapshot import format_instant, parse_instant


def format_timestamp(seconds: float) -> str:
    """`m:ss`, or `h:mm:ss` from one hour, as YouTube chapter lines use."""
    whole = int(seconds)
    hours, rest = divmod(whole, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


YOUTUBE_PRIVACY = ("private", "unlisted", "public")
TIKTOK_PRIVACY = ("PUBLIC_TO_EVERYONE", "MUTUAL_FOLLOW_FRIENDS", "FOLLOWER_OF_CREATOR", "SELF_ONLY")
LANGUAGE = re.compile(r"[a-z]{2,3}(-[A-Za-z0-9]{2,8})*")
MENTION = re.compile(r"(?<!\w)@\w")


def read_package(path: Path, *, platform: str, now: datetime) -> dict:
    """The validated `videos/<id>/package.yaml` for one platform (the package skill writes it).

    Raises ValueError naming the field that is missing or wrong.
    """
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    expect(isinstance(data, dict), f"{path} must be a mapping")
    expect(
        isinstance(data.get("ai_disclosure"), bool),
        "ai_disclosure must be true or false (design §8.5 policy check)",
    )
    if platform == "youtube":
        return youtube_package(data, path.parent, now)
    if platform == "instagram":
        return instagram_package(data)
    return tiktok_package(data)


def youtube_package(data: dict, video_dir: Path, now: datetime) -> dict:
    limits = platform_rules("youtube")["limits"]
    title, description = data.get("title"), data.get("description", "")
    expect(
        isinstance(title, str)
        and 0 < len(title) <= limits["title_characters"]
        and not set(title) & {"<", ">"},
        f"title must be 1–{limits['title_characters']} characters without < or >",
    )
    expect(
        isinstance(description, str)
        and len(description) <= limits["description_characters"]
        and not set(description) & {"<", ">"},
        f"description must be text up to {limits['description_characters']} characters "
        "without < or >",
    )
    tags = data.get("tags", [])
    expect(
        isinstance(tags, list) and all(isinstance(tag, str) and "," not in tag for tag in tags),
        "tags must be a list of words without commas",
    )
    expect(
        tags_length(tags) <= limits["tags_characters"],
        f"tags add up to {tags_length(tags)} characters, the limit is {limits['tags_characters']}",
    )
    expect(
        isinstance(data.get("category_id"), int), "category_id must be the YouTube category number"
    )
    privacy = data.get("privacy", "private")
    expect(
        privacy in YOUTUBE_PRIVACY,
        f"privacy must be one of {list(YOUTUBE_PRIVACY)}, got {privacy!r}",
    )
    made_for_kids = data.get("made_for_kids", False)
    expect(isinstance(made_for_kids, bool), "made_for_kids must be true or false")
    language = data.get("language")
    expect(
        language is None or is_language(language),
        "language must be a BCP 47 tag such as en or vi",
    )
    captions = file_inside(data.get("captions"), video_dir, "captions")
    captions_language = data.get("captions_language")
    expect(
        captions is None or is_language(captions_language),
        "captions needs captions_language, a BCP 47 tag such as en or vi",
    )
    return {
        "title": title,
        "description": description,
        "tags": tags,
        "category_id": data["category_id"],
        "language": language,
        "privacy": privacy,
        "publish_at": scheduled_time(data.get("publish_at"), privacy, now),
        "made_for_kids": made_for_kids,
        "ai_disclosure": data["ai_disclosure"],
        "thumbnail": file_inside(data.get("thumbnail"), video_dir, "thumbnail"),
        "captions": captions,
        "captions_language": captions_language if captions else None,
        "playlist_id": data.get("playlist_id"),
    }


def is_language(value: object) -> bool:
    return isinstance(value, str) and LANGUAGE.fullmatch(value) is not None


def tags_length(tags: list[str]) -> int:
    """As YouTube counts them: a separator between tags, and quotes around a tag with a space."""
    quotes = sum(2 for tag in tags if " " in tag)
    return sum(len(tag) for tag in tags) + quotes + max(0, len(tags) - 1)


def scheduled_time(publish_at, privacy: str, now: datetime) -> str | None:
    if publish_at is None:
        return None
    expect(
        privacy == "private", "publish_at needs privacy: private (YouTube schedules private videos)"
    )
    instant = parse_instant(str(publish_at))
    expect(instant > now, f"publish_at {publish_at} is not in the future")
    return format_instant(instant)


def release_time(package: dict) -> str:
    """When the post goes public, as the owner reads it on the approval card."""
    if package.get("publish_at"):
        return package["publish_at"]
    if package.get("privacy") == "private":
        return "not scheduled, stays private until you change it in YouTube Studio"
    return "on upload"


def file_inside(name, video_dir: Path, field: str) -> str | None:
    """A path relative to the video's folder that stays inside it."""
    if name is None:
        return None
    resolved = (video_dir / str(name)).resolve()
    expect(
        not Path(str(name)).is_absolute() and resolved.is_relative_to(video_dir.resolve()),
        f"{field} must be a file inside the video's folder",
    )
    return str(name)


def tiktok_package(data: dict) -> dict:
    """TikTok: privacy has no default; comment, Duet and Stitch start off (design §6.2)."""
    expect(
        data.get("privacy_level") in TIKTOK_PRIVACY,
        f"privacy_level must be chosen by the owner: one of {list(TIKTOK_PRIVACY)}",
    )
    switches = {
        name: data.get(name, False) for name in ("allow_comment", "allow_duet", "allow_stitch")
    }
    for name, value in switches.items():
        expect(isinstance(value, bool), f"{name} must be true or false")
    return {
        **caption_fields(data, platform_rules("tiktok")["limits"]),
        "privacy_level": data["privacy_level"],
        **switches,
    }


def instagram_package(data: dict) -> dict:
    limits = platform_rules("instagram")["limits"]
    fields = caption_fields(data, limits)
    expect(
        post_text(fields).count("#") <= limits["hashtags"],
        f"Instagram allows {limits['hashtags']} hashtags",
    )
    expect(
        len(MENTION.findall(post_text(fields))) <= limits["mentions"],
        f"Instagram allows {limits['mentions']} @ mentions",
    )
    share_to_feed = data.get("share_to_feed", True)
    expect(isinstance(share_to_feed, bool), "share_to_feed must be true or false")
    return {**fields, "share_to_feed": share_to_feed}


def caption_fields(data: dict, limits: dict) -> dict:
    """What a caption-style post has on every platform; the limit covers caption plus hashtags."""
    caption, hashtags = data.get("caption", ""), data.get("hashtags", [])
    limit = limits["caption_utf16_units"]
    expect(isinstance(caption, str), f"caption must be text up to {limit} characters")
    expect(
        isinstance(hashtags, list) and all(isinstance(tag, str) for tag in hashtags),
        "hashtags must be a list",
    )
    length = utf16_units(post_text({"caption": caption, "hashtags": hashtags}))
    expect(
        length <= limit,
        f"caption and hashtags add up to {length} characters, the limit is {limit}",
    )
    return {
        "caption": caption,
        "hashtags": hashtags,
        "cover_time_s": float(data.get("cover_time_s", 0)),
        "ai_disclosure": data["ai_disclosure"],
    }


def post_text(package: dict) -> str:
    """The caption as it is pasted: the text, a blank line, then the hashtags."""
    hashtags = " ".join(f"#{tag.lstrip('#')}" for tag in package["hashtags"])
    return f"{package['caption']}\n\n{hashtags}".strip()


def utf16_units(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def expect(condition: bool, message: str) -> None:
    """Raise ValueError (bad owner input, exit 2 in the CLI) when `condition` is false."""
    if not condition:
        raise ValueError(message)
