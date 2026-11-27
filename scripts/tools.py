"""One adapter per external tool: build the argv, run it, turn failure into ToolError.

Commands are argv lists, never shell strings: values from owner files and platform data
never reach a shell.
"""

import json
import os
import subprocess
from collections.abc import Callable
from pathlib import Path

Runner = Callable[[list[str]], subprocess.CompletedProcess]
# Pinned so a new release never runs unreviewed on the owner's machine (supply chain).
HYPERFRAMES = "hyperframes@0.9.94"
STEP_TIMEOUT_SECONDS = 3600


class ToolError(RuntimeError):
    """An external tool is missing or exited non-zero."""


def run_tool(
    argv: list[str],
    *,
    step: str,
    runner: Runner | None = None,
    cwd: Path | None = None,
    output: str = "stdout",
    ok_codes: tuple[int, ...] = (0,),
    env: dict[str, str] | None = None,
) -> str:
    """Run `argv`; return its stdout (or stderr, for tools such as ffmpeg's meters).

    `ok_codes` lists exit codes that still carry a usable report (e.g. a failing `check`).
    Raises ToolError naming `step` and the last stderr line.
    """
    run = runner or (lambda command: default_runner(command, cwd, env))
    try:
        completed = run(argv)
    except FileNotFoundError:
        raise ToolError(f"{step}: {argv[0]} is not installed") from None
    except subprocess.TimeoutExpired:
        raise ToolError(f"{step}: timed out after {STEP_TIMEOUT_SECONDS} s") from None

    if completed.returncode not in ok_codes:
        last_line = (completed.stderr or "").strip().splitlines()[-1:] or [""]
        raise ToolError(f"{step}: {argv[0]} exit {completed.returncode}: {last_line[0]}")
    return (completed.stderr if output == "stderr" else completed.stdout) or ""


def default_runner(
    argv: list[str], cwd: Path | None, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess:
    """stdin is closed: a tool that falls back to asking the user fails instead of hanging."""
    return subprocess.run(
        argv,
        capture_output=True,
        text=True,
        cwd=cwd,
        check=False,
        timeout=STEP_TIMEOUT_SECONDS,
        stdin=subprocess.DEVNULL,
        env={**os.environ, **env} if env else None,
    )


def yt_dlp_subtitles_argv(url: str, language: str, out_dir: Path) -> list[str]:
    """Timed subtitles as json3, the creator's when there are some, else automatic; no media."""
    return [
        "yt-dlp",
        "--skip-download",
        "--write-subs",
        "--write-auto-subs",
        "--sub-langs",
        language,
        "--sub-format",
        "json3",
        "-o",
        str(out_dir / "%(id)s.%(ext)s"),
        url,
    ]


def whisperx_argv(audio: Path, language: str, out_dir: Path) -> list[str]:
    """Word-level transcription on CPU; writes `<out_dir>/<audio stem>.json`."""
    return [
        "whisperx",
        str(audio),
        "--model",
        "small",
        "--language",
        language,
        "--device",
        "cpu",
        "--compute_type",
        "int8",
        # The default pyannote VAD checkpoint is refused by torch.load(weights_only=True), torch 2.6+.
        "--vad_method",
        "silero",
        "--output_format",
        "json",
        "--output_dir",
        str(out_dir),
    ]


def hyperframes_argv(*args: str) -> list[str]:
    return ["npx", "--yes", HYPERFRAMES, *args]


def ffmpeg_argv(*args: str) -> list[str]:
    return ["ffmpeg", "-hide_banner", "-y", *args]


def ffprobe_json(path: Path, runner: Runner | None = None) -> dict:
    """ffprobe's streams and format for `path` as JSON."""
    argv = ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)]
    return json.loads(run_tool(argv, step="probe", runner=runner))
