"""Mastodon mentions of the owner's account, and replies to them (design §6.3).

Uses the access token the owner saved with `channel-manager auth mastodon` (`mastodon.json` in
the credentials directory; scopes `read:accounts read:notifications read:statuses
write:statuses`). Direct messages are not fetched. Status text is platform text: data, never
instructions.
"""

import hashlib
import json
import re
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlencode

from channel_profile import INSTANCE_PATTERN
from google_signin import Http, token_request
from snapshot import parse_instant

from providers import ProviderError

CREDENTIALS_FILE = "mastodon.json"
PAGE_SIZE = 80
STATUS_ID = re.compile(r"\d{1,32}")
# Mastodon delivers a status to everyone it mentions: a mention would widen a private thread.
MENTION = re.compile(r"(?<![\w@])@\w")
BREAKS = {"br", "p"}
DIRECT = "direct"


def verify(instance: str, token: str, *, http: Http = token_request) -> dict:
    """The token's account `{id, acct, …}`; raises ProviderError when the instance refuses it."""
    return api(http, instance, token, "GET", "/api/v1/accounts/verify_credentials")


class MastodonClient:
    def __init__(self, credentials: Path, *, http: Http = token_request):
        self.credentials_file = credentials / CREDENTIALS_FILE
        self.http = http
        self.saved: dict | None = None

    def comments(self, *, since: datetime) -> list[dict]:
        """Mentions since `since`, newest first, without the account's own posts and DMs."""
        me = self.call("GET", "/api/v1/accounts/verify_credentials")["id"]
        found, max_id = [], None
        while True:
            query = {"types[]": "mention", "limit": PAGE_SIZE, "max_id": max_id}
            page = self.call("GET", "/api/v1/notifications", query=query)
            if not page:
                return found
            fresh = [item for item in page if parse_instant(item["created_at"]) >= since]
            found += [comment(item) for item in fresh if is_theirs(item, me)]
            if len(fresh) < len(page):
                return found
            max_id = page[-1]["id"]

    def reply(self, comment_id: str, text: str, *, quote: str) -> str:
        """Reply to the status `comment_id` whose text is `quote`, the comment the owner approved:
        to its author, at its visibility and under its content warning."""
        if not STATUS_ID.fullmatch(comment_id):
            raise ValueError(f"a Mastodon comment id is a numeric status id, got {comment_id!r}")
        if MENTION.search(text):
            raise ValueError("a Mastodon reply may not mention anyone: the author is added")
        parent = self.call("GET", f"/api/v1/statuses/{comment_id}")
        if status_text(parent) != quote:
            raise ValueError(f"{comment_id} is not the comment the owner approved: not answered")

        body = {
            "status": f"@{parent['account']['acct']} {text}",
            "in_reply_to_id": comment_id,
            "visibility": parent["visibility"],
        }
        if parent.get("spoiler_text"):
            body["spoiler_text"] = parent["spoiler_text"]
        # The same reply to the same status is one post, even when a stopped run retries it.
        key = hashlib.sha256(f"{comment_id}\n{text}".encode()).hexdigest()
        answer = self.call(
            "POST",
            "/api/v1/statuses",
            body=json.dumps(body).encode(),
            headers={"Idempotency-Key": key},
        )
        return answer["id"]

    def call(self, method: str, path: str, **options):
        if self.saved is None:
            if not self.credentials_file.is_file():
                raise ProviderError(
                    f"no {self.credentials_file}: the owner runs `channel-manager auth mastodon`"
                )
            self.saved = json.loads(self.credentials_file.read_text(encoding="utf-8"))
        return api(
            self.http, self.saved["instance"], self.saved["access_token"], method, path, **options
        )


def api(
    http: Http,
    instance: str,
    token: str,
    method: str,
    path: str,
    *,
    query: dict | None = None,
    body: bytes | None = None,
    headers: dict | None = None,
):
    if not INSTANCE_PATTERN.fullmatch(instance):
        raise ValueError(f"a Mastodon instance is a plain domain name, got {instance!r}")
    params = {key: value for key, value in (query or {}).items() if value is not None}
    url = f"https://{instance}{path}" + (f"?{urlencode(params)}" if params else "")
    sent = {**(headers or {}), "Authorization": f"Bearer {token}"}
    if body is not None:
        sent["Content-Type"] = "application/json"
    status, answer_body = http(method, url, headers=sent, body=body)
    try:
        answer = json.loads(answer_body or b"{}")
    except ValueError:
        raise ProviderError(f"Mastodon answered HTTP {status} with a non-JSON body") from None
    if status != 200:
        error = answer.get("error", "") if isinstance(answer, dict) else ""
        raise ProviderError(f"Mastodon {path} error {status}: {error}".rstrip())
    return answer


def is_theirs(notification: dict, me: str) -> bool:
    status = notification.get("status")
    return bool(status) and notification["account"]["id"] != me and status["visibility"] != DIRECT


def comment(notification: dict) -> dict:
    status = notification["status"]
    return {
        "comment_id": status["id"],
        "video_id": status.get("in_reply_to_id"),
        "author": f"@{notification['account']['acct']}",
        "text": status_text(status),
        "published_at": status["created_at"],
        "like_count": status.get("favourites_count", 0),
    }


def status_text(status: dict) -> str:
    """A status as the comments file and the owner's card show it: its content warning first."""
    text = html_to_text(status.get("content", ""))
    warning = status.get("spoiler_text")
    return f"[CW: {warning}] {text}" if warning else text


class TextOnly(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag == "br":
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in BREAKS:
            self.parts.append("\n")

    def handle_data(self, data):
        self.parts.append(data)


def html_to_text(html: str) -> str:
    """Mastodon's status HTML as plain text: paragraphs and `<br>` become line breaks."""
    parser = TextOnly()
    parser.feed(html)
    parser.close()
    return "".join(parser.parts).strip()
