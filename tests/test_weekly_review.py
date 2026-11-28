import json
from datetime import UTC, datetime

import pytest
import weekly_review
import yaml
from weekly_review import drop_labels, week_period, write_review

NOW = datetime(2026, 12, 28, 9, tzinfo=UTC)
WEEK = "2026-W52"


def publish(channel_dir, idea, video_id, go_live, platform="youtube"):
    folder = channel_dir / "published"
    folder.mkdir(parents=True, exist_ok=True)
    record = {
        "idea_id": idea,
        "platform": platform,
        "status": "published",
        "video_id": video_id,
        "go_live_at": go_live,
    }
    (folder / f"{idea}.yaml").write_text(yaml.safe_dump(record), encoding="utf-8")


def week_file(channel_dir, videos, countries=()):
    analytics = channel_dir / "analytics"
    analytics.mkdir(parents=True, exist_ok=True)
    data = {"week": WEEK, "videos": videos, "traffic": [], "countries": list(countries)}
    (analytics / f"youtube-{WEEK}.json").write_text(json.dumps(data), encoding="utf-8")


def retention(channel_dir, video_id, rrp):
    folder = channel_dir / "analytics" / "retention"
    folder.mkdir(parents=True, exist_ok=True)
    lines = ["elapsedVideoTimeRatio,audienceWatchRatio,relativeRetentionPerformance"]
    lines += [f"{index / 100:.2f},0.5,{rrp}" for index in range(1, 101)]
    (folder / f"{video_id}.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")


def stats(video_id, views, kind="VIDEO_ON_DEMAND", engaged=None):
    return {
        "video": video_id,
        "creatorContentType": kind,
        "views": views,
        "engagedViews": engaged if engaged is not None else views,
        "averageViewDuration": 60,
        "averageViewPercentage": 40.0,
        "subscribersGained": 3,
        "subscribersLost": 1,
    }


@pytest.fixture
def channel(tmp_path, monkeypatch):
    monkeypatch.setattr(weekly_review, "own_outliers", lambda channel_dir: [])
    return tmp_path


def kpi(review, name):
    return next(row for row in review["kpis"] if row["name"] == name)


def test_kpis_against_launch_targets(channel):
    for number in range(11):
        publish(
            channel,
            f"2026-11-{number + 10:02d}-v{number}",
            f"vid{number:08d}",
            f"2026-11-{number + 10:02d}T15:00:00Z",
        )
    week_file(channel, [stats(f"vid{number:08d}", 100 * number) for number in range(11)])
    for number, rrp in enumerate((0.4, 0.6, 0.7)):
        retention(channel, f"vid{number:08d}", rrp)

    review = weekly_review.weekly_review(channel, week=WEEK, platform="youtube", now=NOW)

    assert kpi(review, "uploads by day 30") == {
        "name": "uploads by day 30",
        "target": 10,
        "value": 11,
        "met": True,
        "due": "2026-12-10",
    }
    assert kpi(review, "a video with 1k+ views by day 30")["met"] is True
    assert (
        kpi(review, "median relativeRetentionPerformance on long videos by day 60")["value"] == 0.6
    )
    assert [row["video_id"] for row in review["top"]] == [
        "vid00000010",
        "vid00000009",
        "vid00000008",
    ]
    assert [row["video_id"] for row in review["bottom"]] == [
        "vid00000002",
        "vid00000001",
        "vid00000000",
    ]
    assert review["top"][0]["idea_id"] == "2026-11-20-v10"
    assert "CTR" in " ".join(review["not_available"])


def test_shorts_get_the_stayed_to_watch_stand_in(channel):
    publish(channel, "2026-12-20-s", "short000001", "2026-12-20T15:00:00Z")
    week_file(channel, [stats("short000001", 1000, kind="SHORTS", engaged=640)])

    [row] = weekly_review.weekly_review(channel, week=WEEK, platform="youtube", now=NOW)["top"]

    assert row["format"] == "short"
    assert row["engaged_share"] == 0.64


