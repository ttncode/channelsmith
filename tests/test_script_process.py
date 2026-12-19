from datetime import UTC, date, datetime

import pytest
import yaml
from script_process import (
    check_script,
    queue_script,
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
    "viewer": "Lan, who walks past the same forest every day",
    "idea": "Trees feed each other underground",
    "lens": "What the 2019 field study changed",
    "mechanism": "three trades, each stranger than the last",
    "title": "The Forest Runs a Secret Market",
    "spine": ["a forest", "seedlings want light", "but shade", "old trees feed them", "they live"],
    "hooks": ["h1", "h2", "h3", "h4", "h5"],
    "hook": 2,
    "last_line": "The forest was never competing.",
    "sources": ["https://a.example/paper"],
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
        ({"idea": ""}, "idea"),
        ({"lens": None}, "lens"),
        ({"mechanism": ""}, "mechanism"),
        ({"title": ""}, "title"),
        ({"last_line": ""}, "last_line"),
        ({"spine": ["only", "four", "lines", "here"]}, "spine: 5 lines"),
        ({"hooks": ["same"] * 5}, "hooks: at least 5"),
        ({"hook": 6}, "hook: the number"),
        ({"spine": [{"Doubt": "do trees talk?"}] * 5}, "put quotes"),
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


def test_a_checked_script_is_queued_once_and_approved_by_the_owner(channel):
    item = queue_script(channel, IDEA)
    assert script_is_approved(channel, IDEA) is False
    with pytest.raises(ValueError, match="already queued"):
        queue_script(channel, IDEA)

    owner_decides(item, "approve", answer="y", now=NOW)
    assert script_is_approved(channel, IDEA) is True


def test_an_incomplete_brief_is_not_queued(channel):
    write_video(channel, IDEA, title="")

    with pytest.raises(ValueError, match="not ready"):
        queue_script(channel, IDEA)


def test_an_edit_after_approval_needs_a_new_one(channel):
    owner_decides(queue_script(channel, IDEA), "approve", answer="y", now=NOW)

    write_video(channel, IDEA, SCRIPT.replace("sugar", "carbon"))

    assert script_is_approved(channel, IDEA) is False


def test_a_rejected_script_is_not_approved(channel):
    owner_decides(queue_script(channel, IDEA), "reject", answer="n", now=NOW)

    assert script_is_approved(channel, IDEA) is False
