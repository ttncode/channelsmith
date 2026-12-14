import os
import stat
import subprocess

import pytest
from launcher import install_launcher, plugin_root_in_shell


def test_newest_version_folder_is_found_at_run_time(tmp_path):
    parent = tmp_path / "my plugins"
    for version in ("0.9.0", "0.10.0", "0.2.0"):
        (parent / version).mkdir(parents=True)

    word = plugin_root_in_shell(parent / "0.2.0")
    found = subprocess.run(
        ["sh", "-c", f"PLUGIN={word}; echo $PLUGIN"], capture_output=True, text=True, check=True
    )

    assert found.stdout.strip() == f"{parent}/0.10.0/"


def test_launcher_runs_the_cli_with_every_argument(tmp_path):
    plugin, tools = tmp_path / "plugin", tmp_path / "tools"
    plugin.mkdir()
    tools.mkdir()
    (tools / "uv").write_text('#!/bin/sh\nprintf "%s|" "$@"\n', encoding="utf-8")
    (tools / "uv").chmod(0o755)

    path = install_launcher(plugin, tmp_path / "bin")
    ran = subprocess.run(
        [path, "publish", "record", "two words"],
        capture_output=True,
        text=True,
        check=True,
        env={"PATH": f"{tools}:{os.environ['PATH']}"},
    )

    assert path.stat().st_mode & stat.S_IXUSR
    assert ran.stdout.endswith("/scripts/channelsmith.py|publish|record|two words|")


def test_launcher_replaces_itself_but_nobody_elses_file(tmp_path):
    install_launcher(tmp_path, tmp_path / "bin")
    install_launcher(tmp_path, tmp_path / "bin")
    (tmp_path / "bin" / "channelsmith").write_text("mine", encoding="utf-8")

    with pytest.raises(FileExistsError, match="not a channelsmith launcher"):
        install_launcher(tmp_path, tmp_path / "bin")
