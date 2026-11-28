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


ALL_TOOLS = ("yt-dlp", "ffmpeg", "ffprobe", "yutu")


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


def ready_credentials(home, channel_id="youtube-acme", *, mode=0o700, key=True, oauth=True):
    from auth import record_auth

    credentials = home / ".config" / "channel-manager" / channel_id
    credentials.mkdir(parents=True)
    credentials.chmod(mode)
    if key:
        (credentials / "youtube-api-key").write_text("k\n", encoding="utf-8")
        (credentials / "youtube-api-key").chmod(0o600)
    if oauth:
        (credentials / "client_secret.json").write_text("{}", encoding="utf-8")
        (credentials / "youtube.token.json").write_text("{}", encoding="utf-8")
        for name in ("client_secret.json", "youtube.token.json"):
            (credentials / name).chmod(0o600)
        record_auth(credentials, "youtube", NOW)
    return credentials


def test_all_green(tmp_path, home, monkeypatch):
    import doctor

    channel_md = make_channel(tmp_path)
    ready_credentials(home)
    monkeypatch.setattr(doctor, "probe_write", sandbox_refuses)

    checks = run(channel_md)

    assert all(check["ok"] for check in checks.values()), checks
    assert checks["youtube-quota"]["detail"] == "10000 units left today"
    assert checks["youtube-search-quota"]["detail"] == "100 searches left today"


def sandbox_refuses(directory):
    return False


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
        text.replace("~/.config/channel-manager/youtube-acme/", "../../../../../home/keys"),
        encoding="utf-8",
    )
    monkeypatch.chdir(home)

    assert run(channel_md)["credentials-dir"]["detail"].endswith("is missing")
    assert str(tmp_path / "home" / "keys") in run(channel_md)["credentials-dir"]["fix"]


@pytest.mark.parametrize("presentation", ["faceless", "on-camera"])
def test_every_channel_checks_ffprobe(tmp_path, home, presentation):
    root = tmp_path / "channels"
    init_workspace(root)
    add_brand(root, "acme")
    channel_md = add_channel(
        root, "acme", platform="youtube", handle="@a", language="en", presentation=presentation
    )

    checks = run(channel_md, tools=("yt-dlp",))

    assert checks["tool-ffprobe"]["ok"] is False
    assert "ffprobe ships with it" in checks["tool-ffprobe"]["fix"]
    assert "tool-ffmpeg" not in checks
    assert "tool-whisperx" not in checks


def test_tiktok_channel_also_checks_ffmpeg_for_the_cover(tmp_path, home):
    checks = run(make_channel(tmp_path, platform="tiktok"), tools=("ffprobe",))

    assert checks["tool-ffmpeg"]["ok"] is False


def test_youtube_oauth_needs_reauth_after_7_days(tmp_path, home):
    from datetime import timedelta

    from auth import record_auth

    channel_md = make_channel(tmp_path)
    credentials = ready_credentials(home, oauth=False)
    (credentials / "client_secret.json").write_text("{}", encoding="utf-8")
    (credentials / "youtube.token.json").write_text("{}", encoding="utf-8")
    record_auth(credentials, "youtube", NOW - timedelta(days=8))

    check = run(channel_md, tools=(*ALL_TOOLS, "yutu"))["youtube-oauth"]

    assert check["ok"] is False
    assert "auth youtube" in check["fix"]


def test_youtube_oauth_fresh(tmp_path, home):

    channel_md = make_channel(tmp_path)
    ready_credentials(home)

    checks = run(channel_md, tools=(*ALL_TOOLS, "yutu"))

    assert checks["youtube-oauth"]["ok"] is True
    assert checks["tool-yutu"]["ok"] is True


def test_youtube_oauth_without_files(tmp_path, home):
    channel_md = make_channel(tmp_path)
    ready_credentials(home, oauth=False)

    assert "client_secret.json" in run(channel_md)["youtube-oauth"]["fix"]


def tiktok_inbox_channel(tmp_path, home):
    channel_md = make_channel(tmp_path, platform="tiktok")
    text = channel_md.read_text(encoding="utf-8").replace(
        "credentials:", "publish:\n  tiktok_mode: inbox\ncredentials:"
    )
    channel_md.write_text(text, encoding="utf-8")
    return channel_md, ready_credentials(home, "tiktok-acme")


@pytest.mark.parametrize(
    ("token", "ok"),
    [
        (None, False),
        ('{"refresh_expires_at": "2026-01-01T00:00:00+00:00"}', False),
        ('{"refresh_expires_at": "2027-01-01T00:00:00+00:00"}', True),
        ("not json", False),
    ],
)
def test_tiktok_token_states(tmp_path, home, token, ok):
    channel_md, credentials = tiktok_inbox_channel(tmp_path, home)
    (credentials / "tiktok-app.json").write_text("{}", encoding="utf-8")
    if token is not None:
        (credentials / "tiktok-token.json").write_text(token, encoding="utf-8")

    assert run(channel_md)["tiktok-token"]["ok"] is ok


def test_tiktok_app_file_checked_in_inbox_mode(tmp_path, home):
    channel_md, _ = tiktok_inbox_channel(tmp_path, home)

    assert run(channel_md)["tiktok-app"]["ok"] is False


def test_verified_google_app_never_needs_weekly_sign_in(tmp_path, home):
    from datetime import timedelta

    from auth import record_auth

    channel_md = make_channel(tmp_path)
    text = channel_md.read_text(encoding="utf-8").replace(
        "credentials:", "youtube:\n  oauth_testing: false\ncredentials:"
    )
    channel_md.write_text(text, encoding="utf-8")
    credentials = ready_credentials(home)
    record_auth(credentials, "youtube", NOW - timedelta(days=30))

    assert run(channel_md)["youtube-oauth"]["ok"] is True


