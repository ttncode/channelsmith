import json
import subprocess
from datetime import UTC, datetime

import pytest
from approval_queue import add_item, decide, read_item
from brake import set_brake
from quota import record_usage, usage
from terminal_approval import owner_decides
from tools import ToolError
from workspace import add_brand, add_channel, init_workspace
from youtube_manage import (
    apply_action,
    apply_approved,
    manage_argv,
    queue_action,
    validate_action,
)

from providers import ProviderError

NOW = datetime(2026, 11, 28, 9, tzinfo=UTC)
CHANNEL_ID = "UC" + "a" * 22
VIDEO_ID = "-bcDEFghi_1"
PLAYLIST_ID = "PL" + "b" * 32
CHANNEL_UPDATE = {
    "action": "channel-update",
    "channel_id": CHANNEL_ID,
    "description": "Psychology, explained.",
    "keywords": ["psychology", "mind"],
}
VIDEO_UPDATE = {
    "action": "video-update",
    "video_id": VIDEO_ID,
    "title": "A better title",
    "privacy": "public",
}
VIDEO_LIKE = {"action": "video-like", "video_id": VIDEO_ID, "rating": "like"}
PLAYLIST_CREATE = {
    "action": "playlist-create",
    "channel_id": CHANNEL_ID,
    "title": "Start here",
    "privacy": "public",
}
PLAYLIST_ADD = {
    "action": "playlist-add",
    "channel_id": CHANNEL_ID,
    "playlist_id": PLAYLIST_ID,
    "video_id": VIDEO_ID,
}


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))


def make_channel(tmp_path, platform="youtube"):
    root = tmp_path / "channels"
    init_workspace(root)
    add_brand(root, "acme")
    return add_channel(
        root, "acme", platform=platform, handle="@acme", language="en", presentation="faceless"
    )


def approved(channel_md, action):
    item_path = queue_action(channel_md, action)
    owner_decides(item_path, "approve", answer="y", now=NOW)
    return item_path


class Yutu:
    def __init__(self, code=0, stdout="", stderr=""):
        self.calls, self.code, self.stdout, self.stderr = [], code, stdout, stderr

    def __call__(self, argv):
        self.calls.append(argv)
        return subprocess.CompletedProcess(argv, self.code, self.stdout, self.stderr)


def test_channel_update_argv():
    assert manage_argv(CHANNEL_UPDATE) == [
        "yutu",
        "channel",
        "update",
        f"--id={CHANNEL_ID}",
        "--description=Psychology, explained.",
        "--keywords=psychology,mind",
        "--output=json",
        "--yes",
    ]


def test_video_update_argv():
    assert manage_argv(VIDEO_UPDATE) == [
        "yutu",
        "video",
        "update",
        f"--id={VIDEO_ID}",
        "--title=A better title",
        "--privacy=public",
        "--output=json",
        "--yes",
    ]


def test_video_like_argv():
    assert manage_argv(VIDEO_LIKE) == [
        "yutu",
        "video",
        "rate",
        f"--ids={VIDEO_ID}",
        "--rating=like",
        "--yes",
    ]


def test_playlist_create_argv():
    assert manage_argv(PLAYLIST_CREATE) == [
        "yutu",
        "playlist",
        "insert",
        f"--channelId={CHANNEL_ID}",
        "--title=Start here",
        "--privacy=public",
        "--output=json",
        "--yes",
    ]


def test_playlist_add_argv():
    assert manage_argv(PLAYLIST_ADD) == [
        "yutu",
        "playlistItem",
        "insert",
        "--kind=video",
        f"--channelId={CHANNEL_ID}",
        f"--playlistId={PLAYLIST_ID}",
        f"--kVideoId={VIDEO_ID}",
        "--output=json",
        "--yes",
    ]


