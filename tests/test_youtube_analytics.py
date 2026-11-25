import json
from datetime import UTC, date, datetime, timedelta

import pytest
from google_signin import parse_expiry
from youtube_analytics import AnalyticsClient

from providers import ProviderError

NOW = datetime(2026, 11, 25, 9, tzinfo=UTC)
REPORT = {
    "columnHeaders": [{"name": "elapsedVideoTimeRatio"}, {"name": "audienceWatchRatio"}],
    "rows": [[0.01, 1.2], [0.02, 0.9]],
}


def sign_in(folder, *, expires_in=3600):
    (folder / "client_secret.json").write_text(
        json.dumps({"installed": {"client_id": "id1", "client_secret": "sec1"}}), encoding="utf-8"
    )
    token = {
        "access_token": "tok-123",
        "token_type": "Bearer",
        "refresh_token": "ref-1",
        "expiry": (NOW + timedelta(seconds=expires_in)).isoformat(),
        "expires_in": 0,
    }
    (folder / "youtube.token.json").write_text(json.dumps(token), encoding="utf-8")


class FakeGoogle:
    def __init__(self, *, report=REPORT, status=200, refresh_status=200):
        self.calls, self.report, self.status, self.refresh_status = (
            [],
            report,
            status,
            refresh_status,
        )

    def __call__(self, method, url, *, headers, body):
        self.calls.append((method, url, headers, body))
        if "oauth2" in url:
            answer = {"access_token": "fresh", "expires_in": 3599}
            return self.refresh_status, json.dumps(answer).encode()
        if self.status != 200:
            error = {"error": {"message": "YouTube Analytics API has not been used in project 1"}}
            return self.status, json.dumps(error).encode()
        return 200, json.dumps(self.report).encode()


def client(tmp_path, fake):
    return AnalyticsClient(tmp_path, http=fake, now=lambda: NOW)


def test_valid_token_is_used_without_refresh(tmp_path):
    sign_in(tmp_path)
    fake = FakeGoogle()

    rows = client(tmp_path, fake).retention_curve("abcdefghijk")

    assert rows == [
        {"elapsedVideoTimeRatio": 0.01, "audienceWatchRatio": 1.2},
        {"elapsedVideoTimeRatio": 0.02, "audienceWatchRatio": 0.9},
    ]
    _, url, headers, _ = fake.calls[0]
    assert len(fake.calls) == 1
    assert headers["Authorization"] == "Bearer tok-123"
    assert "filters=video%3D%3Dabcdefghijk%3ByoutubeProduct%3D%3DCORE" in url
    assert "ids=channel%3D%3DMINE" in url


def test_expired_token_refreshes_in_memory_only(tmp_path):
    sign_in(tmp_path, expires_in=-60)
    before = (tmp_path / "youtube.token.json").read_bytes()
    fake = FakeGoogle()

    client(tmp_path, fake).video_stats(date(2026, 11, 16), date(2026, 11, 22))

    assert "oauth2.googleapis.com/token" in fake.calls[0][1]
    assert b"refresh_token=ref-1" in fake.calls[0][3]
    assert fake.calls[1][2]["Authorization"] == "Bearer fresh"
    assert (tmp_path / "youtube.token.json").read_bytes() == before
    assert "startDate=2026-11-16" in fake.calls[1][1]
    assert "sort=-views" in fake.calls[1][1]


def test_missing_sign_in_names_auth_youtube(tmp_path):
    with pytest.raises(ProviderError, match="auth youtube"):
        client(tmp_path, FakeGoogle()).countries(date(2026, 11, 16), date(2026, 11, 22))


def test_failed_refresh_names_auth_youtube(tmp_path):
    sign_in(tmp_path, expires_in=-60)

    with pytest.raises(ProviderError, match="auth youtube"):
        client(tmp_path, FakeGoogle(refresh_status=400)).countries(
            date(2026, 11, 16), date(2026, 11, 22)
        )


def test_api_refusal_says_to_enable_analytics_and_hides_the_token(tmp_path):
    sign_in(tmp_path)

    with pytest.raises(ProviderError, match="YouTube Analytics API") as raised:
        client(tmp_path, FakeGoogle(status=403)).traffic_sources(
            date(2026, 11, 16), date(2026, 11, 22)
        )
    assert "tok-123" not in str(raised.value)


def test_no_rows_is_an_empty_list(tmp_path):
    sign_in(tmp_path)
    fake = FakeGoogle(report={"columnHeaders": [{"name": "country"}]})

    assert client(tmp_path, fake).countries(date(2026, 11, 16), date(2026, 11, 22)) == []


def test_bad_video_id_refused(tmp_path):
    sign_in(tmp_path)

    with pytest.raises(ValueError, match="video id"):
        client(tmp_path, FakeGoogle()).retention_curve("../x")


def test_parse_expiry_with_nanoseconds():
    assert parse_expiry("2026-11-25T10:00:00.123456789+07:00") == datetime(
        2026, 11, 25, 3, 0, 0, 123456, tzinfo=UTC
    )
    assert parse_expiry("2026-11-25T10:00:00Z") == datetime(2026, 11, 25, 10, tzinfo=UTC)


def test_token_without_expiry_is_refreshed(tmp_path):
    sign_in(tmp_path)
    token = json.loads((tmp_path / "youtube.token.json").read_text(encoding="utf-8"))
    del token["expiry"]
    (tmp_path / "youtube.token.json").write_text(json.dumps(token), encoding="utf-8")
    fake = FakeGoogle()

    client(tmp_path, fake).countries(date(2026, 11, 16), date(2026, 11, 22))

    assert "oauth2" in fake.calls[0][1]


def test_client_secret_without_keys_names_the_file(tmp_path):
    sign_in(tmp_path, expires_in=-60)
    (tmp_path / "client_secret.json").write_text("{}", encoding="utf-8")

    with pytest.raises(ProviderError, match="client_secret.json"):
        client(tmp_path, FakeGoogle()).countries(date(2026, 11, 16), date(2026, 11, 22))
