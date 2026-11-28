"""YouTube comments on the owner's channel through the Data API (design §8.7), on the yutu sign-in.

Reads cost 1 unit per page and each write 50 (`comments.insert`, `comments.setModerationStatus`);
every call is logged in the `data` quota bucket, and a write that would pass the daily quota is
refused before it is sent.
"""

import json
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlencode

from google_signin import GoogleSignIn, Http, error_message, http_request, json_answer
from quota import DAILY_UNITS, record_usage, usage
from snapshot import parse_instant

from providers import ProviderError

API_ROOT = "https://www.googleapis.com/youtube/v3"
PAGE_SIZE = 100
READ_UNITS = 1
WRITE_UNITS = 50
MODERATION_STATUSES = ("published", "rejected", "heldForReview")
HELD_STATUSES = ("heldForReview", "likelySpam")


class CommentsClient:
    def __init__(
        self,
        credentials: Path,
        workspace: Path,
        *,
        http: Http = http_request,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ):
        self.signin = GoogleSignIn(credentials, http=http, now=now)
        self.workspace = workspace
        self.http = http
        self.now = now

    def my_channel_id(self) -> str:
        """The signed-in channel's id (1 unit)."""
        items = self.call("GET", "/channels?part=id&mine=true", body=None, units=READ_UNITS).get(
            "items", []
        )
        if not items:
            raise ProviderError(
                "the YouTube sign-in has no channel: run `channel-manager auth youtube` with the channel's account"
            )
        return items[0]["id"]

    def threads(self, channel_id: str, *, since: datetime) -> list[dict]:
        """Top-level comments since `since`, newest first, without the channel's own and without
        threads it may have answered (a thread with more replies than the list embeds counts as
        answered, so no comment gets a second reply)."""
        found, page = [], None
        while True:
            answer = self.list_page(channel_id, order="time", pageToken=page)
            items = answer.get("items", [])
            fresh = [item for item in items if parse_instant(top(item)["publishedAt"]) >= since]
            found += [comment(item) for item in fresh if not skip_thread(item, channel_id)]
            page = answer.get("nextPageToken")
            if not page or len(fresh) < len(items):
                return found

    def held(self, channel_id: str, status: str) -> list[dict]:
        """Comments YouTube held for review or marked likely spam (owner sign-in required)."""
        if status not in HELD_STATUSES:
            raise ValueError(f"held status must be one of {HELD_STATUSES}, got {status!r}")
        found, page = [], None
        while True:
            answer = self.list_page(channel_id, moderationStatus=status, pageToken=page)
            found += [comment(item) for item in answer.get("items", [])]
            page = answer.get("nextPageToken")
            if not page:
                return found

    def reply(self, parent_id: str, text: str, *, quote: str) -> str:
        """Post one reply under a top-level comment; returns the reply's id."""
        # shortcut: unlike the Bluesky and Mastodon clients, the parent's text is not checked
        # against the approved `quote` (a 1-unit comments.list call); add it with that read.
        body = {"snippet": {"parentId": parent_id, "textOriginal": text}}
        answer = self.call(
            "POST", "/comments?part=snippet", body=json.dumps(body).encode(), units=WRITE_UNITS
        )
        return answer["id"]

    def moderate(self, comment_ids: list[str], status: str) -> None:
        if status not in MODERATION_STATUSES:
            raise ValueError(
                f"moderation status must be one of {MODERATION_STATUSES}, got {status!r}"
            )
        query = urlencode({"id": ",".join(comment_ids), "moderationStatus": status})
        self.call("POST", f"/comments/setModerationStatus?{query}", body=b"", units=WRITE_UNITS)

    def list_page(self, channel_id: str, **params) -> dict:
        query = {
            "part": "snippet,replies",
            "allThreadsRelatedToChannelId": channel_id,
            "maxResults": PAGE_SIZE,
            "textFormat": "plainText",
            **{key: value for key, value in params.items() if value},
        }
        return self.call("GET", f"/commentThreads?{urlencode(query)}", body=None, units=READ_UNITS)

    def call(self, method: str, path: str, *, body: bytes | None, units: int) -> dict:
        if usage(self.workspace, bucket="data", now=self.now()) + units > DAILY_UNITS:
            raise ProviderError(f"YouTube Data API quota spent for today ({DAILY_UNITS} units)")
        headers = {**self.signin.headers(), "Content-Type": "application/json"}
        status, answer_body = self.http(method, API_ROOT + path, headers=headers, body=body)
        record_usage(self.workspace, bucket="data", units=units, now=self.now())
        answer = json_answer(status, answer_body)
        if status not in (200, 204):
            raise ProviderError(f"YouTube comments API error {status}: {error_message(answer)}")
        return answer


def top(item: dict) -> dict:
    return item["snippet"]["topLevelComment"]["snippet"]


def comment(item: dict) -> dict:
    snippet = top(item)
    return {
        "comment_id": item["snippet"]["topLevelComment"]["id"],
        "video_id": item["snippet"].get("videoId"),
        "author": snippet.get("authorDisplayName"),
        "author_channel_id": (snippet.get("authorChannelId") or {}).get("value"),
        "text": snippet.get("textOriginal", ""),
        "published_at": snippet["publishedAt"],
        "like_count": snippet.get("likeCount", 0),
    }


def skip_thread(item: dict, channel_id: str) -> bool:
    replies = (item.get("replies") or {}).get("comments", [])
    total = item["snippet"].get("totalReplyCount", len(replies))
    by_channel = any(
        (reply["snippet"].get("authorChannelId") or {}).get("value") == channel_id
        for reply in replies
    )
    own = (top(item).get("authorChannelId") or {}).get("value") == channel_id
    return own or by_channel or total > len(replies)