@pytest.mark.parametrize(
    ("action", "problem"),
    [
        ({"action": "video-delete", "video_id": VIDEO_ID}, "action"),
        ({**VIDEO_LIKE, "rating": "dislike"}, "rating"),
        ({**VIDEO_UPDATE, "made_up": 1}, "made_up"),
        ({"action": "channel-update", "channel_id": CHANNEL_ID}, "nothing to change"),
        ({**VIDEO_UPDATE, "title": "x" * 101}, "title"),
        ({**VIDEO_UPDATE, "description": "x" * 5001}, "description"),
        ({**CHANNEL_UPDATE, "description": "x" * 1001}, "description"),
        ({**VIDEO_UPDATE, "video_id": "has space11"}, "video_id"),
        ({**VIDEO_UPDATE, "video_id": "--privacy=p"}, "video_id"),
        ({**CHANNEL_UPDATE, "channel_id": "acme"}, "channel_id"),
        ({**CHANNEL_UPDATE, "keywords": ["a,b"]}, "keywords"),
        ({**CHANNEL_UPDATE, "keywords": "mind"}, "keywords"),
        ({**VIDEO_UPDATE, "privacy": "everyone"}, "privacy"),
        ({**VIDEO_LIKE, "video_ids": [VIDEO_ID]}, "video_ids"),
        ({**CHANNEL_UPDATE, "title": "New name"}, "title"),
        ({**CHANNEL_UPDATE, "country": "us"}, "country"),
        ({**CHANNEL_UPDATE, "country": False}, "country"),
        ({**CHANNEL_UPDATE, "default_language": "EN_us"}, "default_language"),
        ({**CHANNEL_UPDATE, "keywords": ['say "hi"']}, "keywords"),
        ({**VIDEO_UPDATE, "category_id": True}, "category_id"),
        ({**VIDEO_UPDATE, "category_id": "22"}, "category_id"),
        ({**VIDEO_UPDATE, "tags": ["a,b"]}, "tags"),
        ({**VIDEO_UPDATE, "tags": ["x" * 300, "y" * 300]}, "tags"),
        ({**VIDEO_UPDATE, "title": "Hidden\x1b[8m"}, "title"),
        ({**VIDEO_UPDATE, "title": "two\nlines"}, "title"),
        ({**VIDEO_UPDATE, "title": "a <b> c"}, "title"),
        ({**VIDEO_UPDATE, "title": "   "}, "title"),
        ({**VIDEO_UPDATE, "description": "é" * 2501}, "description"),
        ({**VIDEO_UPDATE, "playlist_id": "UU" + "b" * 22}, "playlist_id"),
        ({**PLAYLIST_ADD, "playlist_id": None}, "playlist_id"),
        ({"action": "playlist-create", "title": "T", "privacy": "public"}, "channel_id"),
        ("video-like", "mapping"),
    ],
)
def test_bad_actions_are_refused_by_name(action, problem):
    with pytest.raises(ValueError, match=problem):
        validate_action(action)


@pytest.mark.parametrize(
    "action",
    [
        {**VIDEO_UPDATE, "title": "x" * 100, "description": "line one\nline two"},
        {**VIDEO_UPDATE, "description": "x" * 5000},
        {**CHANNEL_UPDATE, "description": "x" * 1000, "default_language": "zh-Hant-TW"},
        {**VIDEO_LIKE, "rating": "none"},
    ],
)
def test_actions_at_their_limits_are_accepted(action):
    assert validate_action(action) == action


def test_argv_carries_every_optional_field():
    video = {
        "action": "video-update",
        "video_id": VIDEO_ID,
        "description": "d",
        "tags": ["a", "b c"],
        "category_id": 22,
        "playlist_id": PLAYLIST_ID,
    }
    channel = {
        "action": "channel-update",
        "channel_id": CHANNEL_ID,
        "country": "US",
        "default_language": "en",
    }
    playlist = {**PLAYLIST_CREATE, "description": "d"}

    assert manage_argv(video)[3:] == [
        f"--id={VIDEO_ID}",
        "--description=d",
        "--tags=a,b c",
        "--categoryId=22",
        f"--playlistId={PLAYLIST_ID}",
        "--output=json",
        "--yes",
    ]
    assert manage_argv(channel)[3:6] == [
        f"--id={CHANNEL_ID}",
        "--country=US",
        "--defaultLanguage=en",
    ]
    assert "--description=d" in manage_argv(playlist)


def test_bad_action_is_not_queued(tmp_path, home):
    channel_md = make_channel(tmp_path)

    with pytest.raises(ValueError, match="rating"):
        queue_action(channel_md, {**VIDEO_LIKE, "rating": "dislike"})

    assert list((channel_md.parent / "queue").glob("*.yaml")) == []


def test_queued_item_shows_every_field(tmp_path, home):
    item = read_item(queue_action(make_channel(tmp_path), CHANNEL_UPDATE))

    assert item["kind"] == "manage"
    assert item["status"] == "pending"
    assert item["payload"] == {"action": CHANNEL_UPDATE}
    assert "Psychology, explained." in item["body"] and CHANNEL_ID in item["body"]


def test_approved_action_runs_yutu_once_and_logs_quota(tmp_path, home):
    channel_md = make_channel(tmp_path)
    item_path = approved(channel_md, PLAYLIST_CREATE)
    yutu = Yutu(stdout=json.dumps({"id": PLAYLIST_ID}))

    result = apply_action(channel_md, item_path, runner=yutu, now=NOW)

    assert yutu.calls == [manage_argv(PLAYLIST_CREATE)]
    assert result == {"status": "published", "action": "playlist-create", "id": PLAYLIST_ID}
    assert read_item(item_path)["status"] == "published"
    assert usage(tmp_path / "channels", bucket="data", now=NOW) == 50
    with pytest.raises(ValueError, match="already published"):
        apply_action(channel_md, item_path, runner=yutu, now=NOW)
    assert len(yutu.calls) == 1


