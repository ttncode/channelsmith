import pytest
import yaml
from channel_profile import ChannelProfileError, load_channel_profile
from workspace import (
    CHANNEL_DIRS,
    add_brand,
    add_channel,
    init_workspace,
    resolve_channels,
    use_channel,
)


@pytest.fixture
def root(tmp_path):
    init_workspace(tmp_path)
    add_brand(tmp_path, "acme")
    return tmp_path


def add_acme_channel(root, **answers):
    answers = {
        "platform": "youtube",
        "handle": "@acme",
        "language": "en",
        "presentation": "faceless",
        **answers,
    }
    return add_channel(root, "acme", **answers)


def read_config(root):
    return yaml.safe_load((root / ".channel-manager" / "config.yaml").read_text())


def test_layout_created(root):
    channel_md = add_acme_channel(root)

    assert (root / "shared").is_dir()
    assert channel_md == root / "brands" / "acme" / "channels" / "youtube-acme" / "channel.md"
    assert all((channel_md.parent / name).is_dir() for name in CHANNEL_DIRS)
    assert load_channel_profile(channel_md)["id"] == "youtube-acme"


def test_handle_without_at_normalised(root):
    profile = load_channel_profile(add_acme_channel(root, handle="acme"))

    assert profile["handle"] == "@acme"
    assert profile["id"] == "youtube-acme"


def test_tiktok_channel_gets_personal_account(root):
    channel_md = add_acme_channel(root, platform="tiktok", language="vi", presentation="on-camera")

    profile = load_channel_profile(channel_md)

    assert profile["account"] == {"type": "personal"}
    assert profile["credentials"] == "~/.config/channel-manager/tiktok-acme/"


def test_init_does_not_overwrite_config(root):
    (root / ".channel-manager" / "config.yaml").write_text("timezone: UTC\n")

    init_workspace(root)

    assert read_config(root) == {"timezone": "UTC"}


def test_add_channel_twice_raises(root):
    add_acme_channel(root)

    with pytest.raises(FileExistsError):
        add_acme_channel(root)


def test_add_channel_invalid_writes_nothing(root):
    with pytest.raises(ChannelProfileError, match="presentation"):
        add_acme_channel(root, presentation="vlog")

    assert not (root / "brands" / "acme" / "channels" / "youtube-acme").exists()


def test_resolve_from_channel_subdir(root):
    channel_md = add_acme_channel(root)

    assert resolve_channels(channel_md.parent / "research") == [channel_md]


def test_resolve_from_file_path(root):
    channel_md = add_acme_channel(root)

    assert resolve_channels(channel_md) == [channel_md]


def test_resolve_brand_dir_returns_sorted_channels(root):
    youtube = add_acme_channel(root)
    tiktok = add_acme_channel(root, platform="tiktok")

    assert resolve_channels(root / "brands" / "acme") == [tiktok, youtube]


def test_resolve_root_uses_default(root):
    channel_md = add_acme_channel(root)
    use_channel(root, "youtube-acme")

    assert resolve_channels(root) == [channel_md]


def test_resolve_root_without_default_is_empty(root):
    add_acme_channel(root)

    assert resolve_channels(root) == []


def test_resolve_outside_workspace_raises(tmp_path):
    with pytest.raises(LookupError):
        resolve_channels(tmp_path)


def test_stale_default_raises(root):
    (root / ".channel-manager" / "config.yaml").write_text("default_channel: youtube-gone\n")

    with pytest.raises(LookupError, match="youtube-gone"):
        resolve_channels(root)


def test_use_channel_keeps_other_keys(root):
    add_acme_channel(root)
    (root / ".channel-manager" / "config.yaml").write_text("timezone: UTC\n")

    use_channel(root, "youtube-acme")

    assert read_config(root) == {"timezone": "UTC", "default_channel": "youtube-acme"}


def test_use_unknown_channel_raises(root):
    before = read_config(root)

    with pytest.raises(LookupError, match="nope"):
        use_channel(root, "nope")

    assert read_config(root) == before


def test_add_brand_keeps_existing(root):
    brand_md = root / "brands" / "acme" / "brand.md"
    brand_md.write_text("---\nnotify: slack\n---\nmine\n")

    add_brand(root, "acme")

    assert brand_md.read_text() == "---\nnotify: slack\n---\nmine\n"


@pytest.mark.parametrize("brand", ["../escape", "a/b", "..", ""])
def test_brand_must_be_one_directory_name(root, brand):
    with pytest.raises(ValueError, match="brand"):
        add_brand(root, brand)

    assert not (root.parent / "escape").exists()


def test_add_channel_unknown_brand_is_reported(root):
    with pytest.raises(LookupError, match="nope"):
        add_channel(
            root, "nope", platform="youtube", handle="@a", language="en", presentation="faceless"
        )


def test_nearest_channel_wins_over_default(root):
    youtube = add_acme_channel(root)
    add_acme_channel(root, platform="tiktok")
    use_channel(root, "tiktok-acme")

    assert resolve_channels(youtube.parent / "research") == [youtube]


@pytest.mark.parametrize("channel_id", ["*", "youtube-*", "?outube-acme"])
def test_use_channel_takes_exact_id_only(root, channel_id):
    add_acme_channel(root)

    with pytest.raises(LookupError):
        use_channel(root, channel_id)


def test_duplicate_channel_id_across_brands_is_reported(root):
    add_acme_channel(root)
    add_brand(root, "other")
    add_channel(
        root, "other", platform="youtube", handle="@acme", language="en", presentation="faceless"
    )

    with pytest.raises(LookupError, match="more than one"):
        use_channel(root, "youtube-acme")


def test_a_social_channel_has_no_video_account_settings():
    from workspace import build_channel_front_matter

    front = build_channel_front_matter("bluesky", "@inner.bsky.social", "en", "faceless")

    assert front["id"] == "bluesky-inner.bsky.social"
    assert "account" not in front
