import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_manifest_names_the_plugin():
    manifest = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text())

    assert manifest["name"] == "channel-manager"
    assert manifest["version"]