def test_video_update_into_a_playlist_costs_two_writes(tmp_path, home):
    channel_md = make_channel(tmp_path)
    item_path = approved(channel_md, {**VIDEO_UPDATE, "playlist_id": PLAYLIST_ID})
    record_usage(tmp_path / "channels", bucket="data", units=9950, now=NOW)
    yutu = Yutu()

    with pytest.raises(ProviderError, match="fewer than 100"):
        apply_action(channel_md, item_path, runner=yutu, now=NOW)

    assert yutu.calls == []


def test_exactly_enough_quota_runs_the_action(tmp_path, home):
    channel_md = make_channel(tmp_path)
    item_path = approved(channel_md, VIDEO_LIKE)
    record_usage(tmp_path / "channels", bucket="data", units=9950, now=NOW)

    assert apply_action(channel_md, item_path, runner=Yutu(), now=NOW)["status"] == "published"
    assert usage(tmp_path / "channels", bucket="data", now=NOW) == 10000


def test_forged_item_outside_the_queue_is_not_run(tmp_path, home):
    channel_md = make_channel(tmp_path)
    genuine = approved(channel_md, VIDEO_LIKE)
    forged = tmp_path / "notes" / "draft.yaml"
    forged.parent.mkdir()
    forged.write_text(genuine.read_text(encoding="utf-8"), encoding="utf-8")
    yutu = Yutu()

    with pytest.raises(ValueError, match="not in this channel's queue"):
        apply_action(channel_md, forged, runner=yutu, now=NOW)

    assert yutu.calls == []


def test_item_of_another_kind_carrying_an_action_is_not_run(tmp_path, home):
    channel_md = make_channel(tmp_path)
    item_path = add_item(
        channel_md.parent,
        kind="decision",
        title="t",
        body="harmless",
        payload={"action": VIDEO_LIKE},
    )
    owner_decides(item_path, "approve", answer="y", now=NOW)
    yutu = Yutu()

    with pytest.raises(ValueError, match="not a manage item"):
        apply_action(channel_md, item_path, runner=yutu, now=NOW)

    assert yutu.calls == []


def test_action_swapped_for_another_valid_one_after_approval_is_not_run(tmp_path, home):
    channel_md = make_channel(tmp_path)
    item_path = approved(channel_md, VIDEO_LIKE)
    text = item_path.read_text(encoding="utf-8")
    item_path.write_text(text.replace(VIDEO_ID, "abcdefghijk"), encoding="utf-8")
    yutu = Yutu()

    with pytest.raises(ValueError, match="changed after"):
        apply_action(channel_md, item_path, runner=yutu, now=NOW)

    assert yutu.calls == []


def test_rejected_item_is_not_run(tmp_path, home):
    channel_md = make_channel(tmp_path)
    item_path = queue_action(channel_md, VIDEO_LIKE)
    decide(item_path, "reject", answer="n", confirmed_by="terminal", now=NOW)
    yutu = Yutu()

    with pytest.raises(ValueError, match="not approved"):
        apply_action(channel_md, item_path, runner=yutu, now=NOW)

    assert yutu.calls == []


def test_apply_while_another_run_holds_the_item_is_refused(tmp_path, home):
    channel_md = make_channel(tmp_path)
    item_path = approved(channel_md, VIDEO_LIKE)
    item_path.with_suffix(".posting").touch()
    yutu = Yutu()

    with pytest.raises(ValueError, match="already being posted"):
        apply_action(channel_md, item_path, runner=yutu, now=NOW)

    assert yutu.calls == []
    assert read_item(item_path)["status"] == "approved"
    assert usage(tmp_path / "channels", bucket="data", now=NOW) == 0


def test_second_run_started_during_the_first_does_not_run_yutu_again(tmp_path, home):
    channel_md = make_channel(tmp_path)
    item_path = approved(channel_md, PLAYLIST_CREATE)
    calls = []

    def yutu_that_is_raced(argv):
        calls.append(argv)
        with pytest.raises(ValueError, match="already being posted"):
            apply_action(channel_md, item_path, runner=yutu_that_is_raced, now=NOW)
        return subprocess.CompletedProcess(argv, 0, "", "")

    apply_action(channel_md, item_path, runner=yutu_that_is_raced, now=NOW)

    assert len(calls) == 1


def test_any_failure_of_the_run_marks_the_item_failed(tmp_path, home):
    channel_md = make_channel(tmp_path)
    item_path = approved(channel_md, VIDEO_LIKE)

    def broken(argv):
        raise PermissionError("yutu is not executable")

    with pytest.raises(PermissionError):
        apply_action(channel_md, item_path, runner=broken, now=NOW)

    assert read_item(item_path)["status"] == "failed"


