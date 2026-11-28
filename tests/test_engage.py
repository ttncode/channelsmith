import io
from datetime import UTC, datetime
from pathlib import Path

import pytest
import yaml
from approval_queue import decide, read_item
from channel_profile import credentials_dir, load_channel_profile
from engage import (
    AUTO_FAQ,
    apply_moderation,
    has_consent,
    moderate_approved,
    post_approved,
    post_replies,
    queue_faq,
    queue_moderation,
    queue_replies,
    record_consent,
)
from terminal_approval import owner_decides
from workspace import add_brand, add_channel, init_workspace

from providers import ProviderError

NOW = datetime(2026, 11, 25, 9, tzinfo=UTC)
ANSWER = "Some bristlecone pines are over 4,800 years old."


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))


def make_channel(tmp_path, *, platform="youtube", faq_auto=False):
    root = tmp_path / "channels"
    init_workspace(root)
    add_brand(root, "acme")
    channel_md = add_channel(
        root, "acme", platform=platform, handle="@acme", language="en", presentation="faceless"
    )
    if faq_auto:
        text = channel_md.read_text(encoding="utf-8")
        channel_md.write_text(
            text.replace("credentials:", "auto_approve:\n  replies: [faq]\ncredentials:"),
            encoding="utf-8",
        )
    return channel_md


def credentials(channel_md):
    folder = credentials_dir(load_channel_profile(channel_md)["credentials"], channel_md.parent)
    folder.mkdir(parents=True, exist_ok=True)
    return folder


class Owner(io.StringIO):
    def __init__(self, *lines):
        super().__init__()
        self.answers = list(lines)

    def readline(self, *args):
        return self.answers.pop(0) + "\n" if self.answers else ""


def approve(path):
    owner_decides(path, "approve", answer="y", now=NOW)


def draft(comment_id, text, category="question", **extra):
    return {
        "comment_id": comment_id,
        "video_id": "vid00000001",
        "quote": "How old are pines?",
        "text": text,
        "category": category,
        **extra,
    }


class FakeComments:
    def __init__(self, fail_after=None):
        self.posted, self.moderated, self.fail_after = [], [], fail_after

    def reply(self, parent_id, text, *, quote):
        if self.fail_after is not None and len(self.posted) >= self.fail_after:
            from providers import ProviderError

            raise ProviderError("quotaExceeded")
        self.posted.append((parent_id, text))
        return f"r-{parent_id}"

    def moderate(self, comment_ids, status):
        self.moderated.append((tuple(comment_ids), status))


def queue_with_comments(channel_md, drafts):
    """Queue drafts against a fetched-comments file holding exactly their comments."""
    import json

    path = channel_md.parent / "comments" / "2026-11-25.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    known = json.loads(path.read_text(encoding="utf-8"))["comments"] if path.is_file() else []
    ids = {row["comment_id"] for row in known}
    known += [
        {
            "comment_id": d["comment_id"],
            "video_id": d["video_id"],
            "text": d["quote"],
            "category": d["category"],
            "action": "reply",
            "faq": d.get("faq", "How old are pines?"),
        }
        for d in drafts
        if d["comment_id"] not in ids
    ]
    path.write_text(json.dumps({"comments": known}), encoding="utf-8")
    return queue_replies(channel_md, drafts, comments=path, now=NOW)


def owner_approved_faq(channel_md):
    approve(queue_faq(channel_md, question="How old are pines?", answer=ANSWER, now=NOW))


def test_batch_is_queued_pending_with_what_the_owner_needs(tmp_path, home):
    channel_md = make_channel(tmp_path)

    result = queue_with_comments(
        channel_md,
        [draft("c1", "Pines can live for thousands of years, the record is in California.")],
    )

    item = read_item(result["pending"])
    assert result["auto"] is None
    assert item["kind"] == "reply" and item["status"] == "pending"
    assert "How old are pines?" in item["body"] and "50 units" in item["body"]


