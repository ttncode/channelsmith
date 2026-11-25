from datetime import UTC, date, datetime

from quota import quota_day, record_usage, usage


def test_quota_pacific_day():
    assert quota_day(datetime(2026, 11, 25, 7, 30, tzinfo=UTC)) == date(2026, 11, 24)
    assert quota_day(datetime(2026, 11, 25, 8, 30, tzinfo=UTC)) == date(2026, 11, 25)


def test_usage_sums_one_bucket_one_day(tmp_path):
    morning = datetime(2026, 11, 25, 9, tzinfo=UTC)
    record_usage(tmp_path, bucket="data", units=3, now=morning)
    record_usage(tmp_path, bucket="data", units=2, now=morning)
    record_usage(tmp_path, bucket="search", units=1, now=morning)

    assert usage(tmp_path, bucket="data", now=morning) == 5
    assert usage(tmp_path, bucket="data", now=datetime(2026, 11, 26, 9, tzinfo=UTC)) == 0


def test_usage_without_log_is_zero(tmp_path):
    assert usage(tmp_path, bucket="data", now=datetime(2026, 11, 25, tzinfo=UTC)) == 0
