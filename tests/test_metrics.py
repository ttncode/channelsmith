import csv
from datetime import UTC, datetime, timedelta

import pytest
from metrics import (
    cadence,
    is_possibly_bought,
    likes_per_1k,
    outlier_scores,
    video_format,
    views_at_age,
    views_per_hour,
    views_per_subscriber,
    write_outliers_csv,
)
from snapshot import append_snapshots, format_instant, make_record, read_snapshots

NOW = datetime(2026, 11, 24, 12, tzinfo=UTC)
PULLS = [NOW - timedelta(days=6), NOW - timedelta(days=3), NOW]


def record(video_id, published, fetched, views, *, duration_s=600, channel_id="UC1", likes=None):
    return make_record(
        platform="youtube",
        channel_id=channel_id,
        channel_handle="@rival",
        video_id=video_id,
        title=video_id,
        published_at=format_instant(published),
        duration_s=duration_s,
        views=views,
        likes=likes,
        comments=None,
        subscribers=10_000,
        source="yt-official",
        fetched_at=format_instant(fetched),
    )


def steady_video(video_id, published, views_per_day, *, duration_s=600):
    return [
        record(
            video_id,
            published,
            pull,
            round(views_per_day * (pull - published).days),
            duration_s=duration_s,
        )
        for pull in PULLS
        if pull > published
    ]


@pytest.fixture
def fixture_snapshots(tmp_path):
    """One channel: 6 long peers and a long outlier tracked since publication, plus 6 Shorts."""
    records = []
    for number in range(6):
        records += steady_video(f"long-{number}", PULLS[0] - timedelta(days=1), 100)
    records += [record("hit", PULLS[1], NOW, 1500)]
    for number in range(6):
        records += steady_video(
            f"short-{number}", PULLS[0] - timedelta(days=1), 5000, duration_s=45
        )

    path = tmp_path / "research" / "snapshots" / "fixture.jsonl"
    append_snapshots(path, records)
    return read_snapshots([path])


def score_of(scores, video_id):
    return next(score for score in scores if score["video_id"] == video_id)


def test_format_boundary():
    assert video_format(180) == "short"
    assert video_format(181) == "long"


def test_views_at_age_interpolates():
    assert views_at_age([(24.0, 100), (96.0, 400)], 48.0) == (200.0, True)


def test_views_at_age_scales_before_first_point():
    assert views_at_age([(96.0, 400)], 48.0) == (200.0, False)


def test_views_at_age_unknown_after_last_point():
    assert views_at_age([(24.0, 100)], 48.0) == (None, False)


def test_outlier_exact_and_level(fixture_snapshots):
    hit = score_of(outlier_scores(fixture_snapshots), "hit")

    assert hit["score"] == pytest.approx(5.0)
    assert hit["level"] == "study"
    assert hit["age_matched"] == "exact"
    assert hit["peers"] == 6


def test_outlier_estimated():
    peers = [record(f"old-{number}", NOW - timedelta(days=20), NOW, 2000) for number in range(5)]
    hit = record("hit", NOW - timedelta(days=2), NOW, 600)

    scored = score_of(outlier_scores([*peers, hit]), "hit")

    assert scored["age_matched"] == "estimated"
    assert scored["score"] == pytest.approx(3.0)
    assert scored["level"] == "notable"


def test_outlier_below_notable_has_no_level():
    peers = [steady_video(f"p{n}", NOW - timedelta(days=4), 100) for n in range(5)]
    hit = record("hit", NOW - timedelta(days=3), NOW, 870)

    scored = score_of(outlier_scores([*(r for p in peers for r in p), hit]), "hit")

    assert scored["score"] == pytest.approx(2.9)
    assert scored["level"] is None


def test_outlier_too_few_peers():
    peers = [record(f"p{n}", NOW - timedelta(days=9), NOW, 900) for n in range(4)]

    scored = score_of(
        outlier_scores([*peers, record("hit", NOW - timedelta(days=1), NOW, 500)]), "hit"
    )

    assert scored["score"] is None
    assert scored["reason"] == "few-peers"


def test_outlier_ignores_other_epoch():
    old_pull = datetime(2026, 11, 10, tzinfo=UTC)
    peers = [record(f"p{n}", old_pull - timedelta(days=5), old_pull, 500) for n in range(6)]

    scored = score_of(
        outlier_scores([*peers, record("hit", NOW - timedelta(days=1), NOW, 500)]), "hit"
    )

    assert scored["score"] is None


