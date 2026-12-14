import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import publish
import pytest
import yaml
from approval_queue import decide, read_item
from publish import queue_batch, queue_publish, run_publish
from published import record_owner_post
from terminal_approval import owner_decides
from workspace import add_brand, add_channel, init_workspace

NOW = datetime(2026, 11, 25, 9, tzinfo=UTC)
IDEA = "2026-12-01-trees"
VIDEO_SECONDS = 45.0
YOUTUBE_PACKAGE = {
    "title": "Trees talk",
    "description": "d",
    "tags": ["t"],
    "category_id": 27,
    "ai_disclosure": False,
}
TIKTOK_PACKAGE = {
    "caption": "Trees",
    "hashtags": ["t"],
    "privacy_level": "SELF_ONLY",
    "ai_disclosure": False,
}


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))


def ffprobe_ok(argv):
    return subprocess.CompletedProcess(argv, 0, json.dumps({"format": {"duration": "45.004"}}), "")


@pytest.fixture(autouse=True)
def video_length(monkeypatch):
    monkeypatch.setattr(publish, "default_probe", ffprobe_ok)


@pytest.fixture(autouse=True)
def preflight_passed(monkeypatch):
    """What the preflight checks is tested in test_preflight.py."""
    monkeypatch.setattr(
        publish, "run_preflight", lambda *a, **k: {"idea_id": a[1], "ready": True, "results": []}
    )


def make_ready(tmp_path, *, platform="youtube", publish="after-batch", idea=IDEA):
    root = tmp_path / "channels"
    init_workspace(root)
    add_brand(root, "acme")
    channel_md = add_channel(
        root, "acme", platform=platform, handle="@acme", language="en", presentation="faceless"
    )
    text = channel_md.read_text(encoding="utf-8")
    channel_md.write_text(
        text.replace("credentials:", f"auto_approve:\n  publish: {publish}\ncredentials:"),
        encoding="utf-8",
    )
    channel = channel_md.parent
    render = channel / "videos" / idea
    render.mkdir(parents=True)
    (render / "video.mp4").write_bytes(b"video")
    package = YOUTUBE_PACKAGE if platform == "youtube" else TIKTOK_PACKAGE
    (render / "package.yaml").write_text(yaml.safe_dump(package), encoding="utf-8")
    return channel_md


def yutu_ok(argv):
    return subprocess.CompletedProcess(argv, 0, json.dumps({"id": "vid1"}), "")


def test_queue_publish_writes_item(tmp_path, home):
    channel_md = make_ready(tmp_path)

    item = read_item(queue_publish(channel_md, IDEA, now=NOW))

    assert item["kind"] == "publish"
    assert item["payload"]["idea_id"] == IDEA
    assert item["payload"]["package"]["category_id"] == 27
    assert item["payload"]["duration_s"] == VIDEO_SECONDS


def test_queue_needs_the_owners_video(tmp_path, home):
    channel_md = make_ready(tmp_path)
    (channel_md.parent / "videos" / IDEA / "video.mp4").unlink()

    with pytest.raises(ValueError, match=r"no video\.mp4"):
        queue_publish(channel_md, IDEA, now=NOW)


def test_queue_twice_refused(tmp_path, home):
    channel_md = make_ready(tmp_path)
    queue_publish(channel_md, IDEA, now=NOW)

    with pytest.raises(ValueError, match="already"):
        queue_publish(channel_md, IDEA, now=NOW)


def test_batch_approval_publishes_under_after_batch(tmp_path, home):
    channel_md = make_ready(tmp_path)
    item_path = queue_publish(channel_md, IDEA, now=NOW)
    batch = queue_batch(channel_md, week="2026-W49")
    owner_decides(batch, "approve", answer="y", now=NOW)

    result = run_publish(channel_md, item_path, runner=yutu_ok, now=NOW)

    assert result["status"] == "published"
    assert read_item(item_path)["status"] == "published"
    record = yaml.safe_load(
        (channel_md.parent / "published" / f"{IDEA}.yaml").read_text(encoding="utf-8")
    )
    assert record["video_id"] == "vid1"
    assert record["duration_s"] == VIDEO_SECONDS
    assert "vid1" in (channel_md.parent / "published" / "publish-log.md").read_text(
        encoding="utf-8"
    )


def test_unapproved_item_refused(tmp_path, home):
    channel_md = make_ready(tmp_path)
    item_path = queue_publish(channel_md, IDEA, now=NOW)

    with pytest.raises(ValueError, match="not approved"):
        run_publish(channel_md, item_path, runner=yutu_ok, now=NOW)


