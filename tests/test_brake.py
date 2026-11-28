import io
from datetime import UTC, datetime

import pytest
from brake import brake_status, clear_brake, set_brake

NOW = datetime(2026, 11, 25, 9, tzinfo=UTC)


class Owner(io.StringIO):
    def __init__(self, *lines):
        super().__init__()
        self.answers = list(lines)

    def readline(self, *args):
        return self.answers.pop(0) + "\n" if self.answers else ""


def test_set_status_clear(tmp_path):
    assert brake_status(tmp_path, "youtube-acme") is None

    set_brake(tmp_path, "youtube-acme", "QC failed on 2026-12-01-trees", now=NOW)

    assert brake_status(tmp_path, "youtube-acme") == {
        "reason": "QC failed on 2026-12-01-trees",
        "at": "2026-11-25T09:00:00Z",
    }
    tty = Owner("y")
    clear_brake(tmp_path, "youtube-acme", tty=tty)
    assert brake_status(tmp_path, "youtube-acme") is None
    assert "QC failed" in tty.getvalue()


def test_clear_needs_a_yes(tmp_path):
    set_brake(tmp_path, "youtube-acme", "token error", now=NOW)

    with pytest.raises(ValueError, match="still on"):
        clear_brake(tmp_path, "youtube-acme", tty=Owner("no"))
    assert brake_status(tmp_path, "youtube-acme") is not None


def test_first_reason_is_kept(tmp_path):
    set_brake(tmp_path, "youtube-acme", "quota error", now=NOW)
    set_brake(tmp_path, "youtube-acme", "token error", now=NOW)

    assert brake_status(tmp_path, "youtube-acme")["reason"] == "quota error"


def test_bad_channel_id_refused(tmp_path):
    with pytest.raises(ValueError, match="channel id"):
        set_brake(tmp_path, "../x", "r", now=NOW)


@pytest.mark.parametrize(
    "channel_id", ["bluesky-inner.bsky.social", "mastodon-inner@mastodon.social"]
)
def test_social_channels_have_a_brake(tmp_path, channel_id):
    from brake import brake_path

    assert brake_path(tmp_path, channel_id).name == f"{channel_id}.json"
