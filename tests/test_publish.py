import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import pytest
import yaml
from approval_queue import decide, read_item
from publish import is_approved, queue_batch, queue_publish, run_publish
from published import record_owner_post
from workspace import add_brand, add_channel, init_workspace

NOW = datetime(2026, 11, 25, 9, tzinfo=UTC)
IDEA = "2026-12-01-trees"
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


def make_ready(
    tmp_path, *, platform="youtube", publish="after-batch", qc="pass", lint="pass", idea=IDEA
):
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
    (channel / "scripts" / idea).mkdir(parents=True)
    (channel / "scripts" / idea / "script.check.json").write_text(
        json.dumps({"status": lint}), encoding="utf-8"
    )
    render = channel / "renders" / idea
    render.mkdir(parents=True)
    (render / "qc-report.json").write_text(json.dumps({"status": qc}), encoding="utf-8")
    (render / "qc-report.md").write_text(
        "# QC\n\n## Overrides\n\n- none recorded\n", encoding="utf-8"
    )
    (render / "final.mp4").write_bytes(b"video")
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


@pytest.mark.parametrize(("lint", "qc", "gate"), [("fail", "pass", "lint"), ("pass", "fail", "QC")])
def test_gates_refuse(tmp_path, home, lint, qc, gate):
    with pytest.raises(ValueError, match=gate):
        queue_publish(make_ready(tmp_path, lint=lint, qc=qc), IDEA, now=NOW)


def test_qc_override_lets_it_through(tmp_path, home):
    channel_md = make_ready(tmp_path, qc="fail")
    report = channel_md.parent / "renders" / IDEA / "qc-report.md"
    report.write_text(
        "# QC\n\n## Overrides\n\n- 2026-11-25 owner: tail ok, it loops\n", encoding="utf-8"
    )

    assert queue_publish(channel_md, IDEA, now=NOW).is_file()


def test_queue_twice_refused(tmp_path, home):
    channel_md = make_ready(tmp_path)
    queue_publish(channel_md, IDEA, now=NOW)

    with pytest.raises(ValueError, match="already"):
        queue_publish(channel_md, IDEA, now=NOW)


def test_batch_approval_publishes_under_after_batch(tmp_path, home):
    channel_md = make_ready(tmp_path)
    item_path = queue_publish(channel_md, IDEA, now=NOW)
    batch = queue_batch(channel_md, week="2026-W49")
    decide(batch, "approve", answer="y", confirmed_by="terminal", now=NOW)

    result = run_publish(channel_md, item_path, runner=yutu_ok, now=NOW)

    assert result["status"] == "published"
    assert read_item(item_path)["status"] == "published"
    record = yaml.safe_load(
        (channel_md.parent / "published" / f"{IDEA}.yaml").read_text(encoding="utf-8")
    )
    assert record["video_id"] == "vid1"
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
    decide(
        queue_batch(channel_md, week="2026-W49"),
        "approve",
        answer="y",
        confirmed_by="terminal",
        now=NOW,
    )

    with pytest.raises(ValueError, match="not approved"):
        run_publish(channel_md, item_path, runner=yutu_ok, now=NOW)


def test_published_item_is_not_published_twice(tmp_path, home):
    channel_md = make_ready(tmp_path, publish="never")
    item_path = queue_publish(channel_md, IDEA, now=NOW)
    decide(item_path, "approve", answer="y", confirmed_by="terminal", now=NOW)
    run_publish(channel_md, item_path, runner=yutu_ok, now=NOW)

    with pytest.raises(ValueError, match="already published"):
        run_publish(channel_md, item_path, runner=yutu_ok, now=NOW)


def test_failed_upload_is_recorded(tmp_path, home):
    channel_md = make_ready(tmp_path, publish="never")
    item_path = queue_publish(channel_md, IDEA, now=NOW)
    decide(item_path, "approve", answer="y", confirmed_by="terminal", now=NOW)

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
    decide(item_path, "approve", answer="y", confirmed_by="terminal", now=NOW)

    def ffmpeg(argv):
        Path(argv[-1]).write_bytes(b"jpg")
        return subprocess.CompletedProcess(argv, 0, "", "")

    result = run_publish(channel_md, item_path, runner=ffmpeg, now=NOW)

    assert result["status"] == "packaged"
    assert (channel_md.parent / "queue" / f"tiktok-{IDEA}" / "checklist.md").is_file()
    record_owner_post(
        channel_md.parent, IDEA, url="https://tiktok.com/@acme/video/9", video_id="9", now=NOW
    )
    record = yaml.safe_load(
        (channel_md.parent / "published" / f"{IDEA}.yaml").read_text(encoding="utf-8")
    )
    assert record["status"] == "published"
    assert record["go_live_at"] == "2026-11-25T09:00:00Z"


def test_owner_post_for_unknown_idea(tmp_path):
    with pytest.raises(LookupError, match="nope"):
        record_owner_post(tmp_path, "nope", url="u", video_id="1", now=NOW)