def test_never_mode_ignores_the_batch(tmp_path, home):
    channel_md = make_ready(tmp_path, publish="never")
    item_path = queue_publish(channel_md, IDEA, now=NOW)
    owner_decides(queue_batch(channel_md, week="2026-W49"), "approve", answer="y", now=NOW)

    with pytest.raises(ValueError, match="not approved"):
        run_publish(channel_md, item_path, runner=yutu_ok, now=NOW)


def test_published_item_is_not_published_twice(tmp_path, home):
    channel_md = make_ready(tmp_path, publish="never")
    item_path = queue_publish(channel_md, IDEA, now=NOW)
    owner_decides(item_path, "approve", answer="y", now=NOW)
    run_publish(channel_md, item_path, runner=yutu_ok, now=NOW)

    with pytest.raises(ValueError, match="already published"):
        run_publish(channel_md, item_path, runner=yutu_ok, now=NOW)


def test_failed_upload_is_recorded(tmp_path, home):
    channel_md = make_ready(tmp_path, publish="never")
    item_path = queue_publish(channel_md, IDEA, now=NOW)
    owner_decides(item_path, "approve", answer="y", now=NOW)

    with pytest.raises(Exception, match="auth youtube"):
        run_publish(
            channel_md,
            item_path,
            runner=lambda argv: subprocess.CompletedProcess(argv, 1, "", "no token"),
            now=NOW,
        )
    assert read_item(item_path)["status"] == "failed"


def test_tiktok_package_then_owner_post(tmp_path, home):
    channel_md = make_ready(tmp_path, platform="tiktok", publish="never")
    item_path = queue_publish(channel_md, IDEA, now=NOW)
    owner_decides(item_path, "approve", answer="y", now=NOW)

    def ffmpeg(argv):
        Path(argv[-1]).write_bytes(b"jpg")
        return subprocess.CompletedProcess(argv, 0, "", "")

    result = run_publish(channel_md, item_path, runner=ffmpeg, now=NOW)

    assert result["status"] == "packaged"
    assert (channel_md.parent / "queue" / f"tiktok-{IDEA}" / "checklist.md").is_file()
    record_owner_post(
        channel_md.parent,
        IDEA,
        platform="tiktok",
        url="https://tiktok.com/@acme/video/9",
        video_id="9",
        now=NOW,
    )
    record = yaml.safe_load(
        (channel_md.parent / "published" / f"{IDEA}.yaml").read_text(encoding="utf-8")
    )
    assert record["status"] == "published"
    assert record["go_live_at"] == "2026-11-25T09:00:00Z"


def test_owner_post_for_unknown_idea(tmp_path):
    with pytest.raises(LookupError, match="nope"):
        record_owner_post(tmp_path, "nope", platform="tiktok", url="u", video_id="1", now=NOW)


def test_an_item_that_only_says_approved_does_not_publish(tmp_path, home):
    channel_md = make_ready(tmp_path, publish="never")
    item_path = queue_publish(channel_md, IDEA, now=NOW)
    decide(item_path, "approve", answer="y", confirmed_by="terminal", now=NOW)

    with pytest.raises(ValueError, match="not approved"):
        run_publish(channel_md, item_path, runner=yutu_ok, now=NOW)


def test_a_batch_that_only_says_approved_publishes_nothing(tmp_path, home):
    channel_md = make_ready(tmp_path)
    item_path = queue_publish(channel_md, IDEA, now=NOW)
    decide(
        queue_batch(channel_md, week="2026-W49"),
        "approve",
        answer="y",
        confirmed_by="terminal",
        now=NOW,
    )

    with pytest.raises(ValueError, match="not approved"):
        run_publish(channel_md, item_path, runner=yutu_ok, now=NOW)


def test_item_changed_after_its_batch_was_approved_is_refused(tmp_path, home):
    channel_md = make_ready(tmp_path)
    item_path = queue_publish(channel_md, IDEA, now=NOW)
    owner_decides(queue_batch(channel_md, week="2026-W49"), "approve", answer="y", now=NOW)
    text = item_path.read_text(encoding="utf-8")
    item_path.write_text(text.replace("privacy: private", "privacy: public"), encoding="utf-8")

    with pytest.raises(ValueError, match="not approved"):
        run_publish(channel_md, item_path, runner=yutu_ok, now=NOW)


