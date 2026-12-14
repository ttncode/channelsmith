"""Cases an independent review of the preflight and script gates found."""

import hashlib
import json
import time
import unicodedata
from datetime import UTC, datetime

import pytest
import yaml
from approval_queue import add_item, read_item, write_item
from overview import overview
from preflight import load_checks
from script_process import check_script, queue_script, record_review, spoken_lines
from test_many_channels import add_idea, channel, post, root  # noqa: F401
from test_preflight import (
    by_id,
    make_channel,
    make_video,
    pass_every_reviewer_check,
    run,
    write_layer,
)
from test_script_process import BRIEF, REVIEW, SCRIPT, write_video
from workspace import all_channels, rename_channel

NOW = datetime(2026, 12, 14, 9, tzinfo=UTC)
CHECK = {"id": "x", "who": "code", "severity": "blocker", "text": "t"}


@pytest.mark.parametrize(
    "layer",
    [
        {"check": []},
        {"checks": {"id": "x"}},
        {"checks": ["x"]},
        {"include": {"file": "f.json"}},
        {"checks": [{**CHECK, "who": "owner", "formats": ["shorts"]}]},
        {"checks": [{**CHECK, "rule": "banned_words", "value": "chữa khỏi"}]},
        {"checks": [{**CHECK, "rule": "banned_words"}]},
        {"checks": [{**CHECK, "rule": "banned_words", "value": [100]}]},
        {"checks": [{**CHECK, "rule": "shape", "value": ["tall"]}]},
    ],
)
def test_a_typo_in_a_layer_is_refused_never_skipped(tmp_path, layer):
    channel_md = make_channel(tmp_path)
    write_layer(channel_md.parent, **layer)

    with pytest.raises(ValueError, match=r"preflight\.yaml"):
        load_checks(channel_md.parent, "tiktok")


@pytest.mark.parametrize(("key", "ids"), [("stages", ["c8"]), ("skip", ["C8-9"]), ("owner", ["x"])])
def test_an_unknown_handbook_id_is_refused(tmp_path, key, ids):
    channel_md = make_channel(tmp_path)
    item = {"id": "C8-1", "severity": "blocker", "who": "Agent", "check": "c"}
    handbook = {"checklists": [{"id": "C8", "items": [item]}]}
    (channel_md.parent / "h.json").write_text(json.dumps(handbook), encoding="utf-8")
    write_layer(channel_md.parent, include=[{"file": "h.json", "stages": ["C8"], key: ids}])

    with pytest.raises(ValueError, match="has no"):
        load_checks(channel_md.parent, "tiktok")


def test_a_hand_written_answer_that_is_neither_pass_nor_fail_is_open(tmp_path):
    channel_md = make_channel(tmp_path)
    folder = make_video(channel_md)
    pass_every_reviewer_check(channel_md)
    assert run(channel_md)["ready"] is True
    path = folder / "preflight-answers.yaml"
    text = path.read_text(encoding="utf-8").replace("result: pass", "result: unsure")
    path.write_text(text, encoding="utf-8")

    assert run(channel_md)["ready"] is False


def test_banned_words_match_accents_typed_either_way(tmp_path):
    channel_md = make_channel(tmp_path)
    make_video(channel_md, caption=unicodedata.normalize("NFD", "Cách chữa khỏi lo âu"))
    write_layer(
        channel_md.parent, checks=[{**CHECK, "rule": "banned_words", "value": ["chữa khỏi"]}]
    )

    assert by_id(run(channel_md))["x"]["result"] == "fail"


@pytest.mark.parametrize("text", ["Todo sobre los árboles", "Cây [Link Park] cover"])
def test_ordinary_words_are_not_placeholders(tmp_path, text):
    channel_md = make_channel(tmp_path)
    make_video(channel_md, caption=text)

    assert by_id(run(channel_md))["no-placeholders"]["result"] == "pass"


def test_a_file_the_owner_posted_by_hand_is_known(tmp_path):
    channel_md = make_channel(tmp_path)
    make_video(channel_md)
    record = {"status": "published", "sha256": hashlib.sha256(b"video").hexdigest()}
    path = channel_md.parent / "published" / "older.yaml"
    path.write_text(yaml.safe_dump(record), encoding="utf-8")

    assert by_id(run(channel_md))["not-posted-before"]["detail"] == "same file as older"


def test_wrapped_and_bold_lines_are_spoken_too():
    text = "1. Trees share\n   and vaccines cause it.\n**2.** Bold one\n## Notes\nnot spoken\n"

    assert spoken_lines(text) == ["Trees share and vaccines cause it.", "Bold one"]


def test_the_card_shows_the_whole_script_the_approval_covers(tmp_path):
    folder = tmp_path / "youtube-acme"
    write_video(folder, "trees", SCRIPT + "Say this too, unnumbered.\n")
    record_review(folder, "trees", REVIEW, now=NOW)

    assert "Say this too, unnumbered." in read_item(queue_script(folder, "trees"))["body"]


def test_a_question_that_yaml_reads_as_a_mapping_is_explained(tmp_path):
    folder = tmp_path / "youtube-acme"
    write_video(folder, "trees", questions=[{"Doubt": "do trees talk?"}] * len(BRIEF["questions"]))

    assert any("put quotes" in text for text in check_script(folder, "trees")["problems"])


def test_rename_is_possible_after_a_batch_was_approved(root):  # noqa: F811
    youtube = channel(root, "youtube")
    item = add_item(youtube.parent, kind="decision", title="b", body="", payload={"items": []})
    write_item(item, {**read_item(item), "status": "approved"})

    assert rename_channel(root, "youtube-acme", "kênhnấuăn").is_file()
    assert overview(root, all_channels(root), now=NOW)["channels"][0]["brake"] is None
    assert rename_channel(root, "youtube-kênhnấuăn", "acme").is_file()


def test_rename_refuses_a_handle_the_brake_cannot_name(root):  # noqa: F811
    youtube = channel(root, "youtube")
    with pytest.raises(ValueError, match="not a channel id"):
        rename_channel(root, "youtube-acme", "a..b")
    assert youtube.is_file()


def test_an_unquoted_date_in_the_backlog_is_read(root):  # noqa: F811
    youtube = channel(root, "youtube")
    add_idea(youtube)
    backlog = youtube.parent / "ideas" / "backlog.yaml"
    text = backlog.read_text(encoding="utf-8").replace("'2026-12-20'", "2026-12-20")
    backlog.write_text(text, encoding="utf-8")

    assert overview(root, all_channels(root), now=NOW)["calendar"][0]["date"] == "2026-12-20"


def test_a_live_video_whose_idea_was_never_closed_is_not_overdue(root):  # noqa: F811
    from ideas import set_status

    tiktok = channel(root, "tiktok")
    add_idea(tiktok, target_date="2026-12-01")
    post(tiktok, NOW)
    set_status(tiktok.parent, "2026-12-20-trees", "approved")

    assert overview(root, all_channels(root), now=NOW)["channels"][0]["overdue_ideas"] == []


def test_the_overview_day_is_the_owners_day_not_utc(root, monkeypatch):  # noqa: F811
    tiktok = channel(root, "tiktok")
    add_idea(tiktok, target_date="2026-12-14")
    monkeypatch.setenv("TZ", "Asia/Ho_Chi_Minh")
    time.tzset()
    try:
        after_midnight = datetime(2026, 12, 14, 17, 30, tzinfo=UTC)
        result = overview(root, all_channels(root), now=after_midnight)
    finally:
        monkeypatch.undo()
        time.tzset()

    assert len(result["channels"][0]["overdue_ideas"]) == 1
    assert result["calendar"] == []
