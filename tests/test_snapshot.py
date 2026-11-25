from datetime import UTC, datetime

import pytest
from snapshot import (
    append_snapshots,
    make_record,
    read_snapshots,
    snapshot_path,
    view_definition_epoch,
)


def record(**overrides):
    fields = {
        "platform": "youtube",
        "channel_id": "UC1",
        "channel_handle": "@rival",
        "video_id": "v1",
        "title": "A title",
        "published_at": "2026-11-20T10:00:00Z",
        "duration_s": 60,
        "views": 1000,
        "likes": 50,
        "comments": 4,
        "subscribers": 20000,
        "source": "yt-official",
        "fetched_at": "2026-11-25T08:00:00Z",
    }
    return make_record(**{**fields, **overrides})


@pytest.mark.parametrize(
    ("instant", "epoch"),
    [
        (datetime(2026, 8, 26, 23, 59, tzinfo=UTC), "pre-2026-08-27"),
        (datetime(2026, 8, 27, 0, 0, tzinfo=UTC), "2026-08-27"),
        (datetime(2026, 11, 15, 23, 59, tzinfo=UTC), "2026-08-27"),
        (datetime(2026, 11, 16, 0, 0, tzinfo=UTC), "2026-11-16"),
    ],
)
def test_epoch_boundaries(instant, epoch):
    assert view_definition_epoch(instant) == epoch


def test_naive_datetime_rejected():
    with pytest.raises(ValueError, match="timezone"):
        view_definition_epoch(datetime(2026, 11, 20))


def test_make_record_fills_epoch():
    assert record()["view_definition_epoch"] == "2026-11-16"


def test_round_trip(tmp_path):
    path = tmp_path / "snapshots" / "2026-11-25.jsonl"

    append_snapshots(path, [record(), record(video_id="v2")])
    append_snapshots(path, [record(video_id="v3"), record(video_id="v4")])

    assert [line["video_id"] for line in read_snapshots([path])] == ["v1", "v2", "v3", "v4"]


def test_missing_field_named():
    with pytest.raises(ValueError, match="views"):
        record(views=None)


def test_corrupt_line_names_file_and_line(tmp_path):
    path = tmp_path / "2026-11-25.jsonl"
    append_snapshots(path, [record()])
    with path.open("a", encoding="utf-8") as file:
        file.write("{not json\n")

    with pytest.raises(ValueError, match=r"2026-11-25\.jsonl:2"):
        read_snapshots([path])


def test_blank_lines_skipped(tmp_path):
    path = tmp_path / "2026-11-25.jsonl"
    append_snapshots(path, [record()])
    with path.open("a", encoding="utf-8") as file:
        file.write("\n")

    assert len(read_snapshots([path])) == 1


def test_snapshot_path_uses_date(tmp_path):
    instant = datetime(2026, 11, 25, 8, tzinfo=UTC)

    assert snapshot_path(tmp_path, instant) == tmp_path / "2026-11-25.jsonl"


def test_published_at_needs_timezone():
    with pytest.raises(ValueError, match="published_at"):
        record(published_at="2026-11-01")


def test_published_at_normalised_to_utc_z():
    assert (
        record(published_at="2026-11-20T12:00:00+02:00")["published_at"] == "2026-11-20T10:00:00Z"
    )


def test_negative_count_rejected():
    with pytest.raises(ValueError, match="views"):
        record(views=-5)