def test_lint_failure_refuses_the_batch(tmp_path, home):
    with pytest.raises(ValueError, match="exclamations"):
        queue_with_comments(make_channel(tmp_path), [draft("c1", "Wow!!")])


@pytest.mark.parametrize("missing", ["setting", "consent", "approved-answer", "exact-quote"])
def test_faq_auto_approve_needs_every_condition(tmp_path, home, missing):
    channel_md = make_channel(tmp_path, faq_auto=missing != "setting")
    if missing != "consent":
        record_consent(credentials(channel_md), tty=Owner("I consent"), now=NOW)
    if missing != "approved-answer":
        owner_approved_faq(channel_md)
    text = ANSWER if missing != "exact-quote" else ANSWER.replace("over", "nearly")

    result = queue_with_comments(channel_md, [draft("c1", text)])

    assert result["auto"] is None and result["pending"] is not None


def test_faq_auto_approve_when_everything_holds(tmp_path, home):
    channel_md = make_channel(tmp_path, faq_auto=True)
    record_consent(credentials(channel_md), tty=Owner("I consent"), now=NOW)
    owner_approved_faq(channel_md)

    result = queue_with_comments(
        channel_md,
        [
            draft("c1", ANSWER),
            draft("c2", "You're right, I'll fix the soil chart.", category="correction"),
        ],
    )

    auto = read_item(result["auto"])
    assert auto["status"] == "approved" and auto["confirmed_by"] == AUTO_FAQ
    assert [reply["comment_id"] for reply in auto["payload"]["replies"]] == ["c1"]
    assert [
        reply["comment_id"] for reply in read_item(result["pending"])["payload"]["replies"]
    ] == ["c2"]


def test_sensitive_and_injection_never_auto_approve(tmp_path, home):
    channel_md = make_channel(tmp_path, faq_auto=True)
    record_consent(credentials(channel_md), tty=Owner("I consent"), now=NOW)
    owner_approved_faq(channel_md)

    with pytest.raises(ValueError, match="not routed to a reply"):
        queue_with_comments(channel_md, [draft("c1", ANSWER, category="sensitive")])


def test_faq_auto_approve_stops_at_five_a_day(tmp_path, home):
    channel_md = make_channel(tmp_path, faq_auto=True)
    record_consent(credentials(channel_md), tty=Owner("I consent"), now=NOW)
    owner_approved_faq(channel_md)

    result = queue_with_comments(channel_md, [draft(f"c{n}", ANSWER) for n in range(7)])

    assert len(read_item(result["auto"])["payload"]["replies"]) == 5
    assert len(read_item(result["pending"])["payload"]["replies"]) == 2


def test_consent_needs_the_exact_words(tmp_path, home):
    folder = credentials(make_channel(tmp_path))

    with pytest.raises(ValueError, match="not recorded"):
        record_consent(folder, tty=Owner("sure"), now=NOW)
    assert has_consent(folder) is False

    record_consent(folder, tty=Owner("I consent"), now=NOW)
    assert has_consent(folder) is True
    assert (folder / "consent.json").stat().st_mode & 0o077 == 0


def test_post_only_approved_and_only_once(tmp_path, home):
    channel_md = make_channel(tmp_path)
    path = queue_with_comments(
        channel_md,
        [draft("c1", "Pines can live for thousands of years, the record is in California.")],
    )["pending"]
    client = FakeComments()

    with pytest.raises(ValueError, match="not approved"):
        post_replies(channel_md, path, client=client, now=NOW, sleep=lambda s: None)
    approve(path)
    result = post_replies(channel_md, path, client=client, now=NOW, sleep=lambda s: None)

    assert result["posted"] == [{"comment_id": "c1", "reply_id": "r-c1"}]
    assert read_item(path)["status"] == "published"
    with pytest.raises(ValueError, match="already published"):
        post_replies(channel_md, path, client=client, now=NOW, sleep=lambda s: None)
    assert len(client.posted) == 1