def test_empty_channel_gives_nulls_with_reasons(channel):
    review = weekly_review.weekly_review(channel, week=WEEK, platform="youtube", now=NOW)

    uploads = kpi(review, "uploads by day 30")
    assert uploads["value"] == 0 and uploads["met"] is False and uploads["due"] is None
    median = kpi(review, "median relativeRetentionPerformance on long videos by day 60")
    assert median["value"] is None and "no retention curve" in median["reason"]
    assert review["top"] == [] and review["rewards_share"] is None


def test_rewards_share_from_youtube_countries(channel):
    week_file(
        channel, [], countries=[{"country": "US", "views": 60}, {"country": "IN", "views": 40}]
    )

    assert (
        weekly_review.weekly_review(channel, week=WEEK, platform="youtube", now=NOW)[
            "rewards_share"
        ]
        == 60.0
    )


def test_tiktok_review_reads_the_export(channel):
    export = channel / "analytics" / "tiktok-export"
    export.mkdir(parents=True)
    (export / f"videos-{WEEK}.csv").write_text(
        "video_id,title,published_at,duration_s,views,average_watch_time_s,watched_full_pct,new_followers\n"
        "7311,Trees,2026-12-21T10:00:00Z,62,1500,21.5,18.2,12\n",
        encoding="utf-8",
    )
    (export / f"countries-{WEEK}.csv").write_text(
        "country,share_pct\nUS,30\nDE,20\n", encoding="utf-8"
    )

    review = weekly_review.weekly_review(channel, week=WEEK, platform="tiktok", now=NOW)

    assert review["top"][0]["views"] == 1500
    assert review["rewards_share"] == 50.0
    assert "retention curve" in " ".join(review["not_available"])


def test_label_seen_in_three_videos_is_a_learning_candidate(channel):
    analytics = channel / "analytics"
    analytics.mkdir(parents=True)
    (analytics / "dropoffs-2026-W51.md").write_text(
        "## vid00000001\n- 0:30 fall\n  label: slow setup\n## vid00000002\n- 0:12\n  label: slow setup\n",
        encoding="utf-8",
    )
    (analytics / "dropoffs-2026-W52.md").write_text(
        "## vid00000003\n- 1:10\n  label: Slow setup\n- 2:00\n  label:\n## vid00000004\n  label: static for 6 s\n",
        encoding="utf-8",
    )

    assert drop_labels(analytics) == {
        "slow setup": ["vid00000001", "vid00000002", "vid00000003"],
        "static for 6 s": ["vid00000004"],
    }
    review = weekly_review.weekly_review(channel, week=WEEK, platform="youtube", now=NOW)
    assert review["learning_candidates"] == ["slow setup"]


def test_week_period_and_bad_week():
    assert [day.isoformat() for day in week_period("2026-W52")] == ["2026-12-21", "2026-12-27"]
    with pytest.raises(ValueError, match="YYYY-Www"):
        week_period("2026-52")


def test_write_review_keeps_the_prose_below_the_numbers(channel, tmp_path):
    path = tmp_path / "review.md"
    path.write_text("old numbers\n<!-- numbers end -->\nOwner notes stay.\n", encoding="utf-8")

    write_review(
        path,
        {
            "week": WEEK,
            "kpis": [],
            "top": [],
            "bottom": [],
            "outliers": [],
            "drop_labels": {},
            "learning_candidates": [],
            "rewards_share": None,
            "not_available": [],
        },
    )

    text = path.read_text(encoding="utf-8")
    assert text.startswith(f"# Weekly review {WEEK}")
    assert text.endswith("<!-- numbers end -->\nOwner notes stay.\n")
    assert "old numbers" not in text


def test_kpis_count_only_what_was_due(channel):
    publish(channel, "2026-10-01-a", "vida0000001", "2026-10-01T15:00:00Z")
    publish(channel, "2026-11-20-b", "vidb0000001", "2026-11-20T15:00:00Z")
    publish(channel, "2026-12-27-c", "vidc0000001", "2026-12-27T15:00:00Z")

    review = weekly_review.weekly_review(channel, week="2026-W47", platform="youtube", now=NOW)

    assert kpi(review, "uploads by day 30")["value"] == 1
    assert kpi(review, "a video with 1k+ views by day 30")["met"] is None


