import os
from datetime import date, datetime, timedelta

from retention import purge_expired

TODAY = date(2026, 11, 25)


def touch(path, *, days_old=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("x", encoding="utf-8")
    if days_old is not None:
        stamp = datetime.combine(TODAY - timedelta(days=days_old), datetime.min.time()).timestamp()
        os.utime(path, (stamp, stamp))
    return path


def test_purges_over_30_days_by_name(tmp_path):
    old = touch(tmp_path / "research" / "snapshots" / "2026-10-25.jsonl")

    assert purge_expired(tmp_path, TODAY) == [old]
    assert not old.exists()


def test_keeps_exactly_30_days(tmp_path):
    kept = touch(tmp_path / "research" / "snapshots" / "2026-10-26.jsonl")

    assert purge_expired(tmp_path, TODAY) == []
    assert kept.exists()


def test_purges_by_mtime_without_date(tmp_path):
    transcript = touch(tmp_path / "research" / "transcripts" / "abc123.vtt", days_old=40)
    fresh = touch(tmp_path / "comments" / "raw" / "thread.json", days_old=2)

    assert purge_expired(tmp_path, TODAY) == [transcript]
    assert fresh.exists()


def test_keeps_analytics_and_derived(tmp_path):
    own = touch(tmp_path / "analytics" / "snapshots" / "2026-01-01.jsonl")
    derived = touch(tmp_path / "research" / "outliers.csv", days_old=90)

    assert purge_expired(tmp_path, TODAY) == []
    assert own.exists()
    assert derived.exists()


def test_missing_dirs_return_empty(tmp_path):
    assert purge_expired(tmp_path, TODAY) == []


def test_invalid_date_prefix_falls_back_to_mtime(tmp_path):
    odd = touch(tmp_path / "research" / "snapshots" / "2026-13-45-notes.txt", days_old=40)

    assert purge_expired(tmp_path, TODAY) == [odd]


def test_retention_purges_reference_scripts(tmp_path):
    reference = touch(tmp_path / "research" / "reference-scripts" / "youtube-abc.json", days_old=31)

    assert purge_expired(tmp_path, TODAY) == [reference]