def test_replies_are_spaced_and_a_failure_keeps_what_was_posted(tmp_path, home):
    channel_md = make_channel(tmp_path)
    drafts = [
        draft("c1", "Pines can live for thousands of years."),
        draft("c2", "Your soil point is fair, I'll redo that chart.", category="correction"),
    ]
    path = queue_with_comments(channel_md, drafts)["pending"]
    approve(path)
    pauses = []

    with pytest.raises(Exception, match="quotaExceeded"):
        post_replies(
            channel_md, path, client=FakeComments(fail_after=1), now=NOW, sleep=pauses.append
        )

    item = read_item(path)
    assert item["status"] == "failed"
    assert item["outcome"]["posted"] == [{"comment_id": "c1", "reply_id": "r-c1"}]
    assert pauses == [20]


def test_tiktok_batch_becomes_a_paste_sheet(tmp_path, home):
    channel_md = make_channel(tmp_path, platform="tiktok")
    path = queue_with_comments(channel_md, [draft("c1", "Pines can live for thousands of years.")])[
        "pending"
    ]
    approve(path)

    result = post_replies(channel_md, path, client=None, now=NOW, sleep=lambda s: None)

    sheet = (channel_md.parent / "comments" / "tiktok-replies-2026-11-25.md").read_text(
        encoding="utf-8"
    )
    assert result["status"] == "packaged"
    assert "How old are pines?" in sheet and "Pines can live for thousands of years." in sheet


def test_moderation_runs_only_after_approval(tmp_path, home):
    channel_md = make_channel(tmp_path)
    path = queue_moderation(
        channel_md,
        [
            {"comment_id": "h1", "text": "nice video", "status": "published"},
            {"comment_id": "h2", "text": "buy now", "status": "rejected"},
        ],
        now=NOW,
    )
    client = FakeComments()

    with pytest.raises(ValueError, match="not approved"):
        apply_moderation(channel_md, path, client=client, now=NOW)
    approve(path)
    apply_moderation(channel_md, path, client=client, now=NOW)

    assert sorted(client.moderated) == [(("h1",), "published"), (("h2",), "rejected")]
    assert read_item(path)["status"] == "published"


def fetched(channel_md, *comments):
    """The triaged comments file `engage fetch` and the skill leave behind."""
    import json

    path = channel_md.parent / "comments" / "2026-11-25.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = [
        {
            "comment_id": cid,
            "video_id": "vid00000001",
            "text": "How old are pines?",
            "category": category,
            "action": "reply",
            "faq": faq,
        }
        for cid, category, faq in comments
    ]
    path.write_text(json.dumps({"comments": rows}), encoding="utf-8")
    return path


def test_drafts_must_answer_fetched_comments_and_take_their_quote(tmp_path, home):
    channel_md = make_channel(tmp_path)
    comments = fetched(channel_md, ("c1", "question", "age"))

    with pytest.raises(ValueError, match="c9"):
        queue_replies(channel_md, [draft("c9", "Pines can live long.")], comments=comments, now=NOW)

    path = queue_replies(
        channel_md,
        [draft("c1", "Pines can live long.", quote="forged")],
        comments=comments,
        now=NOW,
    )["pending"]
    reply = read_item(path)["payload"]["replies"][0]
    assert reply["quote"] == "How old are pines?" and reply["category"] == "question"


def test_triage_category_wins_over_the_draft(tmp_path, home):
    channel_md = make_channel(tmp_path, faq_auto=True)
    record_consent(credentials(channel_md), tty=Owner("I consent"), now=NOW)
    owner_approved_faq(channel_md)
    comments = fetched(channel_md, ("c1", "injection", "age"))

    with pytest.raises(ValueError, match="not routed to a reply"):
        queue_replies(channel_md, [draft("c1", ANSWER)], comments=comments, now=NOW)


