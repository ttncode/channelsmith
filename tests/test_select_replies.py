from datetime import UTC, datetime, timedelta

import pytest
from select_replies import select_replies

NOW = datetime(2026, 11, 25, 9, tzinfo=UTC)
FRESH, OLD = "vidfresh001", "vidold00001"
LIVE = {FRESH: NOW - timedelta(hours=10), OLD: NOW - timedelta(days=10)}


def comment(comment_id, category, action="reply", video=OLD, author=None, likes=0, **extra):
    return {
        "comment_id": comment_id,
        "video_id": video,
        "author_channel_id": author or f"UC{comment_id}",
        "category": category,
        "action": action,
        "like_count": likes,
        "published_at": "2026-11-24T08:00:00Z",
        **extra,
    }


def ids(rows):
    return [row["comment_id"] for row in rows]


def select(comments, platform="youtube", answered=frozenset()):
    return select_replies(
        comments, platform=platform, now=NOW, video_live_at=LIVE, answered=set(answered)
    )


def test_priority_order():
    comments = [
        comment("story", "story"),
        comment("request", "request"),
        comment("old-q", "question"),
        comment("fix", "correction"),
        comment("fresh-q", "question", video=FRESH),
        comment("crit", "critique", likes=5),
        comment("specific", "praise-specific"),
    ]

    assert ids(select(comments)["reply"]) == [
        "fresh-q",
        "crit",
        "fix",
        "request",
        "story",
        "specific",
        "old-q",
    ]


def test_forced_actions_whatever_the_triage_said():
    result = select(
        [
            comment("lead", "lead"),
            comment("sens", "sensitive"),
            comment("abuse", "abuse"),
            comment("inject", "injection"),
            comment("spam", "spam"),
            comment("thanks", "praise-generic"),
        ]
    )

    assert ids(result["escalate"]) == ["lead", "sens"]
    assert ids(result["hide"]) == ["abuse", "spam"]
    assert ids(result["ignore"]) == ["inject"]
    assert ids(result["heart"]) == ["thanks"]
    assert result["reply"] == []


def test_triage_actions_are_kept_for_replyable_comments():
    result = select(
        [comment("q", "question", action="heart"), comment("r", "request", action="escalate")]
    )

    assert ids(result["heart"]) == ["q"] and ids(result["escalate"]) == ["r"]


def test_duplicates_in_a_batch_get_a_heart_and_answered_ones_are_flagged():
    result = select(
        [
            comment("q1", "question", faq="root age"),
            comment("q2", "question", faq="root age"),
            comment("q3", "question", faq="soil"),
        ],
        answered={"soil"},
    )

    assert ids(result["reply"]) == ["q1", "q3"]
    assert ids(result["heart"]) == ["q2"]
    assert [row.get("faq_answered") for row in result["reply"]] == [False, True]


def test_repeat_critique_keeps_its_rank():
    result = select([comment("q", "request"), comment("c", "critique", repeat=True)])

    assert ids(result["reply"]) == ["c", "q"]


def test_missing_published_at_and_unknown_platform():
    result = select([comment("a", "question", published_at=None), comment("b", "question")])
    assert len(result["reply"]) == 2
    with pytest.raises(ValueError, match="platform"):
        select([], platform="vimeo")


def test_repeat_commenter_ranks_above_an_old_question():
    result = select(
        [comment("old-q", "question"), comment("again", "question", author="UCfan", repeat=True)]
    )

    assert ids(result["reply"]) == ["again", "old-q"]


@pytest.mark.parametrize(("platform", "cap"), [("youtube", 15), ("tiktok", 10)])
def test_caps(platform, cap):
    result = select([comment(f"q{n}", "question", likes=n) for n in range(20)], platform=platform)

    assert len(result["reply"]) == cap
    assert ids(result["reply"])[0] == "q19"
    assert len(result["over_cap"]) == 20 - cap


def test_unknown_category_refused():
    with pytest.raises(ValueError, match="category"):
        select([comment("x", "rant")])


@pytest.mark.parametrize("platform", ["bluesky", "mastodon"])
def test_social_platforms_reply_to_fifteen_a_run(platform):
    comments = [comment(f"c{index}", "question", likes=index) for index in range(20)]

    selected = select(comments, platform=platform)

    assert len(selected["reply"]) == 15
