import json
import subprocess
from datetime import UTC, datetime

import pytest
from quota import record_usage, usage
from tools import ToolError
from youtube_publish import upload_video, video_insert_argv, yutu_env

from providers import ProviderError

NOW = datetime(2026, 11, 25, 9, tzinfo=UTC)
PACKAGE = {
    "title": "Trees talk",
    "description": "d",
    "tags": ["trees", "roots"],
    "category_id": 27,
    "privacy": "private",
    "publish_at": "2026-12-01T15:00:00Z",
    "made_for_kids": False,
    "ai_disclosure": True,
    "thumbnail": "thumb.png",
    "playlist_id": "PL1",
}


def test_env_uses_absolute_paths_under_root(tmp_path):
    env = yutu_env(tmp_path)

    assert env["YUTU_ROOT"] == "/"
    assert env["YUTU_CREDENTIAL"] == str(tmp_path / "client_secret.json")
    assert env["YUTU_CACHE_TOKEN"] == str(tmp_path / "youtube.token.json")


def test_insert_argv(tmp_path):
    final = tmp_path / "final.mp4"

    argv = video_insert_argv(final, PACKAGE)

    assert argv[:3] == ["yutu", "video", "insert"]
    pairs = dict(zip(argv[3::2], argv[4::2], strict=False))
    assert pairs["--file"] == str(final)
    assert pairs["--categoryId"] == "27"
    assert pairs["--privacy"] == "private"
    assert pairs["--publishAt"] == "2026-12-01T15:00:00Z"
    assert pairs["--tags"] == "trees,roots"
    assert pairs["--thumbnail"] == str(tmp_path / "thumb.png")
    assert pairs["--playlistId"] == "PL1"
    assert "--containsSyntheticMedia=true" in argv
    assert "--forKids=false" in argv
    assert argv[-3:] == ["--output", "json", "--yes"]


def test_insert_argv_without_optionals(tmp_path):
    package = {**PACKAGE, "publish_at": None, "thumbnail": None, "playlist_id": None}

    argv = video_insert_argv(tmp_path / "final.mp4", package)

    assert "--publishAt" not in argv and "--thumbnail" not in argv and "--playlistId" not in argv


def test_upload_parses_the_video_id_and_logs_quota(tmp_path):
    seen = {}

    def runner(argv):
        seen["argv"] = argv
        return subprocess.CompletedProcess(
            argv, 0, 'uploading…\n{"id": "abc123", "kind": "youtube#video"}', ""
        )

    result = upload_video(
        tmp_path / "final.mp4",
        PACKAGE,
        credentials_dir=tmp_path,
        workspace=tmp_path,
        runner=runner,
        now=NOW,
    )

    assert result == {"video_id": "abc123", "url": "https://youtu.be/abc123"}
    assert usage(tmp_path, bucket="upload", now=NOW) == 1


def test_upload_without_json_names_auth(tmp_path):
    def runner(argv):
        return subprocess.CompletedProcess(argv, 0, "Go to the following link in your browser", "")

    with pytest.raises(ToolError, match="auth youtube"):
        upload_video(
            tmp_path / "final.mp4",
            PACKAGE,
            credentials_dir=tmp_path,
            workspace=tmp_path,
            runner=runner,
            now=NOW,
        )


def test_upload_bucket_spent_refuses_before_calling(tmp_path):
    record_usage(tmp_path, bucket="upload", units=100, now=NOW)
    calls = []

    with pytest.raises(ProviderError, match="100 uploads"):
        upload_video(
            tmp_path / "f.mp4",
            PACKAGE,
            credentials_dir=tmp_path,
            workspace=tmp_path,
            runner=lambda argv: calls.append(argv),
            now=NOW,
        )
    assert calls == []


def test_failed_yutu_names_auth(tmp_path):
    def runner(argv):
        return subprocess.CompletedProcess(argv, 1, "", "token expired")

    with pytest.raises(ToolError, match="auth youtube"):
        upload_video(
            tmp_path / "f.mp4",
            PACKAGE,
            credentials_dir=tmp_path,
            workspace=tmp_path,
            runner=runner,
            now=NOW,
        )


def test_default_runner_closes_stdin(monkeypatch):
    import tools

    seen = {}

    def fake_run(argv, **kwargs):
        seen.update(kwargs)
        return subprocess.CompletedProcess(argv, 0, json.dumps({}), "")

    monkeypatch.setattr(tools.subprocess, "run", fake_run)

    tools.run_tool(["x"], step="probe")

    assert seen["stdin"] is subprocess.DEVNULL


def test_output_with_text_around_the_json(tmp_path):
    def runner(argv):
        return subprocess.CompletedProcess(argv, 0, 'progress {50%}\n{"id": "x1"}\ndone {ok}', "")

    result = upload_video(
        tmp_path / "f.mp4",
        {**PACKAGE, "thumbnail": None, "playlist_id": None},
        credentials_dir=tmp_path,
        workspace=tmp_path,
        runner=runner,
        now=NOW,
    )

    assert result["video_id"] == "x1"


def test_thumbnail_and_playlist_count_against_data_quota(tmp_path):
    upload_video(
        tmp_path / "f.mp4",
        PACKAGE,
        credentials_dir=tmp_path,
        workspace=tmp_path,
        runner=lambda argv: subprocess.CompletedProcess(argv, 0, '{"id": "v"}', ""),
        now=NOW,
    )

    assert usage(tmp_path, bucket="data", now=NOW) == 100


def test_env_reaches_the_real_subprocess(monkeypatch):
    import tools

    seen = {}

    def fake_run(argv, **kwargs):
        seen.update(kwargs)
        return subprocess.CompletedProcess(argv, 0, "", "")

    monkeypatch.setattr(tools.subprocess, "run", fake_run)

    tools.run_tool(["x"], step="probe", env={"YUTU_ROOT": "/"})

    assert seen["env"]["YUTU_ROOT"] == "/"
    assert "PATH" in seen["env"]
