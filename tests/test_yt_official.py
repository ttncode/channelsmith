import io
import json
import urllib.error
from datetime import UTC, datetime
from urllib.parse import parse_qs, urlparse

import pytest
from quota import record_usage, usage

from providers import ProviderError, yt_official
from providers.yt_official import YouTubeReader, parse_iso_duration, read_api_key

NOW = datetime(2026, 11, 25, 9, tzinfo=UTC)
KEY = "secret-key-123"


class FakeYouTube:
    """Answers the four Data API reads from canned JSON and records each call."""

    def __init__(self, video_count=60):
        self.calls = []
        self.video_ids = [f"v{n}" for n in range(video_count)]

    def __call__(self, url):
        parsed = urlparse(url)
        params = {name: values[0] for name, values in parse_qs(parsed.query).items()}
        endpoint = parsed.path.rsplit("/", 1)[-1]
        self.calls.append((endpoint, params))
        return getattr(self, endpoint)(params)

    def channels(self, params):
        return {
            "items": [
                {
                    "id": "UC1",
                    "snippet": {"title": "Rival", "customUrl": "@rival"},
                    "contentDetails": {"relatedPlaylists": {"uploads": "UU1"}},
                    "statistics": {
                        "subscriberCount": "20000",
                        "hiddenSubscriberCount": False,
                        "videoCount": "120",
                    },
                }
            ]
        }

    def playlistItems(self, params):
        start = int(params.get("pageToken", 0))
        page = self.video_ids[start : start + 50]
        response = {"items": [{"contentDetails": {"videoId": video}} for video in page]}
        if start + 50 < len(self.video_ids):
            response["nextPageToken"] = str(start + 50)
        return response

    def videos(self, params):
        return {
            "items": [
                {
                    "id": video,
                    "snippet": {"title": f"T {video}", "publishedAt": "2026-11-20T10:00:00Z"},
                    "contentDetails": {"duration": "PT1M5S"},
                    "statistics": {"viewCount": "1000", "likeCount": "40"},
                }
                for video in params["id"].split(",")
            ]
        }

    def search(self, params):
        return {
            "items": [
                {
                    "id": {"videoId": "s1"},
                    "snippet": {"channelId": "UC9", "channelTitle": "Other", "title": "Found"},
                }
            ]
        }


def reader(tmp_path, fake):
    return YouTubeReader(KEY, tmp_path, fetch=fake, now=lambda: NOW)


@pytest.mark.parametrize(
    ("text", "seconds"),
    [("PT1H2M3S", 3723), ("PT45S", 45), ("PT10M", 600), ("P0D", 0), ("P1DT1S", 86401)],
)
def test_parse_iso_duration(text, seconds):
    assert parse_iso_duration(text) == seconds


def test_parse_iso_duration_rejects_garbage():
    with pytest.raises(ValueError, match="duration"):
        parse_iso_duration("90 seconds")


def test_missing_key_raises(tmp_path, monkeypatch):
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)

    with pytest.raises(ProviderError, match="youtube-api-key"):
        read_api_key(tmp_path)


def test_key_from_credentials_file(tmp_path, monkeypatch):
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    (tmp_path / "youtube-api-key").write_text(f"{KEY}\n", encoding="utf-8")

    assert read_api_key(tmp_path) == KEY


def test_channel_by_handle(tmp_path):
    fake = FakeYouTube()

    channel = reader(tmp_path, fake).channel_by_handle("@rival")

    assert channel == {
        "channel_id": "UC1",
        "handle": "@rival",
        "title": "Rival",
        "uploads_playlist": "UU1",
        "subscribers": 20000,
    }
    assert fake.calls[0][1]["forHandle"] == "rival"


def test_upload_ids_follow_pages_to_the_limit(tmp_path):
    assert len(reader(tmp_path, FakeYouTube()).upload_ids("UU1", limit=55)) == 55


