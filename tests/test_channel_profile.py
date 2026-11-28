from pathlib import Path

import pytest
import yaml
from channel_profile import ChannelProfileError, load_channel_profile

BRAND = {
    "regions": ["US", "GB"],
    "formats": ["short", "long"],
    "voice": {"tts": "chatterbox", "persona": "calm explainer"},
    "auto_approve": {"publish": "after-batch"},
    "notify": "none",
    "providers": {"research": "yt-official"},
}

CHANNEL = {
    "id": "youtube-acme",
    "platform": "youtube",
    "handle": "@acme",
    "extends": "../../brand.md",
    "language": "en",
    "presentation": "faceless",
    "account": {"brand_account": True},
    "credentials": "~/.config/channel-manager/youtube-acme/",
}


def write_markdown(path: Path, front_matter: dict, body: str = "") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"---\n{yaml.safe_dump(front_matter)}---\n{body}")


def write_channel(
    root: Path, brand: dict, channel: dict, channel_dir: str = "youtube-acme"
) -> Path:
    (root / ".channel-manager").mkdir(parents=True, exist_ok=True)
    (root / ".channel-manager" / "config.yaml").write_text("default_channel: null\n")
    write_markdown(root / "brands" / "acme" / "brand.md", brand)
    channel_md = root / "brands" / "acme" / "channels" / channel_dir / "channel.md"
    write_markdown(channel_md, channel)
    return channel_md


def test_loads_merged_profile(tmp_path):
    profile = load_channel_profile(write_channel(tmp_path, BRAND, CHANNEL))

    assert profile["id"] == "youtube-acme"
    assert profile["regions"] == ["US", "GB"]
    assert profile["voice"]["tts"] == "chatterbox"


def test_nested_mapping_merges_and_channel_wins(tmp_path):
    channel = {**CHANNEL, "voice": {"persona": "excited host"}}

    profile = load_channel_profile(write_channel(tmp_path, BRAND, channel))

    assert profile["voice"] == {"tts": "chatterbox", "persona": "excited host"}


def test_lists_are_replaced(tmp_path):
    channel = {**CHANNEL, "regions": ["VN"]}

    profile = load_channel_profile(write_channel(tmp_path, BRAND, channel))

    assert profile["regions"] == ["VN"]


def test_defaults_filled(tmp_path):
    profile = load_channel_profile(write_channel(tmp_path, BRAND, CHANNEL))

    assert profile["auto_approve"]["replies"] == []
    assert profile["providers"]["transcripts"] == "auto"


def test_missing_front_matter(tmp_path):
    channel_md = write_channel(tmp_path, BRAND, CHANNEL)
    channel_md.write_text("# no front matter\n")

    with pytest.raises(ChannelProfileError, match="no front matter"):
        load_channel_profile(channel_md)


def test_front_matter_not_mapping(tmp_path):
    channel_md = write_channel(tmp_path, BRAND, CHANNEL)
    channel_md.write_text("---\n- a\n---\n")

    with pytest.raises(ChannelProfileError, match="mapping"):
        load_channel_profile(channel_md)


def test_extends_missing_file(tmp_path):
    channel = {**CHANNEL, "extends": "../../nope.md"}

    with pytest.raises(ChannelProfileError, match="nope.md"):
        load_channel_profile(write_channel(tmp_path, BRAND, channel))


def test_second_dashes_line_in_body_ignored(tmp_path):
    channel_md = write_channel(tmp_path, BRAND, CHANNEL)
    channel_md.write_text(channel_md.read_text() + "\nnotes\n---\nnotify: bogus\n")

    assert load_channel_profile(channel_md)["notify"] == "none"


def test_tilde_credentials_valid(tmp_path):
    profile = load_channel_profile(write_channel(tmp_path, BRAND, CHANNEL))

    assert profile["credentials"] == "~/.config/channel-manager/youtube-acme/"


@pytest.mark.parametrize(
    ("override", "field"),
    [
        ({"platform": "instagram"}, "platform"),
        ({"language": None}, "language"),
        ({"language": "English"}, "language"),
        ({"regions": []}, "regions"),
        ({"regions": ["usa"]}, "regions"),
        ({"presentation": "vlog"}, "presentation"),
        ({"formats": ["reel"]}, "formats"),
        ({"handle": "acme"}, "handle"),
        ({"id": "youtube-other"}, "id must be"),
        ({"voice": {"persona": 5}}, "voice.persona"),
        ({"auto_approve": {"replies": ["praise"]}}, "auto_approve.replies"),
        ({"auto_approve": {"replies": [{"faq": True}]}}, "auto_approve.replies"),
        ({"auto_approve": {"publish": "always"}}, "auto_approve.publish"),
        ({"notify": "email"}, "notify"),
        ({"providers": {"research": "google"}}, "providers.research"),
        ({"providers": {"transcripts": "yes"}}, "providers.transcripts"),
        ({"credentials": "./secrets"}, "credentials"),
    ],
)
def test_invalid_profile_names_field(tmp_path, override, field):
    channel = {key: value for key, value in {**CHANNEL, **override}.items() if value is not None}

    with pytest.raises(ChannelProfileError, match=field.replace(".", r"\.")):
        load_channel_profile(write_channel(tmp_path, BRAND, channel))