def test_batch_listing_bare_paths_must_be_queued_again(tmp_path, home):
    channel_md = make_ready(tmp_path)
    item_path = queue_publish(channel_md, IDEA, now=NOW)
    batch = queue_batch(channel_md, week="2026-W49")
    item = yaml.safe_load(batch.read_text(encoding="utf-8"))
    item["payload"] = {"items": [str(item_path)]}
    batch.write_text(yaml.safe_dump(item), encoding="utf-8")
    owner_decides(batch, "approve", answer="y", now=NOW)

    with pytest.raises(ValueError, match="not approved"):
        run_publish(channel_md, item_path, runner=yutu_ok, now=NOW)


def test_batch_approved_item_interrupted_once_still_publishes(tmp_path, home):
    import approval_queue

    channel_md = make_ready(tmp_path)
    item_path = queue_publish(channel_md, IDEA, now=NOW)
    batch_path = owner_batch(channel_md)
    approval_queue.approve_by_batch(
        item_path, {**read_item(batch_path), "path": str(batch_path)}, now=NOW
    )

    assert run_publish(channel_md, item_path, runner=yutu_ok, now=NOW)["status"] == "published"


def test_publish_item_outside_the_queue_is_refused(tmp_path, home):
    channel_md = make_ready(tmp_path, publish="never")
    item_path = queue_publish(channel_md, IDEA, now=NOW)
    owner_decides(item_path, "approve", answer="y", now=NOW)
    elsewhere = tmp_path / "elsewhere.yaml"
    item_path.rename(elsewhere)
    item_path.symlink_to(elsewhere)

    with pytest.raises(ValueError, match="not in this channel's queue"):
        run_publish(channel_md, item_path, runner=yutu_ok, now=NOW)


def owner_batch(channel_md):
    batch = queue_batch(channel_md, week="2026-W49")
    owner_decides(batch, "approve", answer="y", now=NOW)
    return batch


def approve(item_path):
    owner_decides(item_path, "approve", answer="y", now=NOW)


def published_record(channel_md):
    return yaml.safe_load(
        (channel_md.parent / "published" / f"{IDEA}.yaml").read_text(encoding="utf-8")
    )


@pytest.mark.parametrize(
    ("change", "go_live"),
    [
        ({"privacy": "public"}, "2026-11-25T09:00:00Z"),
        ({"publish_at": "2026-12-01T15:00:00Z"}, "2026-12-01T15:00:00Z"),
    ],
)
def test_go_live_time(tmp_path, home, change, go_live):
    channel_md = make_ready(tmp_path, publish="never")
    package = channel_md.parent / "videos" / IDEA / "package.yaml"
    package.write_text(yaml.safe_dump({**YOUTUBE_PACKAGE, **change}), encoding="utf-8")
    item_path = queue_publish(channel_md, IDEA, now=NOW)
    approve(item_path)

    run_publish(channel_md, item_path, runner=yutu_ok, now=NOW)

    assert published_record(channel_md)["go_live_at"] == go_live


def test_publish_at_passed_by_run_time_is_refused(tmp_path, home):
    channel_md = make_ready(tmp_path, publish="never")
    package = channel_md.parent / "videos" / IDEA / "package.yaml"
    package.write_text(
        yaml.safe_dump({**YOUTUBE_PACKAGE, "publish_at": "2026-11-26T09:00:00Z"}), encoding="utf-8"
    )
    item_path = queue_publish(channel_md, IDEA, now=NOW)
    approve(item_path)

    with pytest.raises(ValueError, match="publish_at"):
        run_publish(channel_md, item_path, runner=yutu_ok, now=datetime(2026, 11, 27, tzinfo=UTC))
    assert read_item(item_path)["status"] == "approved"


def test_video_changed_after_approval_is_refused(tmp_path, home):
    channel_md = make_ready(tmp_path, publish="never")
    item_path = queue_publish(channel_md, IDEA, now=NOW)
    approve(item_path)
    (channel_md.parent / "videos" / IDEA / "video.mp4").write_bytes(b"another video")

    with pytest.raises(ValueError, match="changed since"):
        run_publish(channel_md, item_path, runner=yutu_ok, now=NOW)


def test_thumbnail_swapped_after_approval_is_refused(tmp_path, home):
    channel_md = make_ready(tmp_path, publish="never")
    folder = channel_md.parent / "videos" / IDEA
    (folder / "t.png").write_bytes(b"approved")
    package = {**YOUTUBE_PACKAGE, "thumbnail": "t.png"}
    (folder / "package.yaml").write_text(yaml.safe_dump(package), encoding="utf-8")
    item_path = queue_publish(channel_md, IDEA, now=NOW)
    approve(item_path)
    (folder / "t.png").write_bytes(b"swapped")

    with pytest.raises(ValueError, match=r"t\.png changed"):
        run_publish(channel_md, item_path, runner=yutu_ok, now=NOW)


