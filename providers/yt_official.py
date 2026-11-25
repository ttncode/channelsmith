"""YouTube Data API v3 reads with an API key (design §8.2): search, channels, uploads, videos.

Public reads need only GET and a key, so this uses the standard library.
"""

import json
import os
import re
import urllib.error
import urllib.request
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlencode

from quota import DAILY_UNITS, SEARCH_CALLS_PER_DAY, record_usage, usage
from snapshot import format_instant, make_record

from providers import ProviderError

API_ROOT = "https://www.googleapis.com/youtube/v3"
API_KEY_ENV = "YOUTUBE_API_KEY"
API_KEY_FILE = "youtube-api-key"
BATCH_SIZE = 50
TIMEOUT_SECONDS = 30
ISO_DURATION = re.compile(
    r"P(?:(?P<days>\d+)D)?(?:T(?:(?P<hours>\d+)H)?(?:(?P<minutes>\d+)M)?(?:(?P<seconds>\d+)S)?)?"
)
SECONDS_PER = {"days": 86_400, "hours": 3600, "minutes": 60, "seconds": 1}


def parse_iso_duration(text: str) -> int:
    """Seconds in an ISO 8601 duration such as `PT1M5S`. Raises ValueError if malformed."""
    match = ISO_DURATION.fullmatch(text)
    if not match or text in {"P", "PT"}:
        raise ValueError(f"not an ISO 8601 duration: {text!r}")
    return sum(int(value) * SECONDS_PER[part] for part, value in match.groupdict().items() if value)


def read_api_key(credentials_dir: Path) -> str:
    """The key from `$YOUTUBE_API_KEY`, else `<credentials>/youtube-api-key`. Raises ProviderError."""
    key = os.environ.get(API_KEY_ENV) or read_key_file(credentials_dir / API_KEY_FILE)
    if not key:
        raise ProviderError(
            f"no YouTube API key: set {API_KEY_ENV} or write it to {credentials_dir / API_KEY_FILE}"
        )
    return key


def read_key_file(path: Path) -> str | None:
    return path.read_text(encoding="utf-8").strip() if path.is_file() else None


def fetch_json(url: str) -> dict:
    """GET `url` and return its JSON. Raises ProviderError; the URL (and key) is never echoed."""
    try:
        with urllib.request.urlopen(url, timeout=TIMEOUT_SECONDS) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        raise ProviderError(f"YouTube API error {error.code}: {api_message(error)}") from None
    except urllib.error.URLError as error:
        raise ProviderError(f"cannot reach YouTube: {error.reason}") from None
    except OSError as error:
        raise ProviderError(f"cannot reach YouTube: {error}") from None
    except ValueError:
        raise ProviderError("YouTube answered with something that is not JSON") from None


def api_message(error: urllib.error.HTTPError) -> str:
    try:
        return json.load(error)["error"]["message"]
    except (ValueError, KeyError, TypeError):
        return error.reason