def test_tiktok_requires_account_type(tmp_path):
    channel = {**CHANNEL, "id": "tiktok-acme", "platform": "tiktok", "account": {}}

    with pytest.raises(ChannelProfileError, match=r"account\.type"):
        load_channel_profile(write_channel(tmp_path, BRAND, channel, channel_dir="tiktok-acme"))


def test_credentials_inside_workspace_rejected_by_absolute_path(tmp_path):
    channel = {**CHANNEL, "credentials": str(tmp_path / "shared" / "tokens")}

    with pytest.raises(ChannelProfileError, match="credentials"):
        load_channel_profile(write_channel(tmp_path, BRAND, channel))


def test_all_problems_reported_together(tmp_path):
    channel = {**CHANNEL, "platform": "instagram"}
    del channel["language"]

    with pytest.raises(ChannelProfileError) as error:
        load_channel_profile(write_channel(tmp_path, BRAND, channel))

    assert "platform" in str(error.value)
    assert "language" in str(error.value)


def test_tiktok_account_type_of_wrong_type_is_reported(tmp_path):
    channel = {**CHANNEL, "id": "tiktok-acme", "platform": "tiktok", "account": {"type": ["x"]}}

    with pytest.raises(ChannelProfileError, match=r"account\.type"):
        load_channel_profile(write_channel(tmp_path, BRAND, channel, channel_dir="tiktok-acme"))


def test_extends_not_a_path_is_reported(tmp_path):
    channel = {**CHANNEL, "extends": ["../../brand.md"]}

    with pytest.raises(ChannelProfileError, match="extends"):
        load_channel_profile(write_channel(tmp_path, BRAND, channel))


def test_missing_channel_file_is_reported(tmp_path):
    with pytest.raises(ChannelProfileError, match="cannot read"):
        load_channel_profile(tmp_path / "brands" / "acme" / "channels" / "x" / "channel.md")


def test_loads_through_relative_path(tmp_path, monkeypatch):
    channel_md = write_channel(tmp_path, BRAND, CHANNEL)
    monkeypatch.chdir(channel_md.parent)

    assert load_channel_profile(Path("channel.md"))["id"] == "youtube-acme"


def test_channel_outside_layout_is_reported(tmp_path):
    channel_md = tmp_path / "youtube-acme" / "channel.md"
    write_markdown(channel_md, {**BRAND, **CHANNEL, "extends": None})

    with pytest.raises(ChannelProfileError, match="brands/<brand>/channels/<id>"):
        load_channel_profile(channel_md)


def test_directory_name_must_match_id(tmp_path):
    channel_md = write_channel(tmp_path, BRAND, CHANNEL, channel_dir="youtube-other")

    with pytest.raises(ChannelProfileError, match="directory name"):
        load_channel_profile(channel_md)


def test_faq_auto_approve_accepted(tmp_path):
    channel = {**CHANNEL, "auto_approve": {"replies": ["faq"]}}

    profile = load_channel_profile(write_channel(tmp_path, BRAND, channel))

    assert profile["auto_approve"]["replies"] == ["faq"]


@pytest.mark.parametrize(
    ("override", "field"),
    [
        ({"publish": {"tiktok_mode": "Inbox"}}, "publish.tiktok_mode"),
        ({"youtube": {"oauth_testing": "no"}}, "youtube.oauth_testing"),
    ],
)
def test_optional_publish_settings_validated(tmp_path, override, field):
    with pytest.raises(ChannelProfileError, match=field.replace(".", r"\.")):
        load_channel_profile(write_channel(tmp_path, BRAND, {**CHANNEL, **override}))


def test_fields_of_the_removed_production_flow_are_ignored(tmp_path):
    channel = {
        **CHANNEL,
        "voice": {"tts": "siri", "wps_measured": 0, "persona": "calm"},
        "providers": {"research": "yt-official", "local_measure": "no"},
    }

    profile = load_channel_profile(write_channel(tmp_path, BRAND, channel))

    assert profile["voice"]["persona"] == "calm"


def social_channel(platform, handle):
    channel_id = f"{platform}-{handle[1:]}"
    channel = {
        **{key: value for key, value in CHANNEL.items() if key != "account"},
        "id": channel_id,
        "platform": platform,
        "handle": handle,
        "credentials": f"~/.config/channel-manager/{channel_id}/",
    }
    return channel, channel_id


@pytest.mark.parametrize(
    ("platform", "handle"),
    [("bluesky", "@inner.bsky.social"), ("mastodon", "@inner@mastodon.social")],
)
def test_bluesky_and_mastodon_channels_load(tmp_path, platform, handle):
    channel, channel_id = social_channel(platform, handle)

    profile = load_channel_profile(write_channel(tmp_path, BRAND, channel, channel_id))

    assert (profile["platform"], profile["id"]) == (platform, channel_id)


@pytest.mark.parametrize(
    "handle",
    ["@inner", "@inner@localhost", "@inner@127.0.0.1", "@inner@host.example:8080", "@a@b@c.org"],
)
def test_a_mastodon_handle_names_a_plain_instance_domain(tmp_path, handle):
    channel, channel_id = social_channel("mastodon", handle)

    with pytest.raises(ChannelProfileError, match="instance"):
        load_channel_profile(write_channel(tmp_path, BRAND, channel, channel_id))


def test_mastodon_instance_is_read_from_the_handle():
    from channel_profile import mastodon_instance

    assert mastodon_instance("@inner@Mastodon.Social") == "mastodon.social"
