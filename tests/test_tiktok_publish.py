import json
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from tiktok_publish import MUSIC_CONSENT, TikTokClient, chunk_plan, exchange_code, write_package

from providers import ProviderError

MB = 1024 * 1024
NOW = datetime(2026, 11, 25, 9, tzinfo=UTC)
PACKAGE = {
    "caption": "Trees talk",
    "hashtags": ["trees", "science"],
    "privacy_level": "SELF_ONLY",
    "allow_comment": False,
    "allow_duet": False,
    "allow_stitch": False,
    "cover_time_s": 1.5,
    "ai_disclosure": True,
}


def write_credentials(folder, *, expires_in=3600, refresh_in=86400 * 30):
    (folder / "tiktok-app.json").write_text(
        json.dumps({"client_key": "ck", "client_secret": "cs"}), encoding="utf-8"
    )
    token = {
        "access_token": "old-access",
        "refresh_token": "old-refresh",
        "expires_at": (NOW + timedelta(seconds=expires_in)).isoformat(),
        "refresh_expires_at": (NOW + timedelta(seconds=refresh_in)).isoformat(),
        "open_id": "o1",
    }
    (folder / "tiktok-token.json").write_text(json.dumps(token), encoding="utf-8")


class FakeTikTok:
    def __init__(self, init_error="ok", put_codes=(201,)):
        self.calls = []
        self.init_error = init_error
        self.put_codes = list(put_codes)

    def __call__(self, method, url, *, headers, body):
        self.calls.append((method, url, headers, body))
        if url.endswith("/oauth/token/"):
            return (
                200,
                {},
                json.dumps(
                    {
                        "access_token": "new-access",
                        "refresh_token": "new-refresh",
                        "expires_in": 86400,
                        "refresh_expires_in": 31536000,
                        "open_id": "o1",
                    }
                ).encode(),
            )
        if url.endswith("/inbox/video/init/"):
            return (
                200,
                {},
                json.dumps(
                    {
                        "data": {"publish_id": "p1", "upload_url": "https://up/1?x=y"},
                        "error": {"code": self.init_error, "message": "m"},
                    }
                ).encode(),
            )
        if url.startswith("https://up/"):
            return self.put_codes.pop(0), {}, b""
        return (
            200,
            {},
            json.dumps(
                {"data": {"status": "SEND_TO_USER_INBOX"}, "error": {"code": "ok"}}
            ).encode(),
        )


@pytest.mark.parametrize(
    ("size", "plan"),
    [
        (3 * MB, (3 * MB, 1)),
        (64 * MB, (64 * MB, 1)),
        (70 * MB, (64 * MB, 1)),
        (200 * MB, (64 * MB, 3)),
    ],
)
def test_chunk_plan(size, plan):
    assert chunk_plan(size) == plan


def test_inbox_upload_and_status(tmp_path):
    write_credentials(tmp_path)
    video = tmp_path / "final.mp4"
    video.write_bytes(b"x" * 1000)
    fake = FakeTikTok()
    client = TikTokClient(tmp_path, http=fake, now=lambda: NOW)

    publish_id = client.upload_to_inbox(video)

    assert publish_id == "p1"
    init = json.loads(fake.calls[0][3])
    assert init["source_info"] == {
        "source": "FILE_UPLOAD",
        "video_size": 1000,
        "chunk_size": 1000,
        "total_chunk_count": 1,
    }
    assert fake.calls[1][2]["Content-Range"] == "bytes 0-999/1000"
    assert fake.calls[0][2]["Authorization"] == "Bearer old-access"
    assert client.status("p1") == "SEND_TO_USER_INBOX"


def test_pending_share_limit_is_explained(tmp_path):
    write_credentials(tmp_path)
    video = tmp_path / "final.mp4"
    video.write_bytes(b"x")

    with pytest.raises(ProviderError, match="5 pending shares"):
        TikTokClient(
            tmp_path,
            http=FakeTikTok(init_error="spam_risk_too_many_pending_share"),
            now=lambda: NOW,
        ).upload_to_inbox(video)


def test_expired_access_token_is_refreshed_and_stored(tmp_path):
    write_credentials(tmp_path, expires_in=-10)

    token = TikTokClient(tmp_path, http=FakeTikTok(), now=lambda: NOW).access_token()

    assert token == "new-access"
    stored = json.loads((tmp_path / "tiktok-token.json").read_text(encoding="utf-8"))
    assert stored["refresh_token"] == "new-refresh"