def test_an_unpinned_thumbnail_from_an_older_version_is_refused():
    from publish import check_still_valid

    video = Path(__file__)
    payload = {"video": str(video), "duration_s": 1, "sha256": publish.sha256(video)}
    with pytest.raises(ValueError, match="queue it again"):
        check_still_valid({**payload, "package": {"thumbnail": "t.png"}}, NOW)
    check_still_valid({**payload, "package": {}}, NOW)


def test_item_being_published_elsewhere_is_refused(tmp_path, home):
    channel_md = make_ready(tmp_path, publish="never")
    item_path = queue_publish(channel_md, IDEA, now=NOW)
    approve(item_path)
    (channel_md.parent / "videos" / IDEA / ".publishing").write_text("", encoding="utf-8")

    with pytest.raises(ValueError, match="already being published"):
        run_publish(channel_md, item_path, runner=yutu_ok, now=NOW)


def test_failed_upload_needs_retry_flag_to_requeue(tmp_path, home):
    channel_md = make_ready(tmp_path, publish="never")
    item_path = queue_publish(channel_md, IDEA, now=NOW)
    approve(item_path)
    with pytest.raises(Exception, match="auth youtube"):
        run_publish(
            channel_md,
            item_path,
            runner=lambda argv: subprocess.CompletedProcess(argv, 1, "out", "boom"),
            now=NOW,
        )
    assert "boom" in read_item(item_path)["outcome"]["error"]

    with pytest.raises(ValueError, match="Studio"):
        queue_publish(channel_md, IDEA, now=NOW)
    assert queue_publish(channel_md, IDEA, now=NOW, retry=True).is_file()


def test_approval_body_shows_what_goes_public(tmp_path, home):
    channel_md = make_ready(tmp_path)

    body = read_item(queue_publish(channel_md, IDEA, now=NOW))["body"]

    for text in ("privacy: private", "AI disclosure: no", "length: 45.0 s", "video.mp4"):
        assert text in body


def test_batch_lists_each_item(tmp_path, home):
    channel_md = make_ready(tmp_path)
    queue_publish(channel_md, IDEA, now=NOW)

    assert "Publish Trees talk" in read_item(queue_batch(channel_md, week="2026-W49"))["body"]


def test_inbox_mode_end_to_end(tmp_path, home):
    from test_tiktok_publish import FakeTikTok, write_credentials

    channel_md = make_ready(tmp_path, platform="tiktok", publish="never")
    text = channel_md.read_text(encoding="utf-8").replace(
        "credentials:", "publish:\n  tiktok_mode: inbox\ncredentials:"
    )
    channel_md.write_text(text, encoding="utf-8")
    credentials = tmp_path / "home" / ".config" / "channelsmith" / "tiktok-acme"
    credentials.mkdir(parents=True)
    write_credentials(credentials)
    item_path = queue_publish(channel_md, IDEA, now=NOW)
    approve(item_path)

    def ffmpeg(argv):
        Path(argv[-1]).write_bytes(b"jpg")
        return subprocess.CompletedProcess(argv, 0, "", "")

    result = run_publish(channel_md, item_path, runner=ffmpeg, http=FakeTikTok(), now=NOW)

    assert result["status"] == "inboxed"
    assert result["publish_id"] == "p1"
    assert (channel_md.parent / "queue" / f"tiktok-{IDEA}" / "checklist.md").is_file()


def test_owner_post_marks_the_queue_item_published(tmp_path, home):
    channel_md = make_ready(tmp_path, platform="tiktok", publish="never")
    item_path = queue_publish(channel_md, IDEA, now=NOW)
    approve(item_path)

    def ffmpeg(argv):
        Path(argv[-1]).write_bytes(b"jpg")
        return subprocess.CompletedProcess(argv, 0, "", "")

    run_publish(channel_md, item_path, runner=ffmpeg, now=NOW)
    record_owner_post(channel_md.parent, IDEA, platform="tiktok", url="u", video_id="9", now=NOW)

    assert read_item(item_path)["status"] == "published"


def test_owner_post_refused_for_another_video_of_the_same_idea(tmp_path, home):
    channel_md = make_ready(tmp_path, publish="never")
    item_path = queue_publish(channel_md, IDEA, now=NOW)
    approve(item_path)
    run_publish(channel_md, item_path, runner=yutu_ok, now=NOW)

    with pytest.raises(ValueError, match="already published as vid1"):
        record_owner_post(
            channel_md.parent, IDEA, platform="tiktok", url="u", video_id="9", now=NOW
        )