def test_apply_approved_runs_each_approved_item_and_reports_failures(tmp_path, home):
    channel_md = make_channel(tmp_path)
    liked = approved(channel_md, VIDEO_LIKE)
    pending = queue_action(channel_md, PLAYLIST_CREATE)
    tampered = approved(channel_md, VIDEO_UPDATE)
    text = tampered.read_text(encoding="utf-8")
    tampered.write_text(text.replace("privacy: public", "privacy: unlisted"), encoding="utf-8")
    yutu = Yutu()

    result = apply_approved(channel_md, runner=yutu, now=NOW)

    assert [done["item"] for done in result["results"]] == [str(liked)]
    assert [failed["item"] for failed in result["errors"]] == [str(tampered)]
    assert "changed after" in result["errors"][0]["error"]
    assert read_item(pending)["status"] == "pending"
    assert yutu.calls == [manage_argv(VIDEO_LIKE)]


@pytest.mark.parametrize("confirmed_by", [None, "agent"])
def test_action_the_owner_did_not_approve_is_not_run(tmp_path, home, confirmed_by):
    channel_md = make_channel(tmp_path)
    item_path = queue_action(channel_md, VIDEO_LIKE)
    if confirmed_by:
        decide(item_path, "approve", answer="y", confirmed_by=confirmed_by, now=NOW)
    yutu = Yutu()

    with pytest.raises(ValueError, match="not approved"):
        apply_action(channel_md, item_path, runner=yutu, now=NOW)

    assert yutu.calls == []


def test_braked_channel_runs_nothing(tmp_path, home):
    channel_md = make_channel(tmp_path)
    item_path = approved(channel_md, VIDEO_LIKE)
    set_brake(tmp_path / "channels", "youtube-acme", "token error", now=NOW)
    yutu = Yutu()

    with pytest.raises(ValueError, match="brake"):
        apply_action(channel_md, item_path, runner=yutu, now=NOW)

    assert yutu.calls == []


def test_spent_quota_runs_nothing(tmp_path, home):
    channel_md = make_channel(tmp_path)
    item_path = approved(channel_md, VIDEO_LIKE)
    record_usage(tmp_path / "channels", bucket="data", units=9960, now=NOW)
    yutu = Yutu()

    with pytest.raises(ProviderError, match="quota"):
        apply_action(channel_md, item_path, runner=yutu, now=NOW)

    assert yutu.calls == []
    assert read_item(item_path)["status"] == "approved"


def test_failed_yutu_marks_the_item_failed(tmp_path, home):
    channel_md = make_channel(tmp_path)
    item_path = approved(channel_md, VIDEO_UPDATE)

    with pytest.raises(ToolError, match="forbidden"):
        apply_action(channel_md, item_path, runner=Yutu(code=1, stderr="forbidden\n"), now=NOW)

    item = read_item(item_path)
    assert item["status"] == "failed"
    assert "forbidden" in item["outcome"]["error"]
    assert usage(tmp_path / "channels", bucket="data", now=NOW) == 50


def test_payload_changed_to_a_refused_value_is_not_run(tmp_path, home):
    channel_md = make_channel(tmp_path)
    item_path = approved(channel_md, VIDEO_LIKE)
    text = item_path.read_text(encoding="utf-8")
    item_path.write_text(text.replace("rating: like", "rating: dislike"), encoding="utf-8")
    yutu = Yutu()

    with pytest.raises(ValueError, match="changed after"):
        apply_action(channel_md, item_path, runner=yutu, now=NOW)

    assert yutu.calls == []


def test_tiktok_channel_is_refused(tmp_path, home):
    channel_md = make_channel(tmp_path, platform="tiktok")

    with pytest.raises(ValueError, match="YouTube"):
        queue_action(channel_md, VIDEO_LIKE)


def test_apply_approved_stops_on_a_quota_error_so_the_brake_can_fire(tmp_path, home):
    channel_md = make_channel(tmp_path)
    first = approved(channel_md, VIDEO_LIKE)
    second = approved(channel_md, {**VIDEO_LIKE, "video_id": "abcdefghijk"})
    record_usage(tmp_path / "channels", bucket="data", units=9960, now=NOW)

    with pytest.raises(ProviderError, match="quota"):
        apply_approved(channel_md, runner=Yutu(), now=NOW)

    assert {read_item(first)["status"], read_item(second)["status"]} == {"approved"}


def test_manage_item_that_only_says_terminal_is_not_run(tmp_path, home):
    channel_md = make_channel(tmp_path)
    item_path = queue_action(channel_md, VIDEO_LIKE)
    decide(item_path, "approve", answer="y", confirmed_by="terminal", now=NOW)
    yutu = Yutu()

    with pytest.raises(ValueError, match="not approved"):
        apply_action(channel_md, item_path, runner=yutu, now=NOW)

    assert yutu.calls == []
