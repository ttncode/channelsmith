from datetime import UTC, datetime

import pytest
import yaml
from approval_queue import (
    add_item,
    approved_payload,
    decide,
    edit_item,
    list_pending,
    own_item,
    payload_digest,
    read_item,
)

NOW = datetime(2026, 11, 25, 9, tzinfo=UTC)


def test_add_list_decide(tmp_path):
    path = add_item(tmp_path, kind="decision", title="Pick the niche", body="Shortlist…")

    assert path == tmp_path / "queue" / "decision-pick-the-niche.yaml"
    assert [item["title"] for item in list_pending([tmp_path])] == ["Pick the niche"]

    decided = decide(path, "approve", answer="y", confirmed_by="terminal", now=NOW)

    assert decided["status"] == "approved"
    assert yaml.safe_load(path.read_text(encoding="utf-8"))["decided_at"] == "2026-11-25T09:00:00Z"
    assert list_pending([tmp_path]) == []


def test_same_title_gets_unique_file(tmp_path):
    first = add_item(tmp_path, kind="decision", title="Pick", body="a")
    second = add_item(tmp_path, kind="decision", title="Pick", body="b")

    assert first != second


def test_choice_stored(tmp_path):
    path = add_item(tmp_path, kind="decision", title="Niche", body="", options=["a", "b", "c"])

    assert (
        decide(path, "approve", choice=2, answer="y", confirmed_by="terminal", now=NOW)["choice"]
        == 2
    )


def test_choice_outside_options_rejected(tmp_path):
    path = add_item(tmp_path, kind="decision", title="Niche", body="", options=["a", "b"])

    with pytest.raises(ValueError, match="choice"):
        decide(path, "approve", choice=3, answer="y", confirmed_by="terminal", now=NOW)


def test_unknown_verdict_rejected(tmp_path):
    path = add_item(tmp_path, kind="decision", title="Niche", body="")

    with pytest.raises(ValueError, match="verdict"):
        decide(path, "maybe", answer="y", confirmed_by="terminal", now=NOW)


def test_unknown_kind_rejected(tmp_path):
    with pytest.raises(ValueError, match="kind"):
        add_item(tmp_path, kind="poll", title="x", body="")


def test_decided_item_cannot_be_decided_again(tmp_path):
    path = add_item(tmp_path, kind="decision", title="Niche", body="")
    decide(path, "reject", answer="y", confirmed_by="terminal", now=NOW)

    with pytest.raises(ValueError, match="already"):
        decide(path, "approve", answer="y", confirmed_by="terminal", now=NOW)

    assert yaml.safe_load(path.read_text(encoding="utf-8"))["status"] == "rejected"


def test_list_pending_across_channels(tmp_path):
    add_item(tmp_path / "a", kind="decision", title="One", body="")
    add_item(tmp_path / "b", kind="reply", title="Two", body="")

    assert len(list_pending([tmp_path / "a", tmp_path / "b"])) == 2


def test_approve_with_options_needs_a_choice(tmp_path):
    path = add_item(tmp_path, kind="decision", title="Niche", body="", options=["a", "b"])

    with pytest.raises(ValueError, match="choice"):
        decide(path, "approve", answer="y", confirmed_by="terminal", now=NOW)


def test_reject_with_options_needs_no_choice(tmp_path):
    path = add_item(tmp_path, kind="decision", title="Niche", body="", options=["a", "b"])

    assert (
        decide(path, "reject", answer="y", confirmed_by="terminal", now=NOW)["status"] == "rejected"
    )


def test_origin_recorded(tmp_path):
    path = add_item(tmp_path, kind="decision", title="Niche", body="", origin="channel-launch:P0")

    assert list_pending([tmp_path])[0]["origin"] == "channel-launch:P0"
    assert path.exists()


def test_edit_body_of_pending_item(tmp_path):
    path = add_item(tmp_path, kind="reply", title="Reply", body="draft")

    edit_item(path, body="owner's words")

    assert yaml.safe_load(path.read_text(encoding="utf-8"))["body"] == "owner's words"


