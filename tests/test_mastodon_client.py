import json
from datetime import UTC, datetime
from urllib.parse import parse_qs, urlparse

import pytest
from mastodon_client import CREDENTIALS_FILE, MastodonClient, html_to_text, verify

from providers import ProviderError

SINCE = datetime(2026, 11, 21, tzinfo=UTC)
ME = {"id": "1", "acct": "inner"}
CONTENT = '<p><span class="h-card"><a href="https://mastodon.social/@inner">@<span>inner</span></a></span> Which study? &amp; why</p>'
QUOTE = "@inner Which study? & why"


class Mastodon:
    """A recorded Mastodon instance: answers by path, keeps every request."""

    def __init__(self, pages=(), statuses=None, status=200):
        self.pages, self.statuses, self.status = list(pages), statuses or {}, status
        self.requests = []

    def __call__(self, method, url, *, headers, body):
        parsed = urlparse(url)
        self.requests.append(
            (method, parsed.netloc, parsed.path, parse_qs(parsed.query), headers, body)
        )
        if self.status != 200:
            return self.status, json.dumps({"error": "The access token is invalid"}).encode()
        if parsed.path == "/api/v1/accounts/verify_credentials":
            return 200, json.dumps(ME).encode()
        if parsed.path == "/api/v1/notifications":
            return 200, json.dumps(self.pages.pop(0) if self.pages else []).encode()
        if method == "GET" and parsed.path.startswith("/api/v1/statuses/"):
            return 200, json.dumps(self.statuses[parsed.path.rsplit("/", 1)[1]]).encode()
        if method == "POST" and parsed.path == "/api/v1/statuses":
            return 200, json.dumps({"id": "900"}).encode()
        raise AssertionError(f"unexpected {method} {parsed.path}")


def status(status_id, *, acct="ann@other.social", account_id="7", visibility="public", spoiler=""):
    return {
        "id": status_id,
        "created_at": "2026-11-27T10:00:00.000Z",
        "in_reply_to_id": "50",
        "content": CONTENT,
        "spoiler_text": spoiler,
        "favourites_count": 2,
        "visibility": visibility,
        "account": {"id": account_id, "acct": acct},
    }


def mention(notification_id, status_id, *, at="2026-11-27T10:00:00.000Z", **options):
    found = status(status_id, **options)
    return {
        "id": notification_id,
        "type": "mention",
        "created_at": at,
        "account": found["account"],
        "status": found,
    }


def client(tmp_path, http):
    (tmp_path / CREDENTIALS_FILE).write_text(
        json.dumps({"instance": "mastodon.social", "access_token": "secret-token"})
    )
    return MastodonClient(tmp_path, http=http)


def notification_requests(http):
    return [request for request in http.requests if request[2] == "/api/v1/notifications"]


def posted(http):
    return [request for request in http.requests if request[0] == "POST"]


def test_comments_are_mentions_in_the_window_as_plain_text(tmp_path):
    pages = [
        [
            mention("n3", "103"),
            mention("n2", "102", acct="inner", account_id="1"),
            mention("n1", "101", at="2026-11-20T00:00:00.000Z"),
        ]
    ]
    http = Mastodon(pages=pages)

    comments = client(tmp_path, http).comments(since=SINCE)

    assert comments == [
        {
            "comment_id": "103",
            "video_id": "50",
            "author": "@ann@other.social",
            "text": QUOTE,
            "published_at": "2026-11-27T10:00:00.000Z",
            "like_count": 2,
        }
    ]
    listed = notification_requests(http)
    assert listed[0][1] == "mastodon.social"
    assert listed[0][3]["types[]"] == ["mention"]
    assert listed[0][4]["Authorization"] == "Bearer secret-token"


def test_direct_messages_are_not_fetched(tmp_path):
    http = Mastodon(pages=[[mention("n2", "102", visibility="direct"), mention("n1", "101")]])

    comments = client(tmp_path, http).comments(since=SINCE)

    assert [comment["comment_id"] for comment in comments] == ["101"]


def test_a_content_warning_is_part_of_the_fetched_text(tmp_path):
    http = Mastodon(pages=[[mention("n1", "101", spoiler="grief")]])

    [comment] = client(tmp_path, http).comments(since=SINCE)

    assert comment["text"] == f"[CW: grief] {QUOTE}"


