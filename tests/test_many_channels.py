"""One video on several channels, the lessons after it, and the overview of all channels."""

import json
import subprocess
from datetime import UTC, datetime, timedelta

import ideas
import pytest
import yaml
from auth import record_auth
from lessons import lessons_due, read_lessons, record_lesson
from overview import overview
from package import read_package
from published import is_published, record_owner_post, record_publication
from sharing import share_video
from tiktok_publish import write_package
from workspace import (
    add_brand,
    add_channel,
    all_channels,
    default_start,
    init_workspace,
    remember_workspace,
    rename_channel,
    use_channel,
)

NOW = datetime(2026, 12, 14, 9, tzinfo=UTC)
IDEA = "2026-12-20-trees"


@pytest.fixture
def root(tmp_path):
    root = init_workspace(tmp_path / "channels")
    add_brand(root, "acme")
    add_brand(root, "other")
    return root


def channel(root, platform, brand="acme"):
    return add_channel(
        root, brand, platform=platform, handle="@acme", language="en", presentation="faceless"
    )


def add_idea(channel_md, title="Why trees talk at night", target_date="2026-12-20", idea_id=IDEA):
    return ideas.add_idea(
        channel_md.parent,
        title=title,
        pillar="Hub",
        format="short",
        target_date=target_date,
        source="s",
        idea_id=idea_id,
    )


def make_video(channel_md, idea_id=IDEA):
    folder = channel_md.parent / "videos" / idea_id
    folder.mkdir(parents=True)
    for name in ("video.mp4", "package.yaml", "script.md", "en.srt", "cover.psd"):
        (folder / name).write_text(name, encoding="utf-8")
    return folder


def post(channel_md, at, idea_id=IDEA):
    platform = channel_md.parent.name.split("-")[0]
    (channel_md.parent / "videos" / idea_id).mkdir(parents=True, exist_ok=True)
    return record_owner_post(
        channel_md.parent, idea_id, platform=platform, url="u", video_id="9", now=NOW,
        published_at=at,
    )  # fmt: skip


def test_share_copies_the_video_not_the_package(root):
    youtube, instagram = channel(root, "youtube"), channel(root, "instagram")
    add_idea(youtube)
    make_video(youtube)

    copy = share_video(youtube, IDEA, instagram, now=NOW)

    names = {path.name for path in copy.iterdir()}
    assert names == {"video.mp4", "script.md", "en.srt", "shared.yaml"}
    assert ideas.find_idea(instagram.parent, IDEA)["status"] == "ready"
    with pytest.raises(ValueError, match="already exists"):
        share_video(youtube, IDEA, instagram, now=NOW)


def test_share_stays_inside_one_brand_and_video_platforms(root):
    youtube = channel(root, "youtube")
    make_video(youtube)

    with pytest.raises(ValueError, match="same brand"):
        share_video(youtube, IDEA, channel(root, "tiktok", brand="other"), now=NOW)
    with pytest.raises(ValueError, match="no videos"):
        share_video(youtube, IDEA, channel(root, "bluesky"), now=NOW)
    with pytest.raises(LookupError, match="no finished"):
        share_video(youtube, "missing", channel(root, "instagram"), now=NOW)


def test_owner_post_needs_no_queue_item_and_keeps_the_real_time(root):
    tiktok = channel(root, "tiktok")
    add_idea(tiktok)
    went_live = NOW - timedelta(hours=22)

    path = post(tiktok, went_live)

    record = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert record["go_live_at"] == "2026-12-13T11:00:00Z" and record["platform"] == "tiktok"
    assert is_published(tiktok.parent, IDEA)
    assert ideas.find_idea(tiktok.parent, IDEA)["status"] == "published"
    with pytest.raises(ValueError, match="future"):
        post(tiktok, NOW + timedelta(hours=1))


