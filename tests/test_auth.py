from datetime import UTC, datetime

from auth import last_auth, mcp_config, record_auth, youtube_auth_argv
from workspace import add_brand, add_channel, init_workspace

NOW = datetime(2026, 11, 25, 9, tzinfo=UTC)


def test_youtube_auth_argv(tmp_path):
    assert youtube_auth_argv(tmp_path) == [
        "yutu",
        "auth",
        "-c",
        str(tmp_path / "client_secret.json"),
        "-t",
        str(tmp_path / "youtube.token.json"),
    ]


def test_record_and_read_auth(tmp_path):
    record_auth(tmp_path, "youtube", NOW)

    assert last_auth(tmp_path, "youtube") == NOW
    assert last_auth(tmp_path, "tiktok") is None


def test_mcp_config_one_server_per_youtube_channel(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    root = tmp_path / "ws"
    init_workspace(root)
    add_brand(root, "acme")
    for platform in ("youtube", "tiktok"):
        add_channel(
            root, "acme", platform=platform, handle="@acme", language="en", presentation="faceless"
        )

    servers = mcp_config(root)["mcpServers"]

    assert list(servers) == ["yutu-youtube-acme"]
    assert servers["yutu-youtube-acme"]["args"] == ["mcp", "-m", "stdio"]
    assert servers["yutu-youtube-acme"]["env"]["YUTU_ROOT"] == "/"


def test_a_saved_secret_replaces_a_planted_link_and_leaves_its_target(tmp_path):
    from auth import save_secret

    target = tmp_path / "elsewhere.txt"
    target.write_text("keep")
    link = tmp_path / "credentials" / "bluesky.json"
    link.parent.mkdir()
    link.symlink_to(target)

    save_secret(link, {"app_password": "app-pass"})

    assert target.read_text() == "keep"
    assert not link.is_symlink() and link.stat().st_mode & 0o777 == 0o600


def test_a_saved_secret_makes_an_existing_shared_file_private(tmp_path):
    from auth import save_secret

    path = tmp_path / "mastodon.json"
    path.write_text("{}")
    path.chmod(0o644)

    save_secret(path, {"access_token": "t"})

    assert path.stat().st_mode & 0o777 == 0o600