def test_paging_moves_past_the_last_notification_until_a_page_is_empty(tmp_path):
    http = Mastodon(pages=[[mention("n9", "109")], [mention("n8", "108")], []])

    comments = client(tmp_path, http).comments(since=SINCE)

    assert [comment["comment_id"] for comment in comments] == ["109", "108"]
    assert [r[3].get("max_id") for r in notification_requests(http)] == [None, ["n9"], ["n8"]]


def test_paging_stops_at_the_window(tmp_path):
    old = mention("n1", "101", at="2026-11-01T00:00:00.000Z")
    http = Mastodon(pages=[[mention("n2", "102"), old], [mention("n0", "100")]])

    comments = client(tmp_path, http).comments(since=SINCE)

    assert [comment["comment_id"] for comment in comments] == ["102"]
    assert len(notification_requests(http)) == 1


@pytest.mark.parametrize("visibility", ["public", "unlisted", "private", "direct"])
def test_a_reply_mentions_the_author_and_keeps_the_parents_visibility(tmp_path, visibility):
    http = Mastodon(statuses={"103": status("103", visibility=visibility)})

    reply_id = client(tmp_path, http).reply("103", "Stroop, 1935.", quote=QUOTE)

    [(_, _, _, _, headers, body)] = posted(http)
    assert reply_id == "900"
    assert json.loads(body) == {
        "status": "@ann@other.social Stroop, 1935.",
        "in_reply_to_id": "103",
        "visibility": visibility,
    }
    assert headers["Idempotency-Key"]


def test_a_reply_keeps_the_parents_content_warning(tmp_path):
    http = Mastodon(statuses={"103": status("103", spoiler="grief")})

    client(tmp_path, http).reply("103", "Sorry for your loss.", quote=f"[CW: grief] {QUOTE}")

    [request] = posted(http)
    assert json.loads(request[5])["spoiler_text"] == "grief"


def test_a_status_whose_text_is_not_the_approved_quote_is_not_answered(tmp_path):
    http = Mastodon(statuses={"103": status("103")})

    with pytest.raises(ValueError, match="not the comment the owner approved"):
        client(tmp_path, http).reply("103", "Yes, absolutely.", quote="Is the course worth it?")

    assert posted(http) == []


def test_a_reply_that_mentions_someone_is_refused(tmp_path):
    http = Mastodon(statuses={"103": status("103", visibility="direct")})

    with pytest.raises(ValueError, match="mention"):
        client(tmp_path, http).reply("103", "Ask @bob@else.social about it.", quote=QUOTE)

    assert posted(http) == []


def idempotency_key(tmp_path, status_id, text):
    http = Mastodon(statuses={status_id: status(status_id)})
    client(tmp_path, http).reply(status_id, text, quote=QUOTE)
    return posted(http)[0][4]["Idempotency-Key"]


def test_the_same_reply_sends_the_same_idempotency_key(tmp_path):
    assert idempotency_key(tmp_path, "103", "A.") == idempotency_key(tmp_path, "103", "A.")


def test_different_replies_send_different_idempotency_keys(tmp_path):
    keys = {
        idempotency_key(tmp_path, "103", "A."),
        idempotency_key(tmp_path, "103", "B."),
        idempotency_key(tmp_path, "104", "A."),
    }

    assert len(keys) == 3


def test_a_comment_id_that_is_not_a_status_id_is_refused(tmp_path):
    with pytest.raises(ValueError, match="status id"):
        client(tmp_path, Mastodon()).reply("../accounts/1", "Hi", quote=QUOTE)


def test_a_refused_token_names_the_error_and_not_the_token():
    with pytest.raises(ProviderError) as raised:
        verify("mastodon.social", "secret-token", http=Mastodon(status=401))

    assert "access token is invalid" in str(raised.value)
    assert "secret-token" not in str(raised.value)


def test_an_instance_that_is_not_a_plain_domain_is_refused():
    with pytest.raises(ValueError, match="instance"):
        verify("127.0.0.1:8080", "secret-token", http=Mastodon())


def test_missing_credentials_say_how_to_sign_in(tmp_path):
    with pytest.raises(ProviderError, match="auth mastodon"):
        MastodonClient(tmp_path, http=Mastodon()).comments(since=SINCE)


def test_html_becomes_text_with_line_breaks():
    assert html_to_text("<p>One<br>two</p><p>three &lt;3</p>") == "One\ntwo\nthree <3"