def test_video_records_batches_and_logs_quota(tmp_path):
    fake = FakeYouTube()
    youtube = reader(tmp_path, fake)
    channel = youtube.channel_by_handle("@rival")

    records = youtube.video_records(fake.video_ids, channel=channel)

    assert len(records) == 60
    assert records[0]["duration_s"] == 65
    assert records[0]["source"] == "yt-official"
    assert records[0]["comments"] is None
    assert [endpoint for endpoint, _ in fake.calls].count("videos") == 2
    assert usage(tmp_path, bucket="data", now=NOW) == 3


def test_search_logs_its_own_bucket(tmp_path):
    youtube = reader(tmp_path, FakeYouTube())

    found = youtube.search_videos("facts", published_after=NOW, relevance_language="en")

    assert found == [
        {"video_id": "s1", "channel_id": "UC9", "channel_title": "Other", "title": "Found"}
    ]
    assert usage(tmp_path, bucket="search", now=NOW) == 1
    assert usage(tmp_path, bucket="data", now=NOW) == 0


def test_search_bucket_exhausted_refuses(tmp_path):
    fake = FakeYouTube()
    youtube = reader(tmp_path, fake)
    for _ in range(100):
        youtube.search_videos("facts", published_after=NOW, relevance_language="en")

    with pytest.raises(ProviderError, match="search"):
        youtube.search_videos("facts", published_after=NOW, relevance_language="en")
    assert len(fake.calls) == 100


def test_http_error_message_without_key(monkeypatch):
    body = json.dumps({"error": {"message": "API key not valid."}}).encode()

    def refuse(url, timeout):
        raise urllib.error.HTTPError(url, 400, "Bad Request", {}, io.BytesIO(body))

    monkeypatch.setattr(yt_official.urllib.request, "urlopen", refuse)

    with pytest.raises(ProviderError, match="API key not valid") as error:
        yt_official.fetch_json(f"{yt_official.API_ROOT}/videos?key={KEY}")
    assert KEY not in str(error.value)


def test_key_from_environment_wins(tmp_path, monkeypatch):
    monkeypatch.setenv("YOUTUBE_API_KEY", "env-key")
    (tmp_path / "youtube-api-key").write_text("file-key\n", encoding="utf-8")

    assert read_api_key(tmp_path) == "env-key"


def test_channels_by_ids_gives_handles_and_counts(tmp_path):
    fake = FakeYouTube()

    channels = reader(tmp_path, fake).channels_by_ids(["UC1", "UC2"])

    assert channels == [
        {
            "channel_id": "UC1",
            "handle": "@rival",
            "title": "Rival",
            "subscribers": 20000,
            "uploads": 120,
        }
    ]
    assert fake.calls[0][1]["id"] == "UC1,UC2"


def test_failed_call_still_logs_quota(tmp_path):
    def refuse(url):
        raise ProviderError("YouTube API error 404: not found")

    with pytest.raises(ProviderError):
        YouTubeReader(KEY, tmp_path, fetch=refuse, now=lambda: NOW).upload_ids("UU1")
    assert usage(tmp_path, bucket="data", now=NOW) == 1


def test_spent_daily_units_refuse_before_calling(tmp_path):
    record_usage(tmp_path, bucket="data", units=10_000, now=NOW)
    fake = FakeYouTube()

    with pytest.raises(ProviderError, match="10000 units"):
        reader(tmp_path, fake).upload_ids("UU1")
    assert fake.calls == []


@pytest.mark.parametrize(
    "failure",
    [urllib.error.URLError("no route"), TimeoutError("timed out"), ConnectionResetError("reset")],
)
def test_network_failures_become_provider_errors(monkeypatch, failure):
    def fail(url, timeout):
        raise failure

    monkeypatch.setattr(yt_official.urllib.request, "urlopen", fail)

    with pytest.raises(ProviderError, match="cannot reach YouTube"):
        yt_official.fetch_json(f"{yt_official.API_ROOT}/videos?key={KEY}")
