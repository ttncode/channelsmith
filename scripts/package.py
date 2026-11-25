"""Package helpers computed from the script and the render (design §8.5 step 5).

The LLM writes titles, descriptions and tags; chapter times come from code.
"""

from datetime import datetime
from pathlib import Path

import yaml
from snapshot import format_instant, parse_instant

MIN_CHAPTERS = 3
MIN_CHAPTER_SECONDS = 10
FALLBACK_TITLE_WORDS = 6


def format_timestamp(seconds: float) -> str:
    """`m:ss`, or `h:mm:ss` from one hour, as YouTube chapter lines use."""
    whole = int(seconds)
    hours, rest = divmod(whole, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


def chapters(script: dict, durations: list[float]) -> list[str]:
    """YouTube chapter lines for a long video, one per run of beats lasting 10 s or more.

    `durations` are the beats' spoken lengths in seconds. YouTube needs the first chapter at
    0:00, at least 3 chapters and each 10 s or longer; otherwise there are none.
    """
    if len(durations) != len(script["beats"]):
        raise ValueError("chapters need one duration per beat (0 for a silent beat)")
    if script["format"] != "long":
        return []

    starts, elapsed = [], 0.0
    for beat, duration in zip(script["beats"], durations, strict=True):
        if duration > 0 and (not starts or elapsed - starts[-1][0] >= MIN_CHAPTER_SECONDS):
            starts.append((elapsed, chapter_title(beat)))
        elapsed += duration
    if starts and elapsed - starts[-1][0] < MIN_CHAPTER_SECONDS:
        starts.pop()

    if len(starts) < MIN_CHAPTERS:
        return []
    return [f"{format_timestamp(start)} {title}" for start, title in starts]


def chapter_title(beat: dict) -> str:
    if beat.get("on_screen"):
        return beat["on_screen"]
    words = beat["voiceover"].split()[:FALLBACK_TITLE_WORDS]
    title = " ".join(words).rstrip(".,!?")
    return title[:1].upper() + title[1:]


YOUTUBE_PRIVACY = ("private", "unlisted", "public")
TITLE_MAX = 100
DESCRIPTION_MAX = 5000
CAPTION_MAX = 2200
TIKTOK_PRIVACY = ("PUBLIC_TO_EVERYONE", "MUTUAL_FOLLOW_FRIENDS", "FOLLOWER_OF_CREATOR", "SELF_ONLY")


def read_package(path: Path, *, platform: str, now: datetime) -> dict:
    """The validated `renders/<id>/package.yaml` for one platform (the package skill writes it).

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
    return tiktok_package(data)


def youtube_package(data: dict, render_dir: Path, now: datetime) -> dict:
    title, description = data.get("title"), data.get("description", "")
    expect(
        isinstance(title, str) and 0 < len(title) <= TITLE_MAX and not set(title) & {"<", ">"},
        f"title must be 1–{TITLE_MAX} characters without < or >",
    )
    expect(
        isinstance(description, str) and len(description) <= DESCRIPTION_MAX,
        f"description must be text up to {DESCRIPTION_MAX} characters",
    )
    tags = data.get("tags", [])
    expect(
        isinstance(tags, list) and all(isinstance(tag, str) and "," not in tag for tag in tags),
        "tags must be a list of words without commas",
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
    return {
        "title": title,
        "description": description,
        "tags": tags,
        "category_id": data["category_id"],
        "privacy": privacy,
        "publish_at": scheduled_time(data.get("publish_at"), privacy, now),
        "made_for_kids": made_for_kids,
        "ai_disclosure": data["ai_disclosure"],
        "thumbnail": thumbnail_inside(data.get("thumbnail"), render_dir),
        "playlist_id": data.get("playlist_id"),
    }


def scheduled_time(publish_at, privacy: str, now: datetime) -> str | None:
    if publish_at is None:
        return None
    expect(
        privacy == "private", "publish_at needs privacy: private (YouTube schedules private videos)"
    )
    instant = parse_instant(str(publish_at))
    expect(instant > now, f"publish_at {publish_at} is not in the future")
    return format_instant(instant)


def thumbnail_inside(thumbnail, render_dir: Path) -> str | None:
    """A thumbnail path relative to the render dir that stays inside it."""
    if thumbnail is None:
        return None
    resolved = (render_dir / str(thumbnail)).resolve()
    expect(
        not Path(str(thumbnail)).is_absolute() and resolved.is_relative_to(render_dir.resolve()),
        "thumbnail must be a file inside the render dir",
    )
    return str(thumbnail)


def tiktok_package(data: dict) -> dict:
    """TikTok: privacy has no default; comment, Duet and Stitch start off (design §6.2)."""
    expect(
        data.get("privacy_level") in TIKTOK_PRIVACY,
        f"privacy_level must be chosen by the owner: one of {list(TIKTOK_PRIVACY)}",
    )
    caption = data.get("caption", "")
    expect(
        isinstance(caption, str) and len(caption) <= CAPTION_MAX,
        f"caption must be text up to {CAPTION_MAX} characters",
    )
    hashtags = data.get("hashtags", [])
    expect(
        isinstance(hashtags, list) and all(isinstance(tag, str) for tag in hashtags),
        "hashtags must be a list",
    )
    switches = {
        name: data.get(name, False) for name in ("allow_comment", "allow_duet", "allow_stitch")
    }
    for name, value in switches.items():
        expect(isinstance(value, bool), f"{name} must be true or false")
    return {
        "caption": caption,
        "hashtags": hashtags,
        "privacy_level": data["privacy_level"],
        **switches,
        "cover_time_s": float(data.get("cover_time_s", 0)),
        "ai_disclosure": data["ai_disclosure"],
    }


def expect(condition: bool, message: str) -> None:
    """Raise ValueError (bad owner input, exit 2 in the CLI) when `condition` is false."""
    if not condition:
        raise ValueError(message)
