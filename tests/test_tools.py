import subprocess

import pytest
from tools import (
    ToolError,
    ffmpeg_argv,
    hyperframes_argv,
    run_tool,
    whisperx_argv,
    yt_dlp_subtitles_argv,
)


def completed(argv, code=0, stdout="", stderr=""):
    return subprocess.CompletedProcess(argv, code, stdout, stderr)


def test_yt_dlp_argv(tmp_path):
    assert yt_dlp_subtitles_argv("https://youtu.be/abc", "en", tmp_path) == [
        "yt-dlp",
        "--skip-download",
        "--write-subs",
        "--write-auto-subs",
        "--sub-langs",
        "en",
        "--sub-format",
        "json3",
        "-o",
        str(tmp_path / "%(id)s.%(ext)s"),
        "https://youtu.be/abc",
    ]


def test_whisperx_argv(tmp_path):
    assert whisperx_argv(tmp_path / "voice.wav", "en", tmp_path) == [
        "whisperx",
        str(tmp_path / "voice.wav"),
        "--model",
        "small",
        "--language",
        "en",
        "--device",
        "cpu",
        "--compute_type",
        "int8",
        "--vad_method",
        "silero",
        "--output_format",
        "json",
        "--output_dir",
        str(tmp_path),
    ]


def test_hyperframes_and_ffmpeg_argv():
    assert hyperframes_argv("check", "dir", "--json") == [
        "npx",
        "--yes",
        "hyperframes@0.9.94",
        "check",
        "dir",
        "--json",
    ]
    assert ffmpeg_argv("-i", "a.wav") == ["ffmpeg", "-hide_banner", "-y", "-i", "a.wav"]


def test_run_tool_returns_stdout():
    assert run_tool(["x"], step="probe", runner=lambda argv: completed(argv, stdout="ok")) == "ok"


def test_failing_tool_names_step_and_stderr():
    with pytest.raises(ToolError, match=r"render.*exit 1.*disk full"):
        run_tool(
            ["x"], step="render", runner=lambda argv: completed(argv, 1, stderr="warn\ndisk full\n")
        )


def test_missing_binary_is_tool_error():
    with pytest.raises(ToolError, match="not installed"):
        run_tool(["definitely-not-a-real-binary-xyz"], step="probe")


def test_yt_dlp_asks_for_creator_and_auto_subtitles(tmp_path):
    argv = yt_dlp_subtitles_argv("u", "en", tmp_path)

    assert "--write-subs" in argv and "--write-auto-subs" in argv


def test_hyperframes_is_pinned():
    assert hyperframes_argv("check")[:3] == ["npx", "--yes", "hyperframes@0.9.94"]


def test_timeout_is_tool_error():
    def hang(argv):
        raise subprocess.TimeoutExpired(argv, 5)

    with pytest.raises(ToolError, match="render: timed out"):
        run_tool(["x"], step="render", runner=hang)
