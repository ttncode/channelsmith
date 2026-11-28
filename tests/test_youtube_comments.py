import json
from datetime import UTC, datetime, timedelta

import pytest
from quota import usage
from test_youtube_analytics import sign_in
from youtube_comments import CommentsClient

from providers import ProviderError

NOW = datetime(2026, 11, 25, 9, tzinfo=UTC)
CHANNEL = "UCowner"


def thread(comment_id, published, *, replies=(), text="How long do roots live?"):
    return {
        "id": comment_id,
        "snippet": {
            "videoId": "vid00000001",
            "topLevelComment": {
                "id": comment_id,
                "snippet": {
                    "textOriginal": text,
                    "authorDisplayName": "Ana",
                    "authorChannelId": {"value": "UCana"},
                    "publishedAt": published,
                    "likeCount": 2,
                },
            },
        },
        "replies": {
            "comments": [{"snippet": {"authorChannelId": {"value": author}}} for author in replies]
        },
    }


class FakeYouTube:
    def __init__(self, pages=None, status=200):
        self.calls, self.pages, self.status = [], list(pages or [{"items": []}]), status

    def __call__(self, method, url, *, headers, body):
        self.calls.append((method, url, headers, body))
        if self.status != 200:
            return self.status, json.dumps({"error": {"message": "quotaExceeded"}}).encode()
        if method == "POST" and "setModerationStatus" in url:
            return 204, b""
        if method == "POST":
            return 200, json.dumps({"id": "reply-1"}).encode()
        return 200, json.dumps(self.pages.pop(0)).encode()


def client(tmp_path, fake):
    sign_in(tmp_path)
    return CommentsClient(tmp_path, tmp_path, http=fake, now=lambda: NOW)


def test_threads_skip_answered_and_stop_at_the_window(tmp_path):
    recent = (NOW - timedelta(days=1)).isoformat()
    old = (NOW - timedelta(days=9)).isoformat()
    fake = FakeYouTube(
        [
            {
                "items": [thread("c1", recent), thread("c2", recent, replies=[CHANNEL])],
                "nextPageToken": "p2",
            },
            {"items": [thread("c3", old)], "nextPageToken": "p3"},
        ]
    )

    threads = client(tmp_path, fake).threads(CHANNEL, since=NOW - timedelta(days=7))

    assert [item["comment_id"] for item in threads] == ["c1"]
    assert threads[0] == {
        "comment_id": "c1",
        "video_id": "vid00000001",
        "author": "Ana",
        "author_channel_id": "UCana",
        "text": "How long do roots live?",
        "published_at": recent,
        "like_count": 2,
    }
    assert len(fake.calls) == 2
    assert "allThreadsRelatedToChannelId=UCowner" in fake.calls[0][1]
    assert usage(tmp_path, bucket="data", now=NOW) == 2


def test_held_comments_need_the_moderation_status(tmp_path):
    fake = FakeYouTube([{"items": [thread("h1", NOW.isoformat())]}])

    held = client(tmp_path, fake).held(CHANNEL, "likelySpam")

    assert held[0]["comment_id"] == "h1"
    assert "moderationStatus=likelySpam" in fake.calls[0][1]


def test_reply_posts_under_the_parent_and_costs_50(tmp_path):
    fake = FakeYouTube()

    assert (
        client(tmp_path, fake).reply("c1", "Up to 5,000 years for some pines.", quote="q")
        == "reply-1"
    )

    method, url, headers, body = fake.calls[0]
    assert method == "POST" and "/comments?part=snippet" in url
    assert json.loads(body) == {
        "snippet": {"parentId": "c1", "textOriginal": "Up to 5,000 years for some pines."}
    }
    assert headers["Authorization"] == "Bearer tok-123"
    assert usage(tmp_path, bucket="data", now=NOW) == 50


def test_moderate_sets_status(tmp_path):
    fake = FakeYouTube()

    client(tmp_path, fake).moderate(["h1", "h2"], "rejected")

    assert "id=h1%2Ch2" in fake.calls[0][1] and "moderationStatus=rejected" in fake.calls[0][1]
    assert usage(tmp_path, bucket="data", now=NOW) == 50


def test_api_error_is_a_provider_error(tmp_path):
    with pytest.raises(ProviderError, match="quotaExceeded"):
        client(tmp_path, FakeYouTube(status=403)).reply("c1", "hi", quote="q")


def test_spent_quota_refuses_before_posting(tmp_path):
    from quota import record_usage

    record_usage(tmp_path, bucket="data", units=9_980, now=NOW)
    fake = FakeYouTube()

    with pytest.raises(ProviderError, match="quota"):
        client(tmp_path, fake).reply("c1", "hi", quote="q")
    assert fake.calls == []


def test_unknown_moderation_status_refused(tmp_path):
    with pytest.raises(ValueError, match="moderation status"):
        client(tmp_path, FakeYouTube()).moderate(["h1"], "deleted")


def test_my_channel_id(tmp_path):
    fake = FakeYouTube([{"items": [{"id": "UCowner"}]}])

    assert client(tmp_path, fake).my_channel_id() == "UCowner"
    assert "mine=true" in fake.calls[0][1]


def test_channel_own_top_level_comments_are_skipped(tmp_path):
    own = thread("mine", NOW.isoformat())
    own["snippet"]["topLevelComment"]["snippet"]["authorChannelId"] = {"value": CHANNEL}
    fake = FakeYouTube([{"items": [own, thread("c1", NOW.isoformat())]}])

    assert [
        c["comment_id"]
        for c in client(tmp_path, fake).threads(CHANNEL, since=NOW - timedelta(days=7))
    ] == ["c1"]


def test_partly_embedded_replies_count_as_maybe_answered(tmp_path):
    busy = thread("c1", NOW.isoformat(), replies=["UCx"])
    busy["snippet"]["totalReplyCount"] = 9
    fake = FakeYouTube([{"items": [busy]}])

    assert client(tmp_path, fake).threads(CHANNEL, since=NOW - timedelta(days=7)) == []


def test_held_comments_page_through(tmp_path):
    fake = FakeYouTube(
        [
            {"items": [thread("h1", NOW.isoformat())], "nextPageToken": "p2"},
            {"items": [thread("h2", NOW.isoformat())]},
        ]
    )

    assert [c["comment_id"] for c in client(tmp_path, fake).held(CHANNEL, "heldForReview")] == [
        "h1",
        "h2",
    ]


def test_google_error_as_a_string(tmp_path):
    from google_signin import error_message

    assert error_message({"error": "invalid_grant"}) == "invalid_grant"
