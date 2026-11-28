import json

import pytest
from notify import send_digest

from providers import ProviderError


class FakeHttp:
    def __init__(self, status=200):
        self.calls, self.status = [], status

    def __call__(self, method, url, *, headers, body):
        self.calls.append((method, url, headers, body))
        return self.status, b"ok"


def profile(notify):
    return {"id": "youtube-acme", "notify": notify}


def test_ntfy_digest(tmp_path):
    (tmp_path / "ntfy-topic").write_text("acme-secret-topic\n", encoding="utf-8")
    fake = FakeHttp()

    assert send_digest(profile("ntfy"), tmp_path, ["2 replies wait", "QC failed"], http=fake) == {
        "sent": True,
        "via": "ntfy",
    }

    _, url, headers, body = fake.calls[0]
    assert url == "https://ntfy.sh/acme-secret-topic"
    assert body.decode() == "2 replies wait\nQC failed"
    assert headers["Title"] == "channel-manager youtube-acme"


def test_slack_digest(tmp_path):
    (tmp_path / "slack-webhook").write_text(
        "https://hooks.slack.com/services/T/B/x\n", encoding="utf-8"
    )
    fake = FakeHttp()

    send_digest(profile("slack"), tmp_path, ["batch ready"], http=fake)

    assert json.loads(fake.calls[0][3]) == {"text": "channel-manager youtube-acme\nbatch ready"}


def test_nothing_to_say_or_off_sends_nothing(tmp_path):
    fake = FakeHttp()

    assert send_digest(profile("ntfy"), tmp_path, [], http=fake) == {"sent": False, "via": None}
    assert send_digest(profile("none"), tmp_path, ["x"], http=fake) == {"sent": False, "via": None}
    assert fake.calls == []


def test_missing_or_foreign_destination(tmp_path):
    with pytest.raises(ProviderError, match="ntfy-topic"):
        send_digest(profile("ntfy"), tmp_path, ["x"], http=FakeHttp())
    (tmp_path / "slack-webhook").write_text("https://evil.example/hook", encoding="utf-8")
    with pytest.raises(ProviderError, match="hooks.slack.com"):
        send_digest(profile("slack"), tmp_path, ["x"], http=FakeHttp())


def test_http_error_hides_the_destination(tmp_path):
    (tmp_path / "ntfy-topic").write_text("acme-secret-topic", encoding="utf-8")

    with pytest.raises(ProviderError) as raised:
        send_digest(profile("ntfy"), tmp_path, ["x"], http=FakeHttp(status=500))
    assert "acme-secret-topic" not in str(raised.value)


def test_ntfy_topic_is_quoted(tmp_path):
    (tmp_path / "ntfy-topic").write_text("a/b?c", encoding="utf-8")
    fake = FakeHttp()

    send_digest(profile("ntfy"), tmp_path, ["x"], http=fake)

    assert fake.calls[0][1] == "https://ntfy.sh/a%2Fb%3Fc"
