import json
import re
import shutil
import subprocess
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
OLD_NAME = re.compile(r"channel[-_ ]?manager", re.IGNORECASE)
# A line that tells how the plugin was renamed, and the README's upgrade steps, name the old one.
RENAMED = re.compile(r"\brenamed\b", re.IGNORECASE)
UPGRADE_SECTION = "## Upgrading from"


def test_manifest_names_the_plugin_its_version_author_and_license():
    manifest = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text())
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]

    assert manifest["name"] == project["name"] == "channelsmith"
    assert manifest["version"] == project["version"] == "0.1.0"
    assert manifest["author"]["name"] == "ttncode"
    assert manifest["license"] == "MIT"
    assert (ROOT / "LICENSE").read_text().startswith("MIT License")
    assert (ROOT / "README.md").is_file()


def test_the_marketplace_lists_the_plugin_from_its_own_repo():
    manifest = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text())
    marketplace = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text())

    [plugin] = marketplace["plugins"]
    assert plugin["name"] == "channelsmith"
    assert plugin["source"] == "./"
    assert marketplace["owner"]["name"] == manifest["author"]["name"]
    assert plugin["version"] == marketplace["metadata"]["version"] == manifest["version"]
    assert plugin["description"] == manifest["description"]


def test_the_trend_feeds_see_the_release_version():
    from trend_sources import USER_AGENT

    manifest = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text())

    assert USER_AGENT.startswith(f"channelsmith/{manifest['version']} ")


def listed_files():
    names = subprocess.run(
        ["git", "ls-files", "-z", "-co", "--exclude-standard"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split("\0")
    return [name for name in names if name and not name.startswith(".kiln/")]


def current_lines(path):
    """The file's lines, without rename notes and without the README's upgrade section."""
    lines, in_upgrade = [], False
    for line in path.read_text(errors="ignore").splitlines():
        if line.startswith("## "):
            in_upgrade = line.startswith(UPGRADE_SECTION)
        if not in_upgrade and not RENAMED.search(line):
            lines.append(line)
    return lines


def test_no_file_keeps_the_old_name():
    if not (ROOT / ".git").exists() or not shutil.which("git"):
        pytest.skip("needs the git checkout")

    stale = []
    for name in listed_files():
        path = ROOT / name
        if OLD_NAME.search(name):
            stale.append(name)
        elif path.is_file() and path.suffix != ".lock":
            stale += [name for line in current_lines(path) if OLD_NAME.search(line)]

    assert stale == []