def test_lessons_fall_due_at_48_hours_and_28_days(root):
    tiktok = channel(root, "tiktok")
    live = NOW - timedelta(hours=49)
    post(tiktok, live)

    assert lessons_due(tiktok.parent, "tiktok", now=NOW - timedelta(hours=2)) == []
    assert [due["stage"] for due in lessons_due(tiktok.parent, "tiktok", now=NOW)] == ["48h"]
    record_lesson(
        tiktok.parent, "tiktok", IDEA, stage="48h", views=812, lesson="Slow open", now=NOW
    )
    assert lessons_due(tiktok.parent, "tiktok", now=NOW) == []
    later = live + timedelta(days=28)
    assert [due["stage"] for due in lessons_due(tiktok.parent, "tiktok", now=later)] == ["28d"]
    assert read_lessons(tiktok.parent)[0]["views"] == 812


def test_a_lesson_needs_a_live_post_and_real_views(root):
    tiktok = channel(root, "tiktok")
    with pytest.raises(LookupError, match="not live"):
        record_lesson(tiktok.parent, "tiktok", IDEA, stage="48h", views=1, lesson="x", now=NOW)
    post(tiktok, NOW)
    with pytest.raises(ValueError, match="views"):
        record_lesson(tiktok.parent, "tiktok", IDEA, stage="48h", views=-1, lesson="x", now=NOW)


def test_overview_shows_every_channel_the_calendar_and_clashes(root):
    youtube, tiktok = channel(root, "youtube"), channel(root, "tiktok", brand="other")
    channel(root, "bluesky")
    add_idea(youtube)
    add_idea(youtube, title="Mushrooms", idea_id="m")
    add_idea(tiktok, title="Why trees talk at all", target_date="2026-12-22", idea_id="t")
    add_idea(tiktok, title="Far away", target_date="2027-03-01", idea_id="far")
    add_idea(tiktok, title="Late one", target_date="2026-12-01", idea_id="late")
    post(tiktok, NOW - timedelta(days=3), idea_id="old")
    credentials = root.parent / "home"
    credentials.mkdir()
    record_auth(credentials, "youtube", NOW)

    page = overview(root, all_channels(root), now=NOW)

    rows = {row["channel"]: row for row in page["channels"]}
    assert set(rows) == {"youtube-acme", "tiktok-acme", "bluesky-acme"}
    assert rows["youtube-acme"]["next_post"]["date"] == "2026-12-20"
    assert rows["tiktok-acme"]["launch_phase"] == "P4"
    assert rows["tiktok-acme"]["overdue_ideas"] == ["late"]
    assert rows["tiktok-acme"]["last_post"]["views"] is None
    assert rows["tiktok-acme"]["lessons_due"][0]["stage"] == "48h"
    assert [entry["idea_id"] for entry in page["calendar"]] == [IDEA, "m", "t"]
    assert sum(text.startswith("same day") for text in page["clashes"]) == 1
    assert sum(text.startswith("same topic") for text in page["clashes"]) == 1


def test_overview_names_an_uploaded_video_with_no_go_live_time(root):
    youtube = channel(root, "youtube")
    record_publication(
        youtube.parent, IDEA, platform="youtube", status="published",
        details={"url": "u", "video_id": "9", "go_live_at": None}, now=NOW,
    )  # fmt: skip

    assert overview(root, [youtube], now=NOW)["channels"][0]["go_live_unknown"] == [IDEA]

    post(youtube, NOW - timedelta(hours=1))
    assert overview(root, [youtube], now=NOW)["channels"][0]["go_live_unknown"] == []


def test_a_shared_video_on_two_channels_is_not_a_clash(root):
    for platform in ("youtube", "instagram"):
        add_idea(channel(root, platform))

    assert overview(root, all_channels(root), now=NOW)["clashes"] == []