def test_edit_decided_item_refused(tmp_path):
    path = add_item(tmp_path, kind="reply", title="Reply", body="draft")
    decide(path, "approve", answer="y", confirmed_by="terminal", now=NOW)

    with pytest.raises(ValueError, match="already"):
        edit_item(path, body="late")


def test_decide_outside_a_queue_dir_refused(tmp_path):
    stray = tmp_path / "notes.yaml"
    stray.write_text("status: pending\n", encoding="utf-8")

    with pytest.raises(ValueError, match="queue"):
        decide(stray, "approve", answer="y", confirmed_by="terminal", now=NOW)


def test_malformed_item_named(tmp_path):
    path = add_item(tmp_path, kind="reply", title="Reply", body="")
    path.write_text("- not\n- a mapping\n", encoding="utf-8")

    with pytest.raises(ValueError, match="mapping"):
        list_pending([tmp_path])


def test_decision_records_the_owners_answer(tmp_path):
    path = add_item(tmp_path, kind="decision", title="Niche", body="")

    assert (
        decide(path, "approve", answer=" yes, go ", confirmed_by="terminal", now=NOW)["answer"]
        == "yes, go"
    )


def test_decision_without_answer_refused(tmp_path):
    path = add_item(tmp_path, kind="decision", title="Niche", body="")

    with pytest.raises(ValueError, match="answer"):
        decide(path, "approve", answer="  ", confirmed_by="terminal", now=NOW)


def test_payload_and_outcome(tmp_path):
    from approval_queue import items, set_outcome

    path = add_item(tmp_path, kind="publish", title="Trees", body="", payload={"idea_id": "x"})
    decide(path, "approve", answer="y", confirmed_by="terminal", now=NOW)

    item = set_outcome(path, "published", details={"video_id": "abc"}, now=NOW)

    assert item["status"] == "published"
    assert item["outcome"] == {"video_id": "abc", "at": "2026-11-25T09:00:00Z"}
    assert [i["payload"] for i in items(tmp_path, kind="publish", status="published")] == [
        {"idea_id": "x"}
    ]


def test_outcome_needs_an_approved_item(tmp_path):
    from approval_queue import set_outcome

    path = add_item(tmp_path, kind="publish", title="Trees", body="")

    with pytest.raises(ValueError, match="approved"):
        set_outcome(path, "published", details={}, now=NOW)


def test_unknown_outcome_refused(tmp_path):
    from approval_queue import set_outcome

    path = add_item(tmp_path, kind="publish", title="Trees", body="")
    decide(path, "approve", answer="y", confirmed_by="terminal", now=NOW)

    with pytest.raises(ValueError, match="outcome"):
        set_outcome(path, "viral", details={}, now=NOW)


def test_decision_records_a_digest_of_the_payload_it_covered(tmp_path):
    with_payload = add_item(tmp_path, kind="publish", title="P", body="", payload={"idea_id": "x"})
    without = add_item(tmp_path, kind="decision", title="D", body="b")

    approved = decide(with_payload, "approve", answer="y", confirmed_by="terminal", now=NOW)
    plain = decide(without, "approve", answer="y", confirmed_by="terminal", now=NOW)

    assert approved["payload_sha256"] == payload_digest({"idea_id": "x"})
    assert approved["payload_sha256"] != payload_digest({"idea_id": "y"})
    assert plain["payload_sha256"] is None


def test_own_item_must_sit_in_the_channels_queue(tmp_path):
    channel = tmp_path / "channel"
    path = add_item(channel, kind="decision", title="D", body="b")

    own_item(channel, path)
    with pytest.raises(ValueError, match="not in this channel's queue"):
        own_item(tmp_path / "other", path)
    with pytest.raises(ValueError, match="not in this channel's queue"):
        own_item(channel, tmp_path / "draft.yaml")


def test_approved_payload_is_the_one_decided_on(tmp_path):
    path = add_item(tmp_path, kind="publish", title="P", body="", payload={"idea_id": "x"})
    decide(path, "approve", answer="y", confirmed_by="terminal", now=NOW)
    item = read_item(path)

    assert approved_payload(item, path) == {"idea_id": "x"}
    with pytest.raises(ValueError, match="changed after"):
        approved_payload({**item, "payload": {"idea_id": "y"}}, path)