def test_braked_channel_publishes_nothing(tmp_path, home):
    from brake import set_brake
    from workspace import find_workspace

    channel_md = make_ready(tmp_path, publish="never")
    item_path = queue_publish(channel_md, IDEA, now=NOW)
    approve(item_path)
    set_brake(find_workspace(channel_md), "youtube-acme", "token error", now=NOW)

    with pytest.raises(ValueError, match="brake"):
        run_publish(channel_md, item_path, runner=yutu_ok, now=NOW)


def test_length_is_read_from_ffprobe(tmp_path, home):
    channel_md = make_ready(tmp_path)

    item = read_item(queue_publish(channel_md, IDEA, now=NOW, runner=ffprobe_ok))

    assert item["payload"]["duration_s"] == 45.0


@pytest.mark.parametrize("duration", [None, "N/A", "0"])
def test_video_without_a_length_is_refused_by_name(tmp_path, home, duration):
    channel_md = make_ready(tmp_path)
    answer = json.dumps({"format": {"duration": duration} if duration else {}})

    with pytest.raises(ValueError, match=r"video\.mp4.*no length"):
        queue_publish(
            channel_md,
            IDEA,
            now=NOW,
            runner=lambda argv: subprocess.CompletedProcess(argv, 0, answer, ""),
        )


def test_symlinked_video_is_refused(tmp_path, home):
    channel_md = make_ready(tmp_path)
    video = channel_md.parent / "videos" / IDEA / "video.mp4"
    video.unlink()
    (tmp_path / "elsewhere.mp4").write_bytes(b"other")
    video.symlink_to(tmp_path / "elsewhere.mp4")

    with pytest.raises(ValueError, match="link"):
        queue_publish(channel_md, IDEA, now=NOW)


def test_item_queued_before_videos_replaced_renders_says_queue_again(tmp_path, home):
    channel_md = make_ready(tmp_path)
    item_path = queue_publish(channel_md, IDEA, now=NOW)
    owner_decides(item_path, "approve", answer="y", now=NOW)
    text = item_path.read_text(encoding="utf-8")
    item_path.write_text(text.replace("  video: ", "  final: "), encoding="utf-8")

    with pytest.raises(ValueError, match="not approved|queue it again"):
        run_publish(channel_md, item_path, runner=yutu_ok, now=NOW)


def test_batch_shows_privacy_and_ai_disclosure(tmp_path, home):
    channel_md = make_ready(tmp_path)
    queue_publish(channel_md, IDEA, now=NOW)

    body = read_item(queue_batch(channel_md, week="2026-W49"))["body"]

    assert "private" in body and "AI disclosure: no" in body


def test_batch_route_is_closed_in_never_mode(tmp_path, home):
    channel_md = make_ready(tmp_path, publish="never")
    item_path = queue_publish(channel_md, IDEA, now=NOW)
    batch = owner_batch(channel_md)
    item = yaml.safe_load(item_path.read_text(encoding="utf-8"))
    item.update(status="approved", approved_by=str(batch))
    item_path.write_text(yaml.safe_dump(item), encoding="utf-8")

    with pytest.raises(ValueError, match="not approved"):
        run_publish(channel_md, item_path, runner=yutu_ok, now=NOW)


def test_legacy_publish_item_approved_now_says_queue_it_again(tmp_path, home):
    channel_md = make_ready(tmp_path, publish="never")
    item_path = queue_publish(channel_md, IDEA, now=NOW)
    text = item_path.read_text(encoding="utf-8")
    item_path.write_text(text.replace("  video: ", "  final: "), encoding="utf-8")
    owner_decides(item_path, "approve", answer="y", now=NOW)

    with pytest.raises(ValueError, match="reject it and queue it again"):
        run_publish(channel_md, item_path, runner=yutu_ok, now=NOW)


def test_item_approved_before_records_existed_says_queue_it_again(tmp_path, home):
    channel_md = make_ready(tmp_path, publish="never")
    item_path = queue_publish(channel_md, IDEA, now=NOW)
    decide(item_path, "approve", answer="y", confirmed_by="terminal", now=NOW)

    with pytest.raises(ValueError, match="queue it again"):
        run_publish(channel_md, item_path, runner=yutu_ok, now=NOW)


def test_a_social_channel_has_no_videos_to_publish(tmp_path, monkeypatch):
    import publish

    monkeypatch.setattr(publish, "load_channel_profile", lambda path: {"platform": "bluesky"})

    with pytest.raises(ValueError, match="bluesky channels have no videos"):
        publish.queue_publish(
            tmp_path / "channel.md", "idea", now=datetime(2026, 11, 28, tzinfo=UTC)
        )