def test_expired_refresh_token_asks_for_auth(tmp_path):
    write_credentials(tmp_path, expires_in=-10, refresh_in=-10)

    with pytest.raises(ProviderError, match="auth tiktok"):
        TikTokClient(tmp_path, http=FakeTikTok(), now=lambda: NOW).access_token()


def test_exchange_code_stores_the_token(tmp_path):
    write_credentials(tmp_path)
    fake = FakeTikTok()

    exchange_code(tmp_path, "the-code", "https://example.com/cb", http=fake, now=NOW)

    assert b"grant_type=authorization_code" in fake.calls[0][3]
    assert (
        json.loads((tmp_path / "tiktok-token.json").read_text(encoding="utf-8"))["access_token"]
        == "new-access"
    )


def test_write_package(tmp_path):
    final = tmp_path / "final.mp4"
    final.write_bytes(b"video")
    covers = []

    def ffmpeg(argv):
        covers.append(argv)
        Path(argv[-1]).write_bytes(b"jpg")
        return subprocess.CompletedProcess(argv, 0, "", "")

    folder = write_package(tmp_path, "2026-12-01-trees", final, PACKAGE, runner=ffmpeg)

    assert folder == tmp_path / "queue" / "tiktok-2026-12-01-trees"
    assert (folder / "video.mp4").is_file()
    assert (folder / "cover.jpg").stat().st_size > 0
    assert covers[0][covers[0].index("-ss") + 1] == "1.5"
    assert (folder / "caption.txt").read_text(encoding="utf-8") == "Trees talk\n\n#trees #science\n"
    checklist = (folder / "checklist.md").read_text(encoding="utf-8")
    assert MUSIC_CONSENT in checklist
    assert "SELF_ONLY" in checklist
    assert "AI-generated" in checklist


def test_multi_chunk_upload_sends_every_byte(tmp_path, monkeypatch):
    import tiktok_publish

    monkeypatch.setattr(tiktok_publish, "MAX_CHUNK", 400)
    write_credentials(tmp_path)
    video = tmp_path / "final.mp4"
    video.write_bytes(bytes(range(256)) * 4)
    fake = FakeTikTok(put_codes=(206, 201))

    TikTokClient(tmp_path, http=fake, now=lambda: NOW).upload_to_inbox(video)

    puts = [call for call in fake.calls if call[0] == "PUT"]
    assert [put[2]["Content-Range"] for put in puts] == ["bytes 0-399/1024", "bytes 400-1023/1024"]
    assert b"".join(put[3] for put in puts) == video.read_bytes()


def test_refused_chunk_raises(tmp_path):
    write_credentials(tmp_path)
    video = tmp_path / "final.mp4"
    video.write_bytes(b"x" * 10)

    with pytest.raises(ProviderError, match="HTTP 416"):
        TikTokClient(tmp_path, http=FakeTikTok(put_codes=(416,)), now=lambda: NOW).upload_to_inbox(
            video
        )


def test_empty_video_refused(tmp_path):
    write_credentials(tmp_path)
    video = tmp_path / "final.mp4"
    video.write_bytes(b"")

    with pytest.raises(ProviderError, match="empty"):
        TikTokClient(tmp_path, http=FakeTikTok(), now=lambda: NOW).upload_to_inbox(video)


def test_html_error_page_is_a_provider_error(tmp_path):
    write_credentials(tmp_path)

    def bad_gateway(method, url, *, headers, body):
        return 502, {}, b"<html>Bad gateway</html>"

    with pytest.raises(ProviderError, match="502"):
        TikTokClient(tmp_path, http=bad_gateway, now=lambda: NOW).status("p1")


def test_refresh_without_new_refresh_token_keeps_the_old_one(tmp_path):
    write_credentials(tmp_path, expires_in=-10)

    def refresh(method, url, *, headers, body):
        return 200, {}, json.dumps({"access_token": "a2", "expires_in": 86400}).encode()

    TikTokClient(tmp_path, http=refresh, now=lambda: NOW).access_token()

    assert (
        json.loads((tmp_path / "tiktok-token.json").read_text(encoding="utf-8"))["refresh_token"]
        == "old-refresh"
    )


def test_token_file_is_private(tmp_path):
    write_credentials(tmp_path, expires_in=-10)

    TikTokClient(tmp_path, http=FakeTikTok(), now=lambda: NOW).access_token()

    assert (tmp_path / "tiktok-token.json").stat().st_mode & 0o077 == 0