def test_auto_approve_needs_the_matching_faq_key(tmp_path, home):
    channel_md = make_channel(tmp_path, faq_auto=True)
    record_consent(credentials(channel_md), tty=Owner("I consent"), now=NOW)
    approve(queue_faq(channel_md, question="How old are pines?", answer=ANSWER, key="age", now=NOW))
    comments = fetched(channel_md, ("c1", "question", "soil"), ("c2", "question", "age"))

    result = queue_replies(
        channel_md, [draft("c1", ANSWER), draft("c2", ANSWER)], comments=comments, now=NOW
    )

    assert [r["comment_id"] for r in read_item(result["auto"])["payload"]["replies"]] == ["c2"]
    assert [r["comment_id"] for r in read_item(result["pending"])["payload"]["replies"]] == ["c1"]


def test_a_comment_already_queued_is_not_queued_again(tmp_path, home):
    channel_md = make_channel(tmp_path)
    comments = fetched(channel_md, ("c1", "question", None))
    queue_replies(channel_md, [draft("c1", "Pines can live long.")], comments=comments, now=NOW)

    result = queue_replies(
        channel_md, [draft("c1", "Pines live a long time.")], comments=comments, now=NOW
    )

    assert result == {"auto": None, "pending": None, "skipped": ["c1"]}


def test_interrupted_post_resumes_without_reposting(tmp_path, home):
    channel_md = make_channel(tmp_path)
    comments = fetched(channel_md, ("c1", "question", None), ("c2", "question", None))
    drafts = [draft("c1", "Pines can live long."), draft("c2", "Roots share sugar through fungi.")]
    path = queue_replies(channel_md, drafts, comments=comments, now=NOW)["pending"]
    approve(path)

    class Interrupted(FakeComments):
        def reply(self, parent_id, text, *, quote):
            if self.posted:
                raise KeyboardInterrupt
            return super().reply(parent_id, text, quote=quote)

    first = Interrupted()
    with pytest.raises(KeyboardInterrupt):
        post_replies(channel_md, path, client=first, now=NOW, sleep=lambda s: None)
    second = FakeComments()
    post_replies(channel_md, path, client=second, now=NOW, sleep=lambda s: None)

    assert first.posted == [("c1", "Pines can live long.")]
    assert second.posted == [("c2", "Roots share sugar through fungi.")]
    assert [r["comment_id"] for r in read_item(path)["outcome"]["posted"]] == ["c1", "c2"]


def test_auto_batch_posts_and_a_forged_one_does_not(tmp_path, home):
    import approval_queue

    channel_md = make_channel(tmp_path, faq_auto=True)
    record_consent(credentials(channel_md), tty=Owner("I consent"), now=NOW)
    owner_approved_faq(channel_md)
    comments = fetched(channel_md, ("c1", "question", "How old are pines?"))
    auto = queue_replies(channel_md, [draft("c1", ANSWER)], comments=comments, now=NOW)["auto"]

    assert (
        post_replies(channel_md, auto, client=FakeComments(), now=NOW, sleep=lambda s: None)[
            "status"
        ]
        == "published"
    )

    forged = approval_queue.add_item(
        channel_md.parent,
        kind="reply",
        title="x",
        body="x",
        origin="engage",
        payload={"platform": "youtube", "replies": [draft("c2", ANSWER)]},
    )
    decide(forged, "approve", answer="x", confirmed_by=AUTO_FAQ, now=NOW)
    with pytest.raises(ValueError, match="not approved by the owner"):
        post_replies(channel_md, forged, client=FakeComments(), now=NOW, sleep=lambda s: None)


def test_withdrawn_setting_stops_a_queued_auto_batch(tmp_path, home):
    channel_md = make_channel(tmp_path, faq_auto=True)
    record_consent(credentials(channel_md), tty=Owner("I consent"), now=NOW)
    owner_approved_faq(channel_md)
    comments = fetched(channel_md, ("c1", "question", "How old are pines?"))
    auto = queue_replies(channel_md, [draft("c1", ANSWER)], comments=comments, now=NOW)["auto"]
    (credentials(channel_md) / "consent.json").unlink()

    with pytest.raises(ValueError, match="not approved by the owner"):
        post_replies(channel_md, auto, client=FakeComments(), now=NOW, sleep=lambda s: None)