def test_is_approved_rules():
    batch = {"status": "approved", "confirmed_by": "terminal", "payload": {"items": ["/q/a.yaml"]}}
    pending = {"status": "pending", "path": "/q/a.yaml"}
    approved = {**pending, "status": "approved", "confirmed_by": "terminal"}

    assert is_approved(pending, mode="after-batch", batches=[batch]) is True
    assert is_approved(pending, mode="never", batches=[batch]) is False
    assert is_approved(approved, mode="never", batches=[]) is True


def test_approval_not_typed_in_the_terminal_does_not_count():
    batch = {"status": "approved", "confirmed_by": "chat", "payload": {"items": ["/q/a.yaml"]}}
    pending = {"status": "pending", "path": "/q/a.yaml"}

    assert is_approved(pending, mode="after-batch", batches=[batch]) is False
    assert is_approved({**pending, "status": "approved"}, mode="never", batches=[]) is False


def approve(item_path):
    decide(item_path, "approve", answer="y", confirmed_by="terminal", now=NOW)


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
    package = channel_md.parent / "renders" / IDEA / "package.yaml"
    package.write_text(yaml.safe_dump({**YOUTUBE_PACKAGE, **change}), encoding="utf-8")
    item_path = queue_publish(channel_md, IDEA, now=NOW)
    approve(item_path)

    run_publish(channel_md, item_path, runner=yutu_ok, now=NOW)

    assert published_record(channel_md)["go_live_at"] == go_live


def test_publish_at_passed_by_run_time_is_refused(tmp_path, home):
    channel_md = make_ready(tmp_path, publish="never")
    package = channel_md.parent / "renders" / IDEA / "package.yaml"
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
    (channel_md.parent / "renders" / IDEA / "final.mp4").write_bytes(b"another video")

    with pytest.raises(ValueError, match="changed since"):
        run_publish(channel_md, item_path, runner=yutu_ok, now=NOW)


def test_item_being_published_elsewhere_is_refused(tmp_path, home):
    channel_md = make_ready(tmp_path, publish="never")
    item_path = queue_publish(channel_md, IDEA, now=NOW)
    approve(item_path)
    (channel_md.parent / "renders" / IDEA / ".publishing").write_text("", encoding="utf-8")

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


def test_section_after_overrides_is_not_an_override(tmp_path, home):
    channel_md = make_ready(tmp_path, qc="fail")
    report = channel_md.parent / "renders" / IDEA / "qc-report.md"
    report.write_text(
        "# QC\n\n## Overrides\n\n- none recorded\n\n## Notes\n\nfine\n", encoding="utf-8"
    )

    with pytest.raises(ValueError, match="QC"):
        queue_publish(channel_md, IDEA, now=NOW)


def test_approval_body_shows_what_goes_public(tmp_path, home):
    channel_md = make_ready(tmp_path)

    body = read_item(queue_publish(channel_md, IDEA, now=NOW))["body"]

    for text in ("privacy: private", "AI disclosure: no", "QC: pass", "review.md"):
        assert text in body


def test_batch_lists_qc_for_each_item(tmp_path, home):
    channel_md = make_ready(tmp_path)
    queue_publish(channel_md, IDEA, now=NOW)

    assert "QC: pass" in read_item(queue_batch(channel_md, week="2026-W49"))["body"]


def test_inbox_mode_end_to_end(tmp_path, home):
    from test_tiktok_publish import FakeTikTok, write_credentials

    channel_md = make_ready(tmp_path, platform="tiktok", publish="never")
    text = channel_md.read_text(encoding="utf-8").replace(
        "credentials:", "publish:\n  tiktok_mode: inbox\ncredentials:"
    )
    channel_md.write_text(text, encoding="utf-8")
    credentials = tmp_path / "home" / ".config" / "showrunner" / "tiktok-acme"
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
    record_owner_post(channel_md.parent, IDEA, url="u", video_id="9", now=NOW)

    assert read_item(item_path)["status"] == "published"


def test_owner_post_refused_for_youtube(tmp_path, home):
    channel_md = make_ready(tmp_path, publish="never")
    item_path = queue_publish(channel_md, IDEA, now=NOW)
    approve(item_path)
    run_publish(channel_md, item_path, runner=yutu_ok, now=NOW)

    with pytest.raises(ValueError, match="packaged or inboxed"):
        record_owner_post(channel_md.parent, IDEA, url="u", video_id="9", now=NOW)


def test_braked_channel_publishes_nothing(tmp_path, home):
    from brake import set_brake
    from workspace import find_workspace

    channel_md = make_ready(tmp_path, publish="never")
    item_path = queue_publish(channel_md, IDEA, now=NOW)
    approve(item_path)
    set_brake(find_workspace(channel_md), "youtube-acme", "token error", now=NOW)

    with pytest.raises(ValueError, match="brake"):
        run_publish(channel_md, item_path, runner=yutu_ok, now=NOW)