def test_readable_oauth_files_fail(tmp_path, home):
    channel_md = make_channel(tmp_path)
    credentials = ready_credentials(home)
    (credentials / "youtube.token.json").chmod(0o644)

    assert run(channel_md)["oauth-files-private"]["ok"] is False


def test_writable_decisions_dir_fails_with_the_exact_sandbox_rule(tmp_path, home):
    channel_md = make_channel(tmp_path)

    checks = run(channel_md)

    from approval_queue import decisions_root

    decisions = decisions_root()
    assert checks["decisions-protected"]["ok"] is False
    assert str(decisions) in checks["decisions-protected"]["fix"]
    assert f"Edit(/{decisions}/**)" in checks["decisions-protected"]["fix"]
    assert list(decisions.iterdir()) == []


def test_decisions_dir_the_agent_cannot_write_passes(tmp_path, home, monkeypatch):
    import doctor

    channel_md = make_channel(tmp_path)

    def refused(directory):
        return False

    monkeypatch.setattr(doctor, "probe_write", refused)

    assert run(channel_md)["decisions-protected"]["ok"] is True


def test_only_a_refused_write_counts_as_protected(tmp_path, home, monkeypatch):
    import doctor

    channel_md = make_channel(tmp_path)

    def disk_full(directory):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(doctor, "probe_write", disk_full)

    check = run(channel_md)["decisions-protected"]
    assert check["ok"] is False
    assert "No space left" in check["detail"]


@pytest.mark.parametrize(
    "refusal",
    [
        OSError(30, "Read-only file system"),
        OSError(1, "Operation not permitted"),
        PermissionError(13, "Permission denied"),
    ],
)
def test_every_kind_of_write_refusal_counts_as_protected(tmp_path, home, monkeypatch, refusal):
    from pathlib import Path

    channel_md = make_channel(tmp_path)

    def refused(self, *args, **kwargs):
        raise refusal

    monkeypatch.setattr(Path, "write_text", refused)

    check = run(channel_md)["decisions-protected"]
    assert check["ok"] is True
    assert "not writable" in check["detail"]


def test_a_refused_chmod_alone_does_not_count_as_protected(tmp_path, home, monkeypatch):
    from pathlib import Path

    channel_md = make_channel(tmp_path)

    def read_only_parent(self, mode):
        raise OSError(30, "Read-only file system")

    monkeypatch.setattr(Path, "chmod", read_only_parent)

    assert run(channel_md)["decisions-protected"]["ok"] is False


def test_a_probe_that_was_written_counts_as_writable_even_if_it_cannot_be_removed(
    tmp_path, home, monkeypatch
):
    from pathlib import Path

    channel_md = make_channel(tmp_path)

    def stuck(self, missing_ok=False):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(Path, "unlink", stuck)

    assert run(channel_md)["decisions-protected"]["ok"] is False


def test_a_pass_still_names_the_settings_entries(tmp_path, home, monkeypatch):
    import doctor

    channel_md = make_channel(tmp_path)
    monkeypatch.setattr(doctor, "probe_write", sandbox_refuses)

    detail = run(channel_md)["decisions-protected"]["detail"]
    assert "not writable" in detail and "denyWrite" in detail and "Edit(" in detail


@pytest.mark.parametrize("platform", ["bluesky", "mastodon"])
def test_a_social_channel_needs_its_saved_sign_in(tmp_path, home, platform):
    handle = {"bluesky": "@acme.bsky.social", "mastodon": "@acme@mastodon.social"}[platform]
    root = tmp_path / "channels"
    init_workspace(root)
    add_brand(root, "acme")
    channel_md = add_channel(
        root, "acme", platform=platform, handle=handle, language="en", presentation="faceless"
    )
    credentials = home / ".config" / "channel-manager" / f"{platform}-{handle[1:]}"
    credentials.mkdir(parents=True, mode=0o700)

    missing = run(channel_md)[f"{platform}-sign-in"]
    secret = credentials / f"{platform}.json"
    secret.write_text('{"handle": "h", "app_password": "p", "instance": "i", "access_token": "t"}')
    secret.chmod(0o644)
    shared = run(channel_md)[f"{platform}-sign-in"]
    secret.chmod(0o600)
    checks = run(channel_md, tools=())

    assert not missing["ok"] and f"channel-manager auth {platform}" in missing["fix"]
    assert not shared["ok"] and "chmod 600" in shared["fix"]
    assert checks[f"{platform}-sign-in"]["ok"]
    assert "tool-ffprobe" not in checks and "tool-yutu" not in checks


@pytest.mark.parametrize("saved", ["", "{}", '{"handle": "acme.bsky.social"}'])
def test_an_unreadable_social_sign_in_fails(tmp_path, home, saved):
    root = tmp_path / "channels"
    init_workspace(root)
    add_brand(root, "acme")
    channel_md = add_channel(
        root,
        "acme",
        platform="bluesky",
        handle="@acme.bsky.social",
        language="en",
        presentation="faceless",
    )
    credentials = home / ".config" / "channel-manager" / "bluesky-acme.bsky.social"
    credentials.mkdir(parents=True, mode=0o700)
    (credentials / "bluesky.json").write_text(saved)
    (credentials / "bluesky.json").chmod(0o600)

    checks = run(channel_md, tools=())

    assert not checks["bluesky-sign-in"]["ok"]
    assert "transcript-tool" not in checks