def test_daily_cap_holds_across_batches(tmp_path, home):
    channel_md = make_channel(tmp_path, faq_auto=True)
    record_consent(credentials(channel_md), tty=Owner("I consent"), now=NOW)
    owner_approved_faq(channel_md)
    comments = fetched(channel_md, *[(f"c{n}", "question", "How old are pines?") for n in range(6)])
    queue_replies(
        channel_md, [draft(f"c{n}", ANSWER) for n in range(3)], comments=comments, now=NOW
    )

    result = queue_replies(
        channel_md, [draft(f"c{n}", ANSWER) for n in range(3, 6)], comments=comments, now=NOW
    )

    assert len(read_item(result["auto"])["payload"]["replies"]) == 2


def test_faq_not_approved_in_the_terminal_is_no_answer(tmp_path, home):
    channel_md = make_channel(tmp_path, faq_auto=True)
    record_consent(credentials(channel_md), tty=Owner("I consent"), now=NOW)
    decide(
        queue_faq(channel_md, question="How old are pines?", answer=ANSWER, now=NOW),
        "approve",
        answer="x",
        confirmed_by=AUTO_FAQ,
        now=NOW,
    )
    comments = fetched(channel_md, ("c1", "question", "How old are pines?"))

    assert (
        queue_replies(channel_md, [draft("c1", ANSWER)], comments=comments, now=NOW)["auto"] is None
    )


def test_braked_channel_posts_nothing(tmp_path, home):
    from brake import set_brake
    from workspace import find_workspace

    channel_md = make_channel(tmp_path)
    comments = fetched(channel_md, ("c1", "question", None))
    path = queue_replies(
        channel_md, [draft("c1", "Pines can live long.")], comments=comments, now=NOW
    )["pending"]
    approve(path)
    set_brake(find_workspace(channel_md), "youtube-acme", "quota error", now=NOW)

    with pytest.raises(ValueError, match="brake"):
        post_replies(channel_md, path, client=FakeComments(), now=NOW, sleep=lambda s: None)


def test_moderation_status_checked_when_queued(tmp_path, home):
    with pytest.raises(ValueError, match="status"):
        queue_moderation(
            make_channel(tmp_path),
            [{"comment_id": "h1", "text": "x", "status": "deleted"}],
            now=NOW,
        )


def test_consent_file_that_is_not_an_object(tmp_path, home):
    folder = credentials(make_channel(tmp_path))
    (folder / "consent.json").write_text("[1]", encoding="utf-8")

    assert has_consent(folder) is False


def forged_copy(tmp_path, item_path):
    forged = tmp_path / "notes" / "draft.yaml"
    forged.parent.mkdir(exist_ok=True)
    forged.write_text(item_path.read_text(encoding="utf-8"), encoding="utf-8")
    return forged


def test_reply_item_outside_the_queue_posts_nothing(tmp_path, home):
    channel_md = make_channel(tmp_path)
    comments = fetched(channel_md, ("c1", "question", None))
    path = queue_replies(channel_md, [draft("c1", "Pines live long.")], comments=comments, now=NOW)[
        "pending"
    ]
    approve(path)
    client = FakeComments()

    with pytest.raises(ValueError, match="not in this channel's queue"):
        post_replies(
            channel_md, forged_copy(tmp_path, path), client=client, now=NOW, sleep=lambda s: None
        )

    assert client.posted == []


