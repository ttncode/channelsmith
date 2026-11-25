from datetime import UTC, datetime

import pytest
from doctor import run_checks
from quota import record_usage
from workspace import add_brand, add_channel, init_workspace

NOW = datetime(2026, 11, 25, 9, tzinfo=UTC)


@pytest.fixture
def home(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    return home


def make_channel(tmp_path, platform="youtube"):
    root = tmp_path / "channels"
    init_workspace(root)
    add_brand(root, "acme")
    return add_channel(
        root, "acme", platform=platform, handle="@acme", language="en", presentation="faceless"
    )


ALL_TOOLS = ("yt-dlp", "ffmpeg", "ffprobe", "npx", "whisperx", "uv")


def run(channel_md, *, reachable=True, tools=ALL_TOOLS):
    return {
        check["name"]: check
        for check in run_checks(
            channel_md,
            now=NOW,
            reach=lambda url: reachable,
            which=lambda tool: f"/usr/bin/{tool}" if tool in tools else None,
        )
    }


def ready_credentials(home, channel_id="youtube-acme", *, mode=0o700, key=True):
    credentials = home / ".config" / "showrunner" / channel_id
    credentials.mkdir(parents=True)
    credentials.chmod(mode)
    if key:
        (credentials / "youtube-api-key").write_text("k\n", encoding="utf-8")
        (credentials / "youtube-api-key").chmod(0o600)
    return credentials


def test_all_green(tmp_path, home):
    channel_md = make_channel(tmp_path)
    ready_credentials(home)

    checks = run(channel_md)

    assert all(check["ok"] for check in checks.values()), checks
    assert checks["youtube-quota"]["detail"] == "10000 units left today"
    assert checks["youtube-search-quota"]["detail"] == "100 searches left today"


def test_missing_credentials_dir_has_one_fix(tmp_path, home):
    checks = run(make_channel(tmp_path))

    assert checks["credentials-dir"]["ok"] is False
    assert "mkdir -p -m 700" in checks["credentials-dir"]["fix"]


def test_group_readable_credentials_fails(tmp_path, home):
    channel_md = make_channel(tmp_path)
    credentials = ready_credentials(home, mode=0o750)

    check = run(channel_md)["credentials-private"]

    assert check["ok"] is False
    assert check["fix"] == f"chmod 700 {credentials}"


def test_no_api_key(tmp_path, home):
    channel_md = make_channel(tmp_path)
    ready_credentials(home, key=False)

    check = run(channel_md)["youtube-api-key"]

    assert check["ok"] is False
    assert "youtube-api-key" in check["fix"]


def test_transcript_tool_missing(tmp_path, home):
    channel_md = make_channel(tmp_path)
    ready_credentials(home)

    assert run(channel_md, tools=())["transcript-tool"]["ok"] is False


def test_tiktok_unreachable_names_vpn(tmp_path, home):
    channel_md = make_channel(tmp_path, platform="tiktok")
    ready_credentials(home, "tiktok-acme")

    check = run(channel_md, reachable=False)["tiktok-reachable"]

    assert check["ok"] is False
    assert "VPN" in check["fix"]


def test_youtube_channel_skips_tiktok_check(tmp_path, home):
    channel_md = make_channel(tmp_path)

    assert "tiktok-reachable" not in run(channel_md)


def test_invalid_profile_returns_only_profile_check(tmp_path, home):
    channel_md = make_channel(tmp_path)
    channel_md.write_text("not front matter\n", encoding="utf-8")

    checks = run(channel_md)

    assert list(checks) == ["profile"]
    assert checks["profile"]["ok"] is False


def test_spent_daily_units_fail_quota(tmp_path, home):
    channel_md = make_channel(tmp_path)
    ready_credentials(home)
    record_usage(tmp_path / "channels", bucket="data", units=10_000, now=NOW)

    checks = run(channel_md)

    assert checks["youtube-quota"]["ok"] is False
    assert "midnight Pacific" in checks["youtube-quota"]["fix"]
    assert checks["youtube-search-quota"]["ok"] is True


def test_spent_searches_fail_only_the_search_check(tmp_path, home):
    channel_md = make_channel(tmp_path)
    ready_credentials(home)
    record_usage(tmp_path / "channels", bucket="search", units=100, now=NOW)

    checks = run(channel_md)

    assert checks["youtube-search-quota"]["ok"] is False
    assert checks["youtube-quota"]["ok"] is True


def test_readable_key_file_fails(tmp_path, home):
    channel_md = make_channel(tmp_path)
    key_file = ready_credentials(home) / "youtube-api-key"
    key_file.chmod(0o644)

    check = run(channel_md)["youtube-api-key-private"]

    assert check["ok"] is False
    assert check["fix"] == f"chmod 600 {key_file}"


def test_relative_credentials_resolve_from_channel_dir(tmp_path, home, monkeypatch):
    channel_md = make_channel(tmp_path)
    text = channel_md.read_text(encoding="utf-8")
    channel_md.write_text(
        text.replace("~/.config/showrunner/youtube-acme/", "../../../../../home/keys"),
        encoding="utf-8",
    )
    monkeypatch.chdir(home)

    assert run(channel_md)["credentials-dir"]["detail"].endswith("is missing")
    assert str(tmp_path / "home" / "keys") in run(channel_md)["credentials-dir"]["fix"]


def test_faceless_channel_checks_render_tools(tmp_path, home):
    channel_md = make_channel(tmp_path)
    ready_credentials(home)

    checks = run(channel_md, tools=("yt-dlp", "ffmpeg", "ffprobe", "npx", "uv"))

    assert checks["tool-ffmpeg"]["ok"] is True
    assert checks["tool-whisperx"]["ok"] is False
    assert "pipx install whisperx" in checks["tool-whisperx"]["fix"]


def test_on_camera_channel_skips_render_tools(tmp_path, home):
    root = tmp_path / "channels"
    init_workspace(root)
    add_brand(root, "acme")
    channel_md = add_channel(
        root, "acme", platform="youtube", handle="@cam", language="en", presentation="on-camera"
    )

    assert not any(name.startswith("tool-") for name in run(channel_md))
