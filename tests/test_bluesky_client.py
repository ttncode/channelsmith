import json
import threading
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

import pytest
from bluesky_client import CREDENTIALS_FILE, BlueskyClient, sign_in

from providers import ProviderError

NOW = datetime(2026, 11, 28, 12, tzinfo=UTC)
SINCE = datetime(2026, 11, 21, tzinfo=UTC)
ME = "did:plc:me"
SESSION = {"did": ME, "handle": "inner.bsky.social", "accessJwt": "access", "refreshJwt": "r"}
MY_POST = {"uri": "at://did:plc:me/app.bsky.feed.post/p1", "cid": "cid-p1"}


class Bluesky:
    """A recorded Bluesky: answers by XRPC method, keeps every request."""

    def __init__(self, pages=(), posts=None, replies=(), status=200, expire_once=False):
        self.pages, self.posts, self.status = list(pages), posts or {}, status
        self.replies, self.expire_once = list(replies), expire_once
        self.created = {"uri": "at://did:plc:me/app.bsky.feed.post/new", "cid": "c9"}
        self.requests = []
        self.sessions = 0

    def __call__(self, method, url, *, headers, body):
        parsed = urlparse(url)
        query = parse_qs(parsed.query)
        self.requests.append((method, parsed.path, query, headers, body))
        name = parsed.path.removeprefix("/xrpc/")
        if self.status != 200:
            return self.status, json.dumps({"error": "AuthFailed", "message": "bad"}).encode()
        if name == "com.atproto.server.createSession":
            self.sessions += 1
            return 200, json.dumps(SESSION).encode()
        if self.expire_once:
            self.expire_once = False
            return 400, json.dumps(
                {"error": "ExpiredToken", "message": "Token has expired"}
            ).encode()
        if name == "app.bsky.notification.listNotifications":
            return 200, json.dumps(self.pages.pop(0)).encode()
        if name == "app.bsky.feed.getPosts":
            found = [self.posts[uri] for uri in query["uris"] if uri in self.posts]
            return 200, json.dumps({"posts": found}).encode()
        if name == "app.bsky.feed.getPostThread":
            thread = {"post": self.posts[query["uri"][0]], "replies": self.replies}
            return 200, json.dumps({"thread": thread}).encode()
        if name == "com.atproto.repo.createRecord":
            return 200, json.dumps(self.created).encode()
        raise AssertionError(f"unexpected {name}")


def notification(rkey, reason, *, author="did:plc:ann", at="2026-11-27T10:00:00Z", parent=None):
    record = {"$type": "app.bsky.feed.post", "text": f"text {rkey}", "createdAt": at}
    if parent:
        record["reply"] = {"root": parent, "parent": parent}
    return {
        "uri": f"at://{author}/app.bsky.feed.post/{rkey}",
        "cid": f"cid-{rkey}",
        "author": {"did": author, "handle": "ann.bsky.social"},
        "reason": reason,
        "record": record,
        "isRead": False,
        "indexedAt": at,
    }


def post(uri, text, reply=None):
    record = {"text": text, **({"reply": reply} if reply else {})}
    return {
        "uri": uri,
        "cid": f"cid-{uri.rsplit('/', 1)[1]}",
        "author": {"did": "did:plc:ann"},
        "record": record,
    }


def client(tmp_path, http):
    (tmp_path / CREDENTIALS_FILE).write_text(
        json.dumps({"handle": "inner.bsky.social", "app_password": "app-pass"})
    )
    return BlueskyClient(tmp_path, http=http, now=lambda: NOW)


def requests_to(http, name):
    return [request for request in http.requests if request[1].endswith(name)]


def test_comments_are_replies_mentions_and_quotes_in_the_window(tmp_path):
    page = {
        "notifications": [
            notification("r1", "reply", parent=MY_POST),
            notification("m1", "mention"),
            notification("q1", "quote"),
            notification("l1", "like"),
            notification("own", "reply", author=ME),
            notification("old", "reply", at="2026-11-20T10:00:00Z"),
        ]
    }
    http = Bluesky(pages=[page])

    comments = client(tmp_path, http).comments(since=SINCE)

    assert [comment["comment_id"] for comment in comments] == [
        "at://did:plc:ann/app.bsky.feed.post/r1",
        "at://did:plc:ann/app.bsky.feed.post/m1",
        "at://did:plc:ann/app.bsky.feed.post/q1",
    ]
    assert comments[0] == {
        "comment_id": "at://did:plc:ann/app.bsky.feed.post/r1",
        "video_id": MY_POST["uri"],
        "author": "@ann.bsky.social",
        "text": "text r1",
        "published_at": "2026-11-27T10:00:00Z",
        "like_count": 0,
    }
    listed = requests_to(http, "listNotifications")
    assert listed[0][2]["reasons"] == ["reply", "mention", "quote"]
    assert listed[0][3]["Authorization"] == "Bearer access"


def test_a_quote_names_the_quoted_post_and_a_mention_its_subject(tmp_path):
    quote = notification(
        "q1", "quote", parent={"uri": "at://did:plc:x/app.bsky.feed.post/other", "cid": "c"}
    )
    quote["reasonSubject"] = MY_POST["uri"]
    mention = notification("m1", "mention")
    mention["reasonSubject"] = "at://did:plc:me/app.bsky.feed.post/p2"
    http = Bluesky(pages=[{"notifications": [quote, mention]}])

    comments = client(tmp_path, http).comments(since=SINCE)

    assert [comment["video_id"] for comment in comments] == [
        MY_POST["uri"],
        "at://did:plc:me/app.bsky.feed.post/p2",
    ]


