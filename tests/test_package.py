from package import format_timestamp


def test_format_timestamp():
    assert format_timestamp(0) == "0:00"
    assert format_timestamp(65.9) == "1:05"
    assert format_timestamp(3725) == "1:02:05"


from datetime import UTC, datetime

import pytest
import yaml
from package import read_package, release_time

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


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"description": "a <b>"}, "description"),
        ({"tags": ["x" * 249, "y" * 251]}, "tags add up to 501"),
        ({"tags": ["a b" * 83, "y" * 249]}, "tags add up to 501"),
        ({"captions": "en.srt"}, "captions_language"),
        ({"language": "English"}, "language must be"),
        ({"captions": "../en.srt", "captions_language": "en"}, "captions"),
    ],
)
def test_youtube_limits_from_the_platform_file(tmp_path, change, field):
    data = {"title": "T", "category_id": 27, "ai_disclosure": False, **change}
    with pytest.raises(ValueError, match=field):
        read_package(package_file(tmp_path, data), platform="youtube", now=NOW)


@pytest.mark.parametrize("language", [None, "vi", "en-US"])
def test_language_is_optional(tmp_path, language):
    data = {**YOUTUBE, "language": language}

    package = read_package(package_file(tmp_path, data), platform="youtube", now=NOW)

    assert package["language"] == language


@pytest.mark.parametrize(
    ("package", "shown"),
    [
        ({"privacy": "private", "publish_at": "2026-12-01T15:00:00Z"}, "2026-12-01T15:00:00Z"),
        ({"privacy": "private", "publish_at": None}, "not scheduled"),
        ({"privacy": "public", "publish_at": None}, "on upload"),
        ({"privacy_level": "SELF_ONLY"}, "on upload"),
    ],
)
def test_release_time_tells_the_owner_when_it_goes_public(package, shown):
    assert shown in release_time(package)


def test_vietnamese_titles_count_characters_not_bytes(tmp_path):
    data = {"title": "ế" * 100, "category_id": 27, "ai_disclosure": False}

    assert read_package(package_file(tmp_path, data), platform="youtube", now=NOW)["title"]
