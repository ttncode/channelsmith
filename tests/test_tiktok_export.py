import pytest
from tiktok_export import read_countries, read_videos, rewards_share

HEADER = "video_id,title,published_at,duration_s,views,average_watch_time_s,watched_full_pct,new_followers\n"


def write(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_videos_parsed_with_numbers(tmp_path):
    path = write(
        tmp_path, "videos.csv", HEADER + "7311,Trees,2026-11-20T10:00:00Z,62,1500,21.5,18.2,12\n"
    )

    [video] = read_videos(path)

    assert video == {
        "video_id": "7311",
        "title": "Trees",
        "published_at": "2026-11-20T10:00:00Z",
        "duration_s": 62.0,
        "views": 1500,
        "average_watch_time_s": 21.5,
        "watched_full_pct": 18.2,
        "new_followers": 12,
    }


def test_missing_column_named(tmp_path):
    path = write(tmp_path, "videos.csv", "video_id,title\n1,a\n")

    with pytest.raises(ValueError, match="published_at"):
        read_videos(path)


def test_bad_number_named(tmp_path):
    path = write(tmp_path, "videos.csv", HEADER + "1,a,2026-11-20T10:00:00Z,62,lots,1,1,1\n")

    with pytest.raises(ValueError, match="views"):
        read_videos(path)


def test_rewards_share_sums_the_eight_countries(tmp_path):
    path = write(tmp_path, "countries.csv", "country,share_pct\nUS,40\nGB,10\nIN,30\nbr,5\n")

    countries = read_countries(path)

    assert countries == {"US": 40.0, "GB": 10.0, "IN": 30.0, "BR": 5.0}
    assert rewards_share(countries) == 55.0


def test_spreadsheet_export_with_bom_and_blank_rows(tmp_path):
    path = tmp_path / "videos.csv"
    path.write_bytes(
        ("﻿" + HEADER + "7311,Trees,2026-11-20T10:00:00Z,62,1500,21.5,18.2,12\n,,,,,,,\n").encode(
            "utf-8"
        )
    )

    assert [video["views"] for video in read_videos(path)] == [1500]
