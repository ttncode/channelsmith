from datetime import UTC, datetime

import pytest

from providers.manual import MANUAL_COLUMNS, read_manual_csv

NOW = datetime(2026, 11, 25, 9, tzinfo=UTC)
ROW = "tiktok,@rival,7300,Hook title,2026-11-20T10:00:00Z,34,12000,900,,"


def write_csv(path, header, *rows):
    path.write_text("\n".join([header, *rows]) + "\n", encoding="utf-8")
    return path


def test_manual_csv_rows(tmp_path):
    path = write_csv(tmp_path / "export.csv", ",".join(MANUAL_COLUMNS), ROW)

    [record] = read_manual_csv(path, source="scrapecreators", fetched_at=NOW)

    assert record["views"] == 12000
    assert record["comments"] is None
    assert record["subscribers"] is None
    assert record["channel_id"] == "@rival"
    assert record["source"] == "scrapecreators"
    assert record["fetched_at"] == "2026-11-25T09:00:00Z"


def test_manual_csv_missing_column(tmp_path):
    header = ",".join(column for column in MANUAL_COLUMNS if column != "views")
    path = write_csv(tmp_path / "export.csv", header)

    with pytest.raises(ValueError, match="views"):
        read_manual_csv(path, source="manual", fetched_at=NOW)


def test_manual_csv_bad_number_names_row(tmp_path):
    path = write_csv(tmp_path / "export.csv", ",".join(MANUAL_COLUMNS), ROW.replace("12000", "12k"))

    with pytest.raises(ValueError, match="row 2"):
        read_manual_csv(path, source="manual", fetched_at=NOW)


@pytest.mark.parametrize(
    "broken",
    [
        ROW.replace("2026-11-20T10:00:00Z", "2026-11-20"),
        ROW.replace("12000", "-5"),
        ROW.replace(",7300,", ",,"),
        "tiktok,@rival,7300",
    ],
    ids=["naive-date", "negative", "empty-id", "short-row"],
)
def test_bad_row_names_its_row(tmp_path, broken):
    path = write_csv(tmp_path / "export.csv", ",".join(MANUAL_COLUMNS), ROW, broken)

    with pytest.raises(ValueError, match="row 3"):
        read_manual_csv(path, source="manual", fetched_at=NOW)