class YouTubeReader:
    """Read-only Data API client that logs quota units to the workspace."""

    def __init__(
        self,
        api_key: str,
        workspace: Path,
        *,
        fetch: Callable[[str], dict] = fetch_json,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.api_key = api_key
        self.workspace = workspace
        self.fetch = fetch
        self.now = now

    def search_videos(
        self,
        query: str,
        *,
        published_after: datetime,
        relevance_language: str,
        max_results: int = 50,
    ) -> list[dict]:
        """`search.list` for videos; refuses once 100 searches were logged today (own bucket)."""
        if usage(self.workspace, bucket="search", now=self.now()) >= SEARCH_CALLS_PER_DAY:
            raise ProviderError(f"search.list bucket spent: {SEARCH_CALLS_PER_DAY} calls today")

        response = self.get(
            "search",
            bucket="search",
            part="snippet",
            type="video",
            q=query,
            publishedAfter=format_instant(published_after),
            relevanceLanguage=relevance_language,
            maxResults=max_results,
        )
        return [
            {
                "video_id": item["id"]["videoId"],
                "channel_id": item["snippet"]["channelId"],
                "channel_title": item["snippet"]["channelTitle"],
                "title": item["snippet"]["title"],
            }
            for item in response.get("items", [])
        ]

    def channel_by_handle(self, handle: str) -> dict:
        """`channels.list` by handle. Raises ProviderError when no channel has it."""
        response = self.get(
            "channels", part="snippet,contentDetails,statistics", forHandle=handle.lstrip("@")
        )
        if not response.get("items"):
            raise ProviderError(f"no YouTube channel with handle {handle}")

        item = response["items"][0]
        statistics = item.get("statistics", {})
        hidden = statistics.get("hiddenSubscriberCount")
        return {
            "channel_id": item["id"],
            "handle": handle,
            "title": item["snippet"]["title"],
            "uploads_playlist": item["contentDetails"]["relatedPlaylists"]["uploads"],
            "subscribers": None if hidden else int(statistics.get("subscriberCount", 0)),
        }

    def upload_ids(self, playlist_id: str, limit: int = 30) -> list[str]:
        """The most recent `limit` video ids of an uploads playlist (`playlistItems.list`)."""
        video_ids: list[str] = []
        page_token = None
        while len(video_ids) < limit:
            params = {"part": "contentDetails", "playlistId": playlist_id, "maxResults": BATCH_SIZE}
            if page_token:
                params["pageToken"] = page_token
            response = self.get("playlistItems", **params)
            video_ids += [item["contentDetails"]["videoId"] for item in response.get("items", [])]
            page_token = response.get("nextPageToken")
            if not page_token:
                break
        return video_ids[:limit]

    def video_records(self, video_ids: list[str], *, channel: dict) -> list[dict]:
        """Snapshot records for `video_ids` via `videos.list`, in batches of 50."""
        fetched_at = format_instant(self.now())
        records = []
        for start in range(0, len(video_ids), BATCH_SIZE):
            batch = ",".join(video_ids[start : start + BATCH_SIZE])
            response = self.get("videos", part="snippet,contentDetails,statistics", id=batch)
            records += [
                video_record(item, channel, fetched_at) for item in response.get("items", [])
            ]
        return records

    def channels_by_ids(self, channel_ids: list[str]) -> list[dict]:
        """Handle, subscribers and upload count per channel (`channels.list`, 50 ids a call)."""
        channels = []
        for start in range(0, len(channel_ids), BATCH_SIZE):
            batch = ",".join(channel_ids[start : start + BATCH_SIZE])
            response = self.get("channels", part="snippet,statistics", id=batch)
            channels += [channel_summary(item) for item in response.get("items", [])]
        return channels

    def get(self, endpoint: str, *, bucket: str = "data", **params) -> dict:
        """One API call, refused once 10,000 data units are logged today.

        The unit is logged even when the call fails: YouTube charges failed requests too.
        """
        if bucket == "data" and usage(self.workspace, bucket="data", now=self.now()) >= DAILY_UNITS:
            raise ProviderError(f"YouTube Data API quota spent: {DAILY_UNITS} units today")
        try:
            return self.fetch(f"{API_ROOT}/{endpoint}?{urlencode({**params, 'key': self.api_key})}")
        finally:
            record_usage(self.workspace, bucket=bucket, units=1, now=self.now())


def channel_summary(item: dict) -> dict:
    statistics = item.get("statistics", {})
    hidden = statistics.get("hiddenSubscriberCount")
    return {
        "channel_id": item["id"],
        "handle": item["snippet"].get("customUrl"),
        "title": item["snippet"]["title"],
        "subscribers": None if hidden else optional_int(statistics.get("subscriberCount")),
        "uploads": optional_int(statistics.get("videoCount")),
    }


def video_record(item: dict, channel: dict, fetched_at: str) -> dict:
    statistics = item.get("statistics", {})
    return make_record(
        platform="youtube",
        channel_id=channel["channel_id"],
        channel_handle=channel["handle"],
        video_id=item["id"],
        title=item["snippet"]["title"],
        published_at=item["snippet"]["publishedAt"],
        duration_s=parse_iso_duration(item["contentDetails"]["duration"]),
        views=int(statistics.get("viewCount", 0)),
        likes=optional_int(statistics.get("likeCount")),
        comments=optional_int(statistics.get("commentCount")),
        subscribers=channel.get("subscribers"),
        source="yt-official",
        fetched_at=fetched_at,
    )


def optional_int(value: str | None) -> int | None:
    return None if value is None else int(value)