def test_lifetime_views_from_own_snapshots(channel):
    from snapshot import append_snapshots, make_record

    publish(channel, "2026-12-20-a", "vida0000001", "2026-12-20T15:00:00Z")
    record = make_record(
        platform="youtube",
        channel_id="UC1",
        channel_handle="@acme",
        video_id="vida0000001",
        title="t",
        published_at="2026-12-20T15:00:00Z",
        duration_s=600,
        views=1500,
        source="yt-official",
        fetched_at="2026-12-27T15:00:00Z",
    )
    append_snapshots(channel / "analytics" / "snapshots" / "2026-12-27.jsonl", [record])
    week_file(channel, [stats("vida0000001", 400)])

    assert (
        kpi(
            weekly_review.weekly_review(channel, week=WEEK, platform="youtube", now=NOW),
            "a video with 1k+ views by day 30",
        )["value"]
        == 1500
    )


def test_top_and_bottom_do_not_overlap(channel):
    week_file(channel, [stats(f"vid{number:08d}", number * 10) for number in range(4)])

    review = weekly_review.weekly_review(channel, week=WEEK, platform="youtube", now=NOW)

    assert len(review["top"]) == 3 and [row["video_id"] for row in review["bottom"]] == [
        "vid00000000"
    ]


def test_bad_ids_and_blank_cells_do_not_break_retention(channel):
    publish(channel, "2026-12-01-a", "../../../etc", "2026-12-01T15:00:00Z")
    publish(channel, "2026-12-02-b", "vidb0000001", "2026-12-02T15:00:00Z")
    retention(channel, "vidb0000001", 0.6)
    path = channel / "analytics" / "retention" / "vidb0000001.csv"
    path.write_text(path.read_text(encoding="utf-8") + "1.0,0.4,\n", encoding="utf-8")

    review = weekly_review.weekly_review(channel, week=WEEK, platform="youtube", now=NOW)

    assert (
        kpi(review, "median relativeRetentionPerformance on long videos by day 60")["value"] == 0.6
    )


def test_learnings_already_kept_are_not_offered_again(channel):
    analytics = channel / "analytics"
    analytics.mkdir(parents=True)
    (analytics / "dropoffs-2026-W52.md").write_text(
        "".join(f"## vid0000000{n}\n  label: slow setup\n" for n in range(3)), encoding="utf-8"
    )
    (channel / "learnings.md").write_text(
        "- Slow setup: cut the intro to one line\n", encoding="utf-8"
    )

    assert (
        weekly_review.weekly_review(channel, week=WEEK, platform="youtube", now=NOW)[
            "learning_candidates"
        ]
        == []
    )


def test_populated_numbers_show_reasons_and_reach(channel, tmp_path):
    week_file(channel, [stats("vid00000001", 50)], countries=[{"country": "US", "views": 10}])
    review = weekly_review.weekly_review(channel, week=WEEK, platform="youtube", now=NOW)
    path = tmp_path / "review.md"

    write_review(path, review)

    text = path.read_text(encoding="utf-8")
    assert "no retention curve pulled yet" in text
    assert "Audience in Creator Rewards countries: 100.0%" in text
    assert "Not available: CTR" in text
    assert "| vid00000001 |" in text


def test_write_review_keeps_text_of_a_file_without_marker(tmp_path):
    path = tmp_path / "review.md"
    path.write_text("Owner wrote this first.\n", encoding="utf-8")

    write_review(
        path,
        {
            "week": WEEK,
            "kpis": [],
            "top": [],
            "bottom": [],
            "outliers": [],
            "drop_labels": {},
            "learning_candidates": [],
            "rewards_share": None,
            "not_available": [],
        },
    )

    assert path.read_text(encoding="utf-8").endswith(
        "<!-- numbers end -->\nOwner wrote this first.\n"
    )


def test_a_social_channel_has_no_weekly_video_review(tmp_path):
    from weekly_review import weekly_review

    with pytest.raises(ValueError, match="mastodon channels have no videos"):
        weekly_review(
            tmp_path, week="2026-W48", platform="mastodon", now=datetime(2026, 11, 28, tzinfo=UTC)
        )