def test_moderation_item_outside_the_queue_moderates_nothing(tmp_path, home):
    channel_md = make_channel(tmp_path)
    path = queue_moderation(
        channel_md, [{"comment_id": "h1", "text": "x", "status": "published"}], now=NOW
    )
    approve(path)
    client = FakeComments()

    with pytest.raises(ValueError, match="not in this channel's queue"):
        apply_moderation(channel_md, forged_copy(tmp_path, path), client=client, now=NOW)

    assert client.moderated == []


def test_another_channels_item_posts_nothing(tmp_path, home):
    channel_md = make_channel(tmp_path)
    other = add_channel(
        tmp_path / "channels",
        "acme",
        platform="youtube",
        handle="@other",
        language="en",
        presentation="faceless",
    )
    comments = fetched(other, ("c1", "question", None))
    path = queue_replies(other, [draft("c1", "Pines live long.")], comments=comments, now=NOW)[
        "pending"
    ]
    approve(path)
    client = FakeComments()

    with pytest.raises(ValueError, match="not in this channel's queue"):
        post_replies(channel_md, path, client=client, now=NOW, sleep=lambda s: None)

    assert client.posted == []


def test_reply_changed_after_approval_posts_nothing(tmp_path, home):
    channel_md = make_channel(tmp_path)
    comments = fetched(channel_md, ("c1", "question", None))
    path = queue_replies(channel_md, [draft("c1", "Pines live long.")], comments=comments, now=NOW)[
        "pending"
    ]
    approve(path)
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace("Pines live long.", "Buy at spam.example"), encoding="utf-8")
    client = FakeComments()

    with pytest.raises(ValueError, match="changed after"):
        post_replies(channel_md, path, client=client, now=NOW, sleep=lambda s: None)

    assert client.posted == []


def test_moderation_changed_after_approval_moderates_nothing(tmp_path, home):
    channel_md = make_channel(tmp_path)
    path = queue_moderation(
        channel_md, [{"comment_id": "h1", "text": "x", "status": "rejected"}], now=NOW
    )
    approve(path)
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace("status: rejected", "status: published"), encoding="utf-8")
    client = FakeComments()

    with pytest.raises(ValueError, match="changed after"):
        apply_moderation(channel_md, path, client=client, now=NOW)

    assert client.moderated == []


def test_item_decided_before_hashes_existed_must_be_queued_again(tmp_path, home):
    channel_md = make_channel(tmp_path)
    comments = fetched(channel_md, ("c1", "question", None))
    path = queue_replies(channel_md, [draft("c1", "Pines live long.")], comments=comments, now=NOW)[
        "pending"
    ]
    approve(path)
    item = read_item(path)
    del item["payload_sha256"]
    path.write_text(yaml.safe_dump(item), encoding="utf-8")

    with pytest.raises(ValueError, match="queue it again"):
        post_replies(channel_md, path, client=FakeComments(), now=NOW, sleep=lambda s: None)


def test_post_while_another_run_holds_the_batch_is_refused(tmp_path, home):
    channel_md = make_channel(tmp_path)
    comments = fetched(channel_md, ("c1", "question", None))
    path = queue_replies(channel_md, [draft("c1", "Pines live long.")], comments=comments, now=NOW)[
        "pending"
    ]
    approve(path)
    path.with_suffix(".posting").touch()
    client = FakeComments()

    with pytest.raises(ValueError, match="already being posted"):
        post_replies(channel_md, path, client=client, now=NOW, sleep=lambda s: None)

    assert client.posted == []
    assert read_item(path)["status"] == "approved"


def test_second_post_started_during_the_first_posts_nothing(tmp_path, home):
    channel_md = make_channel(tmp_path)
    comments = fetched(channel_md, ("c1", "question", None))
    path = queue_replies(channel_md, [draft("c1", "Pines live long.")], comments=comments, now=NOW)[
        "pending"
    ]
    approve(path)

    class Raced(FakeComments):
        def reply(self, parent_id, text, *, quote):
            with pytest.raises(ValueError, match="already being posted"):
                post_replies(channel_md, path, client=self, now=NOW, sleep=lambda s: None)
            return super().reply(parent_id, text, quote=quote)

    client = Raced()
    post_replies(channel_md, path, client=client, now=NOW, sleep=lambda s: None)

    assert len(client.posted) == 1


