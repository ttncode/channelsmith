import subprocess
from datetime import UTC, datetime, timedelta

import pytest
import yaml
from autopilot import (
    MARK_BEGIN,
    MARK_END,
    cron_block,
    early_passes_due,
    install,
    record_pass,
    remove,
)

NOW = datetime(2026, 11, 25, 9, tzinfo=UTC)


class FakeCrontab:
    def __init__(self, existing="", missing=False):
        self.text, self.missing, self.calls = existing, missing, []

    def __call__(self, argv, input=None):
        self.calls.append(argv)
        if argv == ["crontab", "-l"]:
            if self.missing:
                return subprocess.CompletedProcess(argv, 1, "", "no crontab for owner")
            return subprocess.CompletedProcess(argv, 0, self.text, "")
        self.text = input
        return subprocess.CompletedProcess(argv, 0, "", "")


def test_block_has_every_job_and_quotes_paths(tmp_path):
    block = cron_block(tmp_path / "my channels", tmp_path / "plugin")

    assert block.startswith(MARK_BEGIN) and block.rstrip().endswith(MARK_END)
    for schedule, job in (
        ("0 8 * * *", "daily"),
        ("0 */12 * * *", "snapshots"),
        ("5-59/15 * * * *", "early"),
        ("0 9 * * 0", "weekly"),
        ("0 7 1 * *", "monthly"),
    ):
        line = next(line for line in block.splitlines() if line.startswith(schedule))
        assert f"/channelsmith:channel {job}" in line
        assert "autopilot check" in line
    assert f"'{tmp_path / 'my channels'}'" in block
    assert "engage due --exit-code" in next(line for line in block.splitlines() if "early" in line)


def test_install_keeps_other_lines_and_replaces_its_block(tmp_path):
    crontab = FakeCrontab("MAILTO=me\n0 1 * * * backup\n")

    install(tmp_path, tmp_path / "plugin", runner=crontab)
    install(tmp_path, tmp_path / "plugin", runner=crontab)

    assert crontab.text.count(MARK_BEGIN) == 1
    assert crontab.text.startswith("MAILTO=me\n0 1 * * * backup\n")


def test_install_without_a_crontab_yet(tmp_path):
    crontab = FakeCrontab(missing=True)

    assert install(tmp_path, tmp_path / "plugin", runner=crontab)["jobs"] == 5
    assert MARK_BEGIN in crontab.text


def test_remove_leaves_the_rest(tmp_path):
    crontab = FakeCrontab("0 1 * * * backup\n")
    install(tmp_path, tmp_path / "plugin", runner=crontab)

    remove(runner=crontab)

    assert crontab.text == "0 1 * * * backup\n"


def test_crontab_failure_is_reported():
    def broken(argv, input=None):
        return subprocess.CompletedProcess(argv, 2, "", "permission denied")

    with pytest.raises(OSError, match="permission denied"):
        remove(runner=broken)


def publish(channel_dir, video_id, go_live, platform="youtube"):
    folder = channel_dir / "published"
    folder.mkdir(parents=True, exist_ok=True)
    record = {
        "idea_id": f"2026-11-25-{video_id.lower()}",
        "platform": platform,
        "status": "published",
        "video_id": video_id,
        "go_live_at": go_live,
    }
    (folder / f"{video_id}.yaml").write_text(yaml.safe_dump(record), encoding="utf-8")


def test_early_passes_due_once_each(tmp_path):
    publish(tmp_path, "vid00000045", (NOW - timedelta(minutes=50)).isoformat())
    publish(tmp_path, "vid0000004h", (NOW - timedelta(hours=5)).isoformat())
    publish(tmp_path, "vid00000new", (NOW - timedelta(minutes=10)).isoformat())
    publish(tmp_path, "vid00000old", (NOW - timedelta(days=3)).isoformat())

    due = early_passes_due(tmp_path, now=NOW)

    assert due == [
        {"video_id": "vid00000045", "pass": "early-45"},
        {"video_id": "vid0000004h", "pass": "early-4h"},
    ]
    record_pass(tmp_path, "vid00000045", "early-45", now=NOW)
    assert early_passes_due(tmp_path, now=NOW) == [{"video_id": "vid0000004h", "pass": "early-4h"}]


def test_missing_end_marker_is_refused_not_truncated(tmp_path):
    crontab = FakeCrontab(f"a\n{MARK_BEGIN}\nx\n0 1 * * * keepme\n")

    with pytest.raises(ValueError, match="end marker"):
        install(tmp_path, tmp_path / "plugin", runner=crontab)
    assert "keepme" in crontab.text


def test_last_line_without_newline_is_kept(tmp_path):
    crontab = FakeCrontab("0 1 * * * backup")

    install(tmp_path, tmp_path / "plugin", runner=crontab)

    assert crontab.text.startswith("0 1 * * * backup\n")


@pytest.mark.parametrize("bad", ["a\n* * * * * touch /tmp/pwned #", "100%done", "a\rb"])
def test_paths_cron_would_misread_are_refused(tmp_path, bad):
    with pytest.raises(ValueError, match="cron"):
        install(tmp_path / bad, tmp_path / "plugin", runner=FakeCrontab())


def test_block_sets_path_lock_log_and_the_autopilot_flag(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", "/home/o/.local/bin:/usr/bin")

    block = cron_block(tmp_path, tmp_path / "plugin")

    assert "PATH=/home/o/.local/bin:/usr/bin" in block.splitlines()
    job = next(line for line in block.splitlines() if ":channel daily" in line)
    assert (
        "flock -w 3600" in job
        and "CHANNELSMITH_AUTOPILOT=1 claude -p" in job
        and "autopilot.log 2>&1" in job
    )
    assert "engage due --exit-code --claim" in block


def test_due_needs_a_video_id_and_survives_a_corrupt_passes_file(tmp_path):
    folder = tmp_path / "published"
    folder.mkdir()
    (folder / "x.yaml").write_text(
        yaml.safe_dump(
            {
                "platform": "youtube",
                "status": "published",
                "go_live_at": (NOW - timedelta(minutes=50)).isoformat(),
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / "comments").mkdir()
    (tmp_path / "comments" / "passes.json").write_text("{oops", encoding="utf-8")

    assert early_passes_due(tmp_path, now=NOW) == []


def test_every_cron_line_runs_the_cli_file_that_exists():
    from pathlib import Path

    plugin_root = Path(__file__).resolve().parent.parent
    block = cron_block(plugin_root / "channels", plugin_root)
    cli = plugin_root / "scripts" / "channelsmith.py"
    jobs = [line for line in block.splitlines() if "claude -p" in line]

    assert cli.is_file()
    assert jobs and all(f"PLUGIN={plugin_root}" in line for line in jobs)