def test_outlier_ignores_other_format(fixture_snapshots):
    short = score_of(outlier_scores(fixture_snapshots), "short-0")

    assert short["format"] == "short"
    assert short["score"] == pytest.approx(1.0)
    assert short["peers"] == 5


def test_vph():
    published = NOW - timedelta(days=2)
    records = [
        record("v", published, NOW - timedelta(hours=12), 1000),
        record("v", published, NOW, 2200),
    ]

    assert views_per_hour(records) == {"v": pytest.approx(100.0)}


def test_vph_needs_two_snapshots():
    assert views_per_hour([record("v", NOW - timedelta(days=2), NOW, 1000)]) == {}


def test_vsr_and_likes_null_on_zero():
    assert views_per_subscriber(500, 0) is None
    assert views_per_subscriber(500, None) is None
    assert views_per_subscriber(500, 1000) == 0.5
    assert likes_per_1k(10, 0) is None
    assert likes_per_1k(None, 100) is None


def test_bought_traffic_flag():
    assert likes_per_1k(10, 10_000) == 1.0
    assert is_possibly_bought(10, 10_000) is True
    assert is_possibly_bought(20, 10_000) is False
    assert is_possibly_bought(None, 10_000) is False


def test_cadence():
    published = [NOW - timedelta(days=3 * n) for n in range(8)]

    assert cadence(published, NOW) == {"uploads_per_week": 2.0, "median_gap_days": 3.0}


def test_cadence_single_upload():
    assert cadence([NOW], NOW)["median_gap_days"] is None


def test_outliers_csv_header(tmp_path, fixture_snapshots):
    path = tmp_path / "research" / "outliers.csv"

    write_outliers_csv(path, outlier_scores(fixture_snapshots))

    with path.open(encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    assert list(rows[0]) == [
        "video_id",
        "channel_id",
        "channel_handle",
        "subscribers",
        "format",
        "age_hours",
        "views",
        "score",
        "peers",
        "age_matched",
        "level",
        "reason",
        "vph",
        "vsr",
        "likes_per_1k",
        "possibly_bought",
        "title",
        "url",
        "published_at",
        "duration_s",
    ]
    assert len(rows) == 13


def test_views_at_age_zero_age_first_point():
    assert views_at_age([(0.0, 0), (24.0, 100)], 0.0) == (0.0, True)


def test_outlier_rows_carry_rates_and_channel(fixture_snapshots):
    hit = score_of(outlier_scores(fixture_snapshots), "hit")

    assert hit["channel_handle"] == "@rival"
    assert hit["subscribers"] == 10_000
    assert hit["vsr"] == pytest.approx(0.15)
    assert hit["vph"] is None
    assert hit["likes_per_1k"] is None
    assert hit["possibly_bought"] is False


def test_outlier_vph_from_latest_pair(fixture_snapshots):
    peer = score_of(outlier_scores(fixture_snapshots), "long-0")

    assert peer["vph"] == pytest.approx(300 / 72)


def test_outlier_uses_30_most_recent_peers():
    recent = [record(f"new-{n}", NOW - timedelta(days=10, minutes=n), NOW, 100) for n in range(30)]
    old = [record(f"old-{n}", NOW - timedelta(days=40 + n), NOW, 10_000) for n in range(10)]
    hit = record("hit", NOW - timedelta(days=10), NOW, 300)

    scored = score_of(outlier_scores([*recent, *old, hit]), "hit")

    assert scored["peers"] == 30
    assert scored["score"] == pytest.approx(3.0, rel=0.05)


def test_outlier_zero_median():
    peers = [record(f"p{n}", NOW - timedelta(days=5), NOW, 0) for n in range(5)]

    scored = score_of(
        outlier_scores([*peers, record("hit", NOW - timedelta(days=1), NOW, 50)]), "hit"
    )

    assert scored["score"] is None
    assert scored["reason"] == "zero-median"


def test_few_peers_has_no_age_match():
    scored = score_of(outlier_scores([record("hit", NOW - timedelta(days=1), NOW, 50)]), "hit")

    assert scored["age_matched"] is None


def test_views_at_age_duplicate_ages():
    assert views_at_age([(24.0, 100), (24.0, 100), (48.0, 200)], 36.0) == (150.0, True)


def test_cadence_ignores_future_uploads():
    published = [NOW + timedelta(days=2), NOW - timedelta(days=7)]

    assert cadence(published, NOW)["uploads_per_week"] == 0.25