def test_post_approved_runs_each_approved_batch_of_the_channel(tmp_path, home):
    channel_md = make_channel(tmp_path)
    comments = fetched(
        channel_md, ("c1", "question", None), ("c2", "question", None), ("c3", "question", None)
    )
    good = queue_replies(channel_md, [draft("c1", "Pines live long.")], comments=comments, now=NOW)[
        "pending"
    ]
    waiting = queue_replies(
        channel_md, [draft("c2", "Roots share sugar.")], comments=comments, now=NOW
    )["pending"]
    tampered = queue_replies(
        channel_md, [draft("c3", "Bark is thick.")], comments=comments, now=NOW
    )["pending"]
    approve(good)
    approve(tampered)
    text = tampered.read_text(encoding="utf-8")
    tampered.write_text(text.replace("Bark is thick.", "Bark is thin."), encoding="utf-8")
    client = FakeComments()

    result = post_approved(channel_md, client=client, now=NOW, sleep=lambda s: None)

    assert [done["item"] for done in result["results"]] == [str(good)]
    assert [failed["item"] for failed in result["errors"]] == [str(tampered)]
    assert client.posted == [("c1", "Pines live long.")]
    assert read_item(waiting)["status"] == "pending"


def test_moderate_approved_runs_each_approved_item(tmp_path, home):
    channel_md = make_channel(tmp_path)
    path = queue_moderation(
        channel_md, [{"comment_id": "h1", "text": "x", "status": "rejected"}], now=NOW
    )
    approve(path)
    client = FakeComments()

    result = moderate_approved(channel_md, client=client, now=NOW)

    assert [done["item"] for done in result["results"]] == [str(path)]
    assert client.moderated == [(("h1",), "rejected")]


def test_quota_error_stops_the_run_and_leaves_the_other_batches_approved(tmp_path, home):
    channel_md = make_channel(tmp_path)
    comments = fetched(
        channel_md, ("c1", "question", None), ("c2", "question", None), ("c3", "question", None)
    )
    batches = [
        queue_replies(channel_md, [draft(cid, text)], comments=comments, now=NOW)["pending"]
        for cid, text in (
            ("c1", "Pines live long."),
            ("c2", "Roots share sugar."),
            ("c3", "Bark grows thicker on old pines."),
        )
    ]
    for path in batches:
        approve(path)

    class QuotaAfterFirst(FakeComments):
        def reply(self, parent_id, text, *, quote):
            if self.posted:
                raise ProviderError("YouTube quota spent for today")
            return super().reply(parent_id, text, quote=quote)

    with pytest.raises(ProviderError, match="quota"):
        post_approved(channel_md, client=QuotaAfterFirst(), now=NOW, sleep=lambda s: None)

    assert sorted(read_item(path)["status"] for path in batches) == [
        "approved",
        "failed",
        "published",
    ]


def test_batches_are_spaced_like_replies(tmp_path, home):
    channel_md = make_channel(tmp_path)
    comments = fetched(channel_md, ("c1", "question", None), ("c2", "question", None))
    for cid in ("c1", "c2"):
        approve(
            queue_replies(channel_md, [draft(cid, f"Answer {cid}.")], comments=comments, now=NOW)[
                "pending"
            ]
        )
    pauses = []

    post_approved(channel_md, client=FakeComments(), now=NOW, sleep=pauses.append)

    assert pauses == [20]


def test_approved_item_with_no_payload_is_refused_not_crashed(tmp_path, home):
    channel_md = make_channel(tmp_path)
    path = queue_moderation(
        channel_md, [{"comment_id": "h1", "text": "x", "status": "rejected"}], now=NOW
    )
    approve(path)
    item = read_item(path)
    item.update(payload=None, payload_sha256=None)
    path.write_text(yaml.safe_dump(item), encoding="utf-8")

    result = moderate_approved(channel_md, client=FakeComments(), now=NOW)

    assert result["results"] == []
    assert "changed after" in result["errors"][0]["error"]


