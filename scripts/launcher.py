"""A short `channelsmith` command for the owner's terminal, and the newest-version lookup cron uses.

Claude Code installs each plugin version in its own folder and removes old ones after an
update, so nothing outside the plugin may name a version: it is looked up at run time.
"""

import re
import shlex
from pathlib import Path

VERSION_FOLDER = re.compile(r"\d+(\.\d+)+\S*")
MARK = "# channelsmith launcher"


def plugin_root_in_shell(plugin_root: Path) -> str:
    """A shell word for the plugin folder: the newest sibling when it is a version folder."""
    if not VERSION_FOLDER.fullmatch(plugin_root.name):
        return shlex.quote(str(plugin_root))
    versions = f"{shlex.quote(str(plugin_root.parent))}/*/"
    return f'"$(ls -d {versions} | sort -V | tail -n 1)"'


def launcher_script(plugin_root: Path) -> str:
    return (
        f"#!/bin/sh\n{MARK}\n"
        f"plugin={plugin_root_in_shell(plugin_root)}\n"
        'exec uv run --quiet --project "$plugin" python "$plugin/scripts/channelsmith.py" "$@"\n'
    )


def install_launcher(plugin_root: Path, folder: Path) -> Path:
    """Write `<folder>/channelsmith`. Raises FileExistsError for a file this did not write."""
    path = folder / "channelsmith"
    if path.exists() and MARK not in path.read_text(encoding="utf-8", errors="ignore"):
        raise FileExistsError(f"{path} exists and is not a channelsmith launcher")
    folder.mkdir(parents=True, exist_ok=True)
    path.write_text(launcher_script(plugin_root), encoding="utf-8")
    path.chmod(0o755)
    return path