def test_instagram_gets_a_ready_to_post_folder(root, tmp_path):
    instagram = channel(root, "instagram")
    folder = make_video(instagram)
    package = {"caption": "Trees", "hashtags": ["forest"], "ai_disclosure": True}
    (folder / "package.yaml").write_text(yaml.safe_dump(package), encoding="utf-8")
    checked = read_package(folder / "package.yaml", platform="instagram", now=NOW)

    ready = write_package(
        instagram.parent,
        IDEA,
        folder / "video.mp4",
        checked,
        platform="instagram",
        runner=lambda argv: subprocess.CompletedProcess(argv, 0, "", ""),
    )

    assert ready.name == f"instagram-{IDEA}"
    assert (ready / "caption.txt").read_text(encoding="utf-8") == "Trees\n\n#forest\n"
    assert "AI label" in (ready / "checklist.md").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        ({"hashtags": ["t"] * 31}, "30 hashtags"),
        ({"caption": "@a " * 21}, "20 @ mentions"),
        ({"caption": "x" * 2199, "hashtags": ["t"]}, "2200"),
    ],
)
def test_instagram_limits(tmp_path, change, problem):
    path = tmp_path / "package.yaml"
    path.write_text(yaml.safe_dump({"ai_disclosure": False, **change}), encoding="utf-8")

    with pytest.raises(ValueError, match=problem):
        read_package(path, platform="instagram", now=NOW)


def test_rename_moves_the_channel_and_keeps_its_sign_in(root):
    youtube = channel(root, "youtube")
    use_channel(root, "youtube-acme")
    before = yaml.safe_load(youtube.read_text(encoding="utf-8").split("---")[1])

    renamed = rename_channel(root, "youtube-acme", "NewName")

    after = yaml.safe_load(renamed.read_text(encoding="utf-8").split("---")[1])
    assert renamed.parent.name == after["id"] == "youtube-NewName"
    assert after["handle"] == "@NewName" and after["credentials"] == before["credentials"]
    assert "youtube-NewName" in (root / ".channelsmith" / "config.yaml").read_text("utf-8")


@pytest.mark.parametrize("handle", ["", "@", "a/b", "a'b", "a b"])
def test_rename_refuses_what_is_not_a_handle(root, handle):
    channel(root, "youtube")
    with pytest.raises(ValueError, match="not a handle"):
        rename_channel(root, "youtube-acme", handle)


def test_rename_waits_for_open_queue_items(root):
    from approval_queue import add_item

    youtube = channel(root, "youtube")
    add_item(youtube.parent, kind="publish", title="t", body="", payload={"idea_id": IDEA})
    with pytest.raises(ValueError, match="queue items first"):
        rename_channel(root, "youtube-acme", "new")


def test_commands_outside_a_workspace_use_the_remembered_one(root, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert default_start() == tmp_path

    assert remember_workspace(root) is True

    assert default_start() == root
    monkeypatch.chdir(root / "brands")
    assert default_start() == root / "brands"


def test_a_new_channel_gets_only_its_platforms_checklist(root):
    text = (channel(root, "tiktok").parent / "launch-checklist.md").read_text(encoding="utf-8")

    assert text.startswith("---\nphase: P0\n---")
    assert "P2 — TikTok" in text and "YouTube" not in text and "Instagram" not in text


def test_captions_failure_never_fails_the_upload(tmp_path):
    from youtube_publish import upload_video

    (tmp_path / ".channelsmith").mkdir()
    package = {
        "title": "T", "description": "", "tags": [], "category_id": 27, "privacy": "private",
        "publish_at": None, "thumbnail": None, "playlist_id": None, "made_for_kids": False,
        "ai_disclosure": False, "captions": "en.srt", "captions_language": "en",
    }  # fmt: skip
    calls = []

    def yutu(argv):
        calls.append(argv)
        if argv[1] == "caption":
            return subprocess.CompletedProcess(argv, 1, "", "quota")
        return subprocess.CompletedProcess(argv, 0, json.dumps({"id": "v1"}), "")

    uploaded = upload_video(
        tmp_path / "video.mp4", package, credentials_dir=tmp_path, workspace=tmp_path,
        runner=yutu, now=NOW,
    )  # fmt: skip

    assert uploaded["video_id"] == "v1" and "quota" in uploaded["captions"]
    assert "--isAutoSynced=false" in calls[1]
    assert str(tmp_path / "en.srt").removeprefix("/") in calls[1]
