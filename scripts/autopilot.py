"""`/channel autopilot on|off`: a marked block of cron jobs that run Claude headless (design §5.1).

Each job first runs `channelsmith autopilot check` (which stops braked channels, §5.2) and then
`claude -p "/channelsmith:channel <job>"` in the workspace. Headless Claude has no terminal, so nothing it
runs can approve: approvals stay with the owner. The early comment pass runs every 15 minutes
but only starts Claude when a video reached +45 min or +4 h since going live.
"""

import json
import os
import shlex
import subprocess
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path

import yaml
from launcher import plugin_root_in_shell
from snapshot import format_instant, parse_instant

AUTOPILOT_ENV = "CHANNELSMITH_AUTOPILOT"
CRON_UNSAFE = ("\n", "\r", "%")
MARK_BEGIN = "# >>> channelsmith autopilot >>>"
MARK_END = "# <<< channelsmith autopilot <<<"
JOBS = (
    ("0 8 * * *", "daily", ""),
    ("0 */12 * * *", "snapshots", ""),
    ("5-59/15 * * * *", "early", "engage due --exit-code --claim"),
    ("0 9 * * 0", "weekly", ""),
    ("0 7 1 * *", "monthly", ""),
)
# A once-a-day job waits for a running one; the early pass just tries again 15 minutes later.
LOCK_WAIT_SECONDS = 3600
EARLY_PASSES = (
    ("early-45", timedelta(minutes=45), timedelta(hours=4)),
    ("early-4h", timedelta(hours=4), timedelta(hours=24)),
)
PASSES_FILE = Path("comments") / "passes.json"

Runner = Callable[..., subprocess.CompletedProcess]


def run_crontab(argv: list[str], input: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(argv, input=input, capture_output=True, text=True, check=False)


def cron_block(workspace: Path, plugin_root: Path) -> str:
    cli = 'uv run --quiet --project "$PLUGIN" python "$PLUGIN/scripts/channelsmith.py"'
    start = f"--start {shlex.quote(str(workspace))}"
    state = workspace / ".channelsmith"
    lock, log = (
        shlex.quote(str(state / "autopilot.lock")),
        shlex.quote(str(state / "autopilot.log")),
    )
    # cron's PATH is /usr/bin:/bin; uv and claude usually live elsewhere, so the installer's PATH goes in.
    lines = [MARK_BEGIN, f"PATH={os.environ.get('PATH', '/usr/bin:/bin')}"]
    for schedule, job, gate in JOBS:
        # The gate claims the pass, so it runs only once the lock is held: a busy lock claims nothing.
        claude = f"{AUTOPILOT_ENV}=1 claude -p {shlex.quote(f'/channelsmith:channel {job}')}"
        gated = f"{cli} {gate} {start} >/dev/null && {claude}" if gate else claude
        wait = "-n" if gate else f"-w {LOCK_WAIT_SECONDS}"
        steps = [
            f"export PLUGIN={plugin_root_in_shell(plugin_root)}",
            f"cd {shlex.quote(str(workspace))}",
            f"{cli} autopilot check {start} >/dev/null",
            f"flock {wait} {lock} sh -c {shlex.quote(gated)} >> {log} 2>&1",
        ]
        lines.append(f"{schedule} {' && '.join(steps)}")
    return "\n".join([*lines, MARK_END]) + "\n"


def install(workspace: Path, plugin_root: Path, *, runner: Runner = run_crontab) -> dict:
    """Write the autopilot block into the user's crontab, replacing an earlier one.

    Raises ValueError for a path cron would misread (a newline, a carriage return or `%`).
    """
    for path in (workspace, plugin_root, os.environ.get("PATH", "")):
        if any(char in str(path) for char in CRON_UNSAFE):
            raise ValueError(f"{path!r} has a character cron would misread (newline or %)")
    kept = without_block(read_crontab(runner))
    kept += "\n" if kept and not kept.endswith("\n") else ""
    write_crontab(kept + cron_block(workspace, plugin_root), runner)
    return {"jobs": len(JOBS), "workspace": str(workspace)}


def remove(*, runner: Runner = run_crontab) -> dict:
    write_crontab(without_block(read_crontab(runner)), runner)
    return {"jobs": 0}


def read_crontab(runner: Runner) -> str:
    result = runner(["crontab", "-l"])
    if result.returncode == 0:
        return result.stdout
    if "no crontab" in (result.stderr or ""):
        return ""
    raise OSError(f"crontab -l failed: {result.stderr.strip()}")


def write_crontab(text: str, runner: Runner) -> None:
    result = runner(["crontab", "-"], input=text)
    if result.returncode != 0:
        raise OSError(f"crontab - failed: {result.stderr.strip()}")


def without_block(text: str) -> str:
    if MARK_BEGIN not in text:
        return text
    before, rest = text.split(MARK_BEGIN, 1)
    if MARK_END not in rest:
        raise ValueError(
            "the crontab has a channelsmith block with no end marker: fix it with `crontab -e`"
        )
    return before + rest.split(MARK_END, 1)[1].lstrip("\n")


def early_passes_due(channel_dir: Path, *, now: datetime) -> list[dict]:
    """YouTube videos at +45 min or +4 h since going live whose pass has not run yet."""
    done = read_passes(channel_dir)
    due = []
    for path in sorted((channel_dir / "published").glob("*.yaml")):
        record = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if (
            record.get("platform") != "youtube"
            or record.get("status") != "published"
            or not record.get("go_live_at")
            or not record.get("video_id")
        ):
            continue
        age = now - parse_instant(str(record["go_live_at"]))
        for name, start, end in EARLY_PASSES:
            if start <= age < end and name not in done.get(str(record.get("video_id")), {}):
                due.append({"video_id": str(record["video_id"]), "pass": name})
    return due


def record_pass(channel_dir: Path, video_id: str, name: str, *, now: datetime) -> None:
    passes = read_passes(channel_dir)
    passes.setdefault(video_id, {})[name] = format_instant(now)
    path = channel_dir / PASSES_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(passes, indent=1), encoding="utf-8")


def read_passes(channel_dir: Path) -> dict:
    path = channel_dir / PASSES_FILE
    try:
        passes = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    except ValueError:
        return {}
    return passes if isinstance(passes, dict) else {}