def test_paging_follows_the_cursor_and_stops_at_the_window(tmp_path):
    pages = [
        {"notifications": [notification("a", "reply")], "cursor": "next"},
        {
            "notifications": [
                notification("b", "reply"),
                notification("c", "reply", at="2026-11-01T00:00:00Z"),
            ],
            "cursor": "more",
        },
    ]
    http = Bluesky(pages=pages)

    comments = client(tmp_path, http).comments(since=SINCE)

    assert [comment["text"] for comment in comments] == ["text a", "text b"]
    assert [r[2].get("cursor") for r in requests_to(http, "listNotifications")] == [None, ["next"]]


def test_an_empty_page_ends_paging_even_with_a_cursor(tmp_path):
    http = Bluesky(pages=[{"notifications": [], "cursor": "again"}])

    assert client(tmp_path, http).comments(since=SINCE) == []
    assert len(requests_to(http, "listNotifications")) == 1


def test_an_expired_session_signs_in_again_once(tmp_path):
    http = Bluesky(pages=[{"notifications": [notification("a", "reply")]}], expire_once=True)

    comments = client(tmp_path, http).comments(since=SINCE)

    assert len(comments) == 1
    assert http.sessions == 2


def reply_records(http):
    return [json.loads(request[4]) for request in requests_to(http, "createRecord")]


def test_a_reply_to_a_top_post_uses_it_as_root_and_parent(tmp_path):
    uri = "at://did:plc:ann/app.bsky.feed.post/m1"
    http = Bluesky(posts={uri: post(uri, "hi")})

    reply_id = client(tmp_path, http).reply(uri, "Thanks for the tag.", quote="hi")

    [created] = reply_records(http)
    assert reply_id == "at://did:plc:me/app.bsky.feed.post/new"
    assert created["repo"] == ME
    assert created["collection"] == "app.bsky.feed.post"
    assert created["record"]["text"] == "Thanks for the tag."
    assert created["record"]["createdAt"] == "2026-11-28T12:00:00Z"
    assert created["record"]["reply"] == {
        "root": {"uri": uri, "cid": "cid-m1"},
        "parent": {"uri": uri, "cid": "cid-m1"},
    }


def test_a_reply_to_a_reply_keeps_the_threads_root(tmp_path):
    uri = "at://did:plc:ann/app.bsky.feed.post/r1"
    http = Bluesky(posts={uri: post(uri, "hi", reply={"root": MY_POST, "parent": MY_POST})})

    client(tmp_path, http).reply(uri, "Stroop, 1935.", quote="hi")

    [created] = reply_records(http)
    assert created["record"]["reply"] == {"root": MY_POST, "parent": {"uri": uri, "cid": "cid-r1"}}


def test_a_post_whose_text_is_not_the_approved_quote_is_not_answered(tmp_path):
    uri = "at://did:plc:ann/app.bsky.feed.post/r1"
    http = Bluesky(posts={uri: post(uri, "Buy my course")})

    with pytest.raises(ValueError, match="not the comment the owner approved"):
        client(tmp_path, http).reply(uri, "Yes, absolutely.", quote="Which study is it?")

    assert reply_records(http) == []


def test_a_reply_already_posted_is_not_posted_again(tmp_path):
    uri = "at://did:plc:ann/app.bsky.feed.post/r1"
    earlier = {
        "post": {
            "uri": "at://did:plc:me/app.bsky.feed.post/earlier",
            "author": {"did": ME},
            "record": {"text": "Stroop, 1935."},
        }
    }
    http = Bluesky(posts={uri: post(uri, "hi")}, replies=[earlier])

    reply_id = client(tmp_path, http).reply(uri, "Stroop, 1935.", quote="hi")

    assert reply_id == "at://did:plc:me/app.bsky.feed.post/earlier"
    assert reply_records(http) == []


def test_a_reply_to_a_deleted_post_is_refused(tmp_path):
    with pytest.raises(ProviderError, match="no longer exists"):
        client(tmp_path, Bluesky()).reply(
            "at://did:plc:ann/app.bsky.feed.post/gone", "Hi", quote="x"
        )


def test_a_comment_id_that_is_not_a_post_uri_is_refused(tmp_path):
    with pytest.raises(ValueError, match="at://"):
        client(tmp_path, Bluesky()).reply("https://evil.example/x", "Hi", quote="x")


def test_a_refused_sign_in_names_the_platform_error_and_not_the_password():
    with pytest.raises(ProviderError) as raised:
        sign_in("inner.bsky.social", "app-pass", http=Bluesky(status=401))

    assert "AuthFailed" in str(raised.value)
    assert "app-pass" not in str(raised.value)


def test_missing_credentials_say_how_to_sign_in(tmp_path):
    with pytest.raises(ProviderError, match="auth bluesky"):
        BlueskyClient(tmp_path, http=Bluesky()).comments(since=SINCE)


def test_a_token_request_does_not_follow_a_redirect():
    from google_signin import token_request

    seen = []

    class Server(BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append((self.path, self.headers.get("Authorization")))
            if self.path == "/start":
                self.send_response(302)
                self.send_header("Location", "/elsewhere")
                self.end_headers()
            else:
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"{}")

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Server)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{server.server_port}/start"
        status, _ = token_request("GET", url, headers={"Authorization": "Bearer t"}, body=None)
    finally:
        server.shutdown()

    assert status == 302
    assert seen == [("/start", "Bearer t")]