def test_moderation_while_another_run_holds_the_item_is_refused(tmp_path, home):
    channel_md = make_channel(tmp_path)
    path = queue_moderation(
        channel_md, [{"comment_id": "h1", "text": "x", "status": "rejected"}], now=NOW
    )
    approve(path)
    path.with_suffix(".posting").touch()
    client = FakeComments()

    with pytest.raises(ValueError, match="already being posted"):
        apply_moderation(channel_md, path, client=client, now=NOW)

    assert client.moderated == []
    assert read_item(path)["status"] == "approved"


def test_moderation_decided_before_hashes_existed_is_refused(tmp_path, home):
    channel_md = make_channel(tmp_path)
    path = queue_moderation(
        channel_md, [{"comment_id": "h1", "text": "x", "status": "rejected"}], now=NOW
    )
    approve(path)
    item = read_item(path)
    del item["payload_sha256"]
    path.write_text(yaml.safe_dump(item), encoding="utf-8")
    client = FakeComments()

    with pytest.raises(ValueError, match="changed after"):
        apply_moderation(channel_md, path, client=client, now=NOW)

    assert client.moderated == []


def test_braked_channel_posts_no_batch_through_post_approved(tmp_path, home):
    from brake import set_brake
    from workspace import find_workspace

    channel_md = make_channel(tmp_path)
    comments = fetched(channel_md, ("c1", "question", None))
    approve(
        queue_replies(channel_md, [draft("c1", "Pines live long.")], comments=comments, now=NOW)[
            "pending"
        ]
    )
    set_brake(find_workspace(channel_md), "youtube-acme", "quota error", now=NOW)
    client = FakeComments()

    result = post_approved(channel_md, client=client, now=NOW, sleep=lambda s: None)

    assert client.posted == []
    assert "brake" in result["errors"][0]["error"]


def test_reply_batch_that_only_says_terminal_posts_nothing(tmp_path, home):
    channel_md = make_channel(tmp_path)
    comments = fetched(channel_md, ("c1", "question", None))
    path = queue_replies(channel_md, [draft("c1", "Pines live long.")], comments=comments, now=NOW)[
        "pending"
    ]
    decide(path, "approve", answer="y", confirmed_by="terminal", now=NOW)
    client = FakeComments()

    with pytest.raises(ValueError, match="not approved"):
        post_replies(channel_md, path, client=client, now=NOW, sleep=lambda s: None)

    assert client.posted == []


def test_moderation_that_only_says_terminal_moderates_nothing(tmp_path, home):
    channel_md = make_channel(tmp_path)
    path = queue_moderation(
        channel_md, [{"comment_id": "h1", "text": "x", "status": "published"}], now=NOW
    )
    decide(path, "approve", answer="y", confirmed_by="terminal", now=NOW)
    client = FakeComments()

    with pytest.raises(ValueError, match="not approved"):
        apply_moderation(channel_md, path, client=client, now=NOW)

    assert client.moderated == []


def test_faq_answer_without_an_owner_record_is_no_answer(tmp_path, home):
    from engage import faq_answers

    channel_md = make_channel(tmp_path)
    path = queue_faq(channel_md, question="How old are pines?", answer=ANSWER, now=NOW)
    decide(path, "approve", answer="y", confirmed_by="terminal", now=NOW)

    assert faq_answers(channel_md.parent) == []


def test_faq_auto_approve_stays_off_on_social_channels():
    from engage import faq_auto_enabled

    profile = {"platform": "bluesky", "auto_approve": {"replies": ["faq"]}}

    assert faq_auto_enabled(Path("/nowhere/channel.md"), profile) is False
