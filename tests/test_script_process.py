from datetime import UTC, date, datetime

import pytest
import yaml
from script_process import (
    check_script,
    queue_script,
    record_review,
    script_is_approved,
    spoken_lines,
)
from snapshot import append_snapshots, make_record
from terminal_approval import owner_decides
from transcripts import save_reference

NOW = datetime(2026, 12, 14, 9, tzinfo=UTC)
IDEA = "trees"
SCRIPT = """# Trees

## Spoken
1. Forests trade sugar through threads of fungus.
2. One old tree can feed hundreds of seedlings.

## Notes
Not copied from the source.
"""
BRIEF = {
    "promise": "How trees help each other",
    "adds": "What the 2019 field study changed",
    "sources": [
        {"url": "https://a.example/paper", "kind": "research", "takeaway": "sugar moves"},
        {"url": "https://b.example/book", "kind": "research", "takeaway": "hub trees"},
        {"url": "https://c.example/v", "kind": "competitor", "takeaway": "good opening"},
    ],
    "questions": ["q1", "q2", "q3", "q4", "q5"],
    "hooks": ["h1", "h2", "h3", "h4", "h5"],
    "hook": 2,
    "claims": [{"line": 1, "claim": "sugar moves", "source": "https://a.example/paper"}],
}
REVIEW = {
    "claims": [{"verdict": "supported", "evidence": "page 3 says so"}],
    "structure": {"same_beats": False, "note": "opens on the study, not the walk"},
    "problems": [],
}


@pytest.fixture
def channel(tmp_path):
    folder = tmp_path / "youtube-acme"
    write_video(folder, IDEA)
    return folder


def write_video(channel, idea_id, script=SCRIPT, **brief):
    folder = channel / "videos" / idea_id
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "script.md").write_text(script, encoding="utf-8")
    (folder / "brief.yaml").write_text(yaml.safe_dump({**BRIEF, **brief}), encoding="utf-8")
    return folder


def save_competitor(channel, text):
    save_reference(
        channel,
        platform="youtube",
        video_id="c1",
        source_url="https://c.example/v",
        cues=[{"start_s": 0, "end_s": 1, "text": text}],
        fetched_on=date(2026, 12, 1),
    )


def test_only_numbered_lines_are_spoken():
    assert spoken_lines(SCRIPT) == [
        "Forests trade sugar through threads of fungus.",
        "One old tree can feed hundreds of seedlings.",
    ]


def test_a_complete_original_script_passes(channel):
    save_competitor(channel, "Today I walk in a forest and talk about trees and fungus")

    assert check_script(channel, IDEA)["problems"] == []


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        ({"promise": ""}, "promise"),
        ({"adds": None}, "adds"),
        ({"sources": BRIEF["sources"][:2]}, "at least 3"),
        ({"sources": [*BRIEF["sources"], BRIEF["sources"][2]]}, "at most 1 competitor"),
        ({"questions": ["same"] * 5}, "questions"),
        ({"hook": 6}, "hook: the number"),
        ({"claims": None}, "claims: list"),
        ({"claims": [{"line": 9, "claim": "c", "source": "https://a.example/paper"}]}, "line"),
        ({"claims": [{"line": 1, "claim": "c", "source": "https://c.example/v"}]}, "source"),
    ],
)
def test_an_incomplete_brief_is_named(channel, change, problem):
    write_video(channel, IDEA, **change)

    assert any(problem in text for text in check_script(channel, IDEA)["problems"])


def test_eight_shared_words_in_a_row_is_a_copy(channel):
    save_competitor(channel, "so ONE old tree, can feed hundreds of seedlings! every year")

    problems = check_script(channel, IDEA)["problems"]

    assert problems == ["copies https://c.example/v: “one old tree can feed hundreds of seedlings”"]


def test_our_own_posts_in_a_snapshot_are_not_a_source(channel):
    caption = "One old tree can feed hundreds of seedlings."
    for number, (handle, copies) in enumerate((("@acme", 0), ("@rival", 1))):
        record = make_record(
            platform="youtube",
            channel_id=handle,
            channel_handle=handle,
            video_id=f"v{number}",
            title=caption,
            published_at="2026-12-01T00:00:00Z",
            duration_s=40,
            views=1,
            source="manual",
            fetched_at="2026-12-10T00:00:00Z",
        )
        append_snapshots(channel / "research" / "snapshots" / "2026-12-10.jsonl", [record])

        assert len(check_script(channel, IDEA)["problems"]) == copies


def test_a_refill_of_our_own_last_script_is_named(channel):
    write_video(channel, "older", SCRIPT.replace("hundreds", "dozens"))

    assert any("also in older" in text for text in check_script(channel, IDEA)["problems"])


def test_a_script_is_queued_only_after_a_passing_review_of_this_text(channel):
    with pytest.raises(ValueError, match="no review"):
        queue_script(channel, IDEA)

    record_review(channel, IDEA, {**REVIEW, "problems": ["line 2 is vague"]}, now=NOW)
    with pytest.raises(ValueError, match="did not pass"):
        queue_script(channel, IDEA)

    record_review(channel, IDEA, REVIEW, now=NOW)
    item = queue_script(channel, IDEA)
    assert script_is_approved(channel, IDEA) is False
    with pytest.raises(ValueError, match="already queued"):
        queue_script(channel, IDEA)

    owner_decides(item, "approve", answer="y", now=NOW)
    assert script_is_approved(channel, IDEA) is True


def test_an_edit_after_approval_needs_a_new_one(channel):
    record_review(channel, IDEA, REVIEW, now=NOW)
    owner_decides(queue_script(channel, IDEA), "approve", answer="y", now=NOW)

    write_video(channel, IDEA, SCRIPT.replace("sugar", "carbon"))

    assert script_is_approved(channel, IDEA) is False
    with pytest.raises(ValueError, match="no review of this exact script"):
        queue_script(channel, IDEA)


def test_a_rejected_script_is_not_approved(channel):
    record_review(channel, IDEA, REVIEW, now=NOW)
    owner_decides(queue_script(channel, IDEA), "reject", answer="n", now=NOW)

    assert script_is_approved(channel, IDEA) is False


@pytest.mark.parametrize(
    "review",
    [
        {**REVIEW, "claims": []},
        {**REVIEW, "claims": [{"verdict": "supported"}]},
        {**REVIEW, "structure": {"same_beats": False}},
        "looks good",
    ],
)
def test_a_review_without_evidence_is_refused(channel, review):
    with pytest.raises(ValueError):
        record_review(channel, IDEA, review, now=NOW)


def test_the_same_beats_as_the_competitor_do_not_pass(channel):
    review = {**REVIEW, "structure": {"same_beats": True, "note": "same order"}}

    assert record_review(channel, IDEA, review, now=NOW)["passed"] is False
