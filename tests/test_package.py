from package import chapters, format_timestamp


def script(format, *labels):
    beats = [
        {"index": n, "voiceover": f"line {n}", "on_screen": label, "visual": ""}
        for n, label in enumerate(labels, 1)
    ]
    return {"format": format, "beats": beats}


def test_format_timestamp():
    assert format_timestamp(0) == "0:00"
    assert format_timestamp(65.9) == "1:05"
    assert format_timestamp(3725) == "1:02:05"


def test_chapters_from_beats():
    lines = chapters(
        script("long", "Intro", "The seed", "The fire", "The answer"), [15, 25, 30, 40]
    )

    assert lines == ["0:00 Intro", "0:15 The seed", "0:40 The fire", "1:10 The answer"]


def test_short_beats_merge_into_ten_second_chapters():
    lines = chapters(script("long", "A", "B", "C", "D", "E"), [4, 8, 12, 12, 12])

    assert lines == ["0:00 A", "0:12 C", "0:24 D", "0:36 E"]


def test_too_few_chapters_gives_none():
    assert chapters(script("long", "A", "B"), [30, 30]) == []


def test_shorts_get_no_chapters():
    assert chapters(script("short", "A", "B", "C"), [20, 20, 20]) == []


def test_title_falls_back_to_voiceover():
    beats = [
        {"index": n, "voiceover": "first words of the line here and more", "on_screen": ""}
        for n in range(3)
    ]

    assert (
        chapters({"format": "long", "beats": beats}, [20, 20, 20])[0]
        == "0:00 First words of the line here"
    )


def test_silent_beat_gets_zero_duration_and_no_shift():
    labels = ("A", "Title card", "C", "D", "E")
    beats = script("long", *labels)["beats"]
    beats[1]["voiceover"] = ""

    lines = chapters({"format": "long", "beats": beats}, [20, 0, 20, 20, 20])

    assert lines == ["0:00 A", "0:20 C", "0:40 D", "1:00 E"]


def test_durations_must_match_beats():
    import pytest

    with pytest.raises(ValueError, match="one duration per beat"):
        chapters(script("long", "A", "B", "C"), [20, 20])


def test_trailing_short_chapter_is_merged():
    assert chapters(script("long", "A", "B", "C", "D"), [20, 20, 20, 5]) == [
        "0:00 A",
        "0:20 B",
        "0:40 C",
    ]


from datetime import UTC, datetime

import pytest
import yaml
from package import read_package

NOW = datetime(2026, 11, 25, 9, tzinfo=UTC)
YOUTUBE = {
    "title": "Trees talk",
    "description": "d",
    "tags": ["trees"],
    "category_id": 27,
    "ai_disclosure": True,
}
TIKTOK = {
    "caption": "Trees talk",
    "hashtags": ["trees"],
    "privacy_level": "SELF_ONLY",
    "ai_disclosure": False,
}


def package_file(tmp_path, data):
    path = tmp_path / "package.yaml"
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    return path


def test_youtube_defaults(tmp_path):
    package = read_package(package_file(tmp_path, YOUTUBE), platform="youtube", now=NOW)

    assert package["privacy"] == "private"
    assert package["made_for_kids"] is False
    assert package["publish_at"] is None


def test_publish_at_forces_private(tmp_path):
    data = {**YOUTUBE, "privacy": "private", "publish_at": "2026-12-01T15:00:00Z"}

    assert (
        read_package(package_file(tmp_path, data), platform="youtube", now=NOW)["publish_at"]
        == "2026-12-01T15:00:00Z"
    )


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"category_id": None}, "category_id"),
        ({"ai_disclosure": None}, "ai_disclosure"),
        ({"privacy": "public", "publish_at": "2026-12-01T15:00:00Z"}, "publish_at"),
        ({"publish_at": "2026-11-01T15:00:00Z"}, "publish_at"),
        ({"privacy": "secret"}, "privacy"),
    ],
)
def test_bad_youtube_package(tmp_path, change, field):
    data = {key: value for key, value in {**YOUTUBE, **change}.items() if value is not None}

    with pytest.raises(ValueError, match=field):
        read_package(package_file(tmp_path, data), platform="youtube", now=NOW)


def test_tiktok_defaults_keep_interactions_off(tmp_path):
    package = read_package(package_file(tmp_path, TIKTOK), platform="tiktok", now=NOW)

    assert (package["allow_comment"], package["allow_duet"], package["allow_stitch"]) == (
        False,
        False,
        False,
    )
    assert package["cover_time_s"] == 0


def test_tiktok_privacy_has_no_default(tmp_path):
    data = {key: value for key, value in TIKTOK.items() if key != "privacy_level"}

    with pytest.raises(ValueError, match="privacy_level"):
        read_package(package_file(tmp_path, data), platform="tiktok", now=NOW)


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"title": ""}, "title"),
        ({"title": "x" * 101}, "title"),
        ({"title": "a <b>"}, "title"),
        ({"description": "x" * 5001}, "description"),
        ({"tags": "trees"}, "tags"),
        ({"tags": ["a,b"]}, "tags"),
        ({"made_for_kids": "false"}, "made_for_kids"),
        ({"thumbnail": "../../secret.png"}, "thumbnail"),
        ({"thumbnail": "/etc/passwd"}, "thumbnail"),
    ],
)
def test_youtube_field_limits(tmp_path, change, field):
    with pytest.raises(ValueError, match=field):
        read_package(package_file(tmp_path, {**YOUTUBE, **change}), platform="youtube", now=NOW)


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"caption": "x" * 2201}, "caption"),
        ({"hashtags": "trees"}, "hashtags"),
        ({"allow_duet": "no"}, "allow_duet"),
    ],
)
def test_tiktok_field_limits(tmp_path, change, field):
    with pytest.raises(ValueError, match=field):
        read_package(package_file(tmp_path, {**TIKTOK, **change}), platform="tiktok", now=NOW)
