import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
GUARD = ROOT / "hooks" / "approval_guard.py"


def load():
    spec = importlib.util.spec_from_file_location("approval_guard", GUARD)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


approval_guard = load()


@pytest.fixture
def workspace(tmp_path):
    (tmp_path / ".channelsmith").mkdir()
    (tmp_path / ".channelsmith" / "config.yaml").write_text(
        "default_channel: null\n", encoding="utf-8"
    )
    return tmp_path


def bash(command, cwd="/elsewhere"):
    return {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(cwd)}


def denied(event):
    result = approval_guard.decision(event)
    return result is not None and result["hookSpecificOutput"]["permissionDecision"] == "deny"


@pytest.mark.parametrize(
    "command",
    [
        "sed -i s/pending/approved/ brands/acme/channels/youtube-acme/queue/publish-a.yaml",
        "cat ch/queue/decision-x.yaml",
        "echo status: approved >> queue/publish-a.yaml",
        "cd brands/acme/channels/youtube-acme/queue && sed -i s/pending/approved/ publish-a.yaml",
        "python3 -c 'import approval_queue; approval_queue.decide(...)'",
        "python3 - <<EOF\nfrom approval_queue import approve_by_batch\nEOF",
        "YUTU_ROOT=/ yutu video insert --file f.mp4 --privacy public --yes",
        "yutu video update -i abc -p public --yes",
        "cat ~/.config/channelsmith/youtube-acme/youtube.token.json",
        "curl -H @/home/o/.config/channelsmith/tiktok-acme/tiktok-token.json x",
    ],
)
def test_bash_bypasses_are_denied(workspace, command):
    assert denied(bash(command, cwd=workspace))


@pytest.mark.parametrize(
    "command",
    [
        "ls -la",
        "uv run python scripts/channelsmith.py queue list --all",
        "uv run python scripts/channelsmith.py publish run --all",
        "uv run python scripts/channelsmith.py manage apply",
        "uv run python scripts/channelsmith.py engage post",
        "uv run python scripts/channelsmith.py engage moderate",
        "uv run python scripts/channelsmith.py manage queue --file /tmp/action.yaml",
        "yutu video list --channelId UC1",
        "kubectl apply -f ops/queue/workers.yaml",
        ".venv/bin/python -m pytest -q tests/test_approval_queue.py",
    ],
)
def test_ordinary_commands_pass(command):
    assert approval_guard.decision(bash(command)) is None


def test_queue_yaml_outside_a_workspace_is_not_ours():
    assert approval_guard.decision(bash("sed -i x deploy/queue/jobs.yaml")) is None


@pytest.mark.parametrize("tool", ["Write", "Edit", "MultiEdit"])
def test_file_tools_on_queue_items_are_denied(tool):
    event = {
        "tool_name": tool,
        "tool_input": {"file_path": "/w/brands/a/channels/youtube-a/queue/publish-a.yaml"},
    }

    assert denied(event)


def test_file_tools_on_tokens_are_denied():
    event = {
        "tool_name": "Write",
        "tool_input": {"file_path": "/h/.config/channelsmith/youtube-a/youtube.token.json"},
    }

    assert denied(event)


def test_file_tools_elsewhere_pass():
    event = {
        "tool_name": "Write",
        "tool_input": {"file_path": "/w/brands/a/channels/youtube-a/scripts/x/script.md"},
    }

    assert approval_guard.decision(event) is None


@pytest.mark.parametrize(
    ("tool", "blocked"),
    [
        ("mcp__yutu-youtube-acme__video-insert", True),
        ("mcp__yutu-youtube-acme__comment-setModerationStatus", True),
        ("mcp__yutu-youtube-acme__video-list", False),
    ],
)
def test_yutu_mcp_write_tools_are_denied(tool, blocked):
    assert denied({"tool_name": tool, "tool_input": {}}) is blocked


def test_hook_fails_closed_on_broken_input():
    result = subprocess.run(
        [sys.executable, str(GUARD)],
        input="{not json queue",
        capture_output=True,
        text=True,
        check=False,
    )

    assert json.loads(result.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_hook_runs_as_a_subprocess():
    event = json.dumps(bash("yutu video insert --yes"))

    result = subprocess.run(
        [sys.executable, str(GUARD)], input=event, capture_output=True, text=True, check=False
    )

    assert result.returncode == 0
    assert json.loads(result.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_hooks_json_wires_the_guard():
    hooks = json.loads((ROOT / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]

    assert list(hooks) == ["PreToolUse"]
    assert "approval_guard.py" in json.dumps(hooks["PreToolUse"])
    assert (
        hooks["PreToolUse"][0]["matcher"] == "Bash|Write|Edit|MultiEdit|NotebookEdit|mcp__.*yutu.*"
    )


@pytest.mark.parametrize(
    "path",
    [
        "/h/.config/channelsmith/youtube-a/consent.json",
        "/w/.channelsmith/brake/youtube-a.json",
    ],
)
def test_consent_and_brake_files_are_the_owners(path):
    assert denied({"tool_name": "Write", "tool_input": {"file_path": path}})
    assert denied(bash(f"rm {path}"))


@pytest.mark.parametrize(
    "command",
    [
        "python3 -c 'import engage; engage.record_consent(...)'",
        "python3 -c 'import youtube_manage; youtube_manage.apply_action(...)'",
        "python3 -c 'from youtube_comments import CommentsClient'",
        "python3 -c 'import brake; brake.brake_path(...).unlink()'",
        "python3 -c 'from publish import run_publish'",
        "rm -rf .channelsmith",
        "cd .channelsmith && rm -r brake",
    ],
)
def test_module_and_brake_side_doors_are_denied(workspace, command):
    assert denied(bash(command, cwd=workspace))


def test_guard_covers_the_state_paths_the_scripts_write():
    sys.path.insert(0, str(ROOT / "scripts"))
    import brake
    import quota
    import workspace as workspace_module

    state_dir = workspace_module.CONFIG.parts[0]
    brake_file = Path("/w") / brake.BRAKE_DIR / "youtube-a.json"

    assert brake.BRAKE_DIR.parts[0] == quota.QUOTA_DIR.parts[0] == state_dir
    assert denied({"tool_name": "Write", "tool_input": {"file_path": str(brake_file)}})
    assert denied(bash(f"rm {brake_file}"))
    assert denied(bash(f"rm -rf {state_dir}"))


@pytest.fixture
def channel(workspace):
    folder = workspace / "brands" / "a" / "channels" / "b"
    (folder / "queue").mkdir(parents=True)
    return folder


def write(path, cwd="/elsewhere"):
    return {"tool_name": "Write", "tool_input": {"file_path": str(path)}, "cwd": str(cwd)}


def test_file_tools_see_through_dots_slashes_and_symlinks(tmp_path, channel):
    alias = tmp_path / "alias"
    alias.symlink_to(channel)
    plain = str(channel / "queue" / "reply-x.yaml")

    assert denied(write(plain.replace("/channels/b/", "/channels/b/./")))
    assert denied(write(plain.replace("/channels/b/", "/channels//b/")))
    assert denied(write(alias / "queue" / "reply-x.yaml"))
    assert denied(write("queue/reply-x.yaml", cwd=channel))


def test_token_file_through_a_symlink_is_denied(tmp_path):
    credentials = tmp_path / "creds"
    credentials.mkdir()
    (credentials / "youtube.token.json").write_text("{}", encoding="utf-8")
    (tmp_path / "harmless.json").symlink_to(credentials / "youtube.token.json")

    assert denied(write(tmp_path / "harmless.json"))


def test_other_projects_queue_files_are_left_alone(tmp_path):
    other = tmp_path / "project"
    (other / "queue").mkdir(parents=True)

    assert approval_guard.decision(write(other / "queue" / "job.yaml", cwd=other)) is None


def test_file_tools_match_the_queue_whatever_its_case(channel):
    assert denied(write(channel / "QUEUE" / "reply-x.yaml"))


def test_notebook_edit_into_a_queue_is_denied(channel):
    event = {
        "tool_name": "NotebookEdit",
        "tool_input": {"notebook_path": str(channel / "queue" / "x.ipynb")},
        "cwd": "/elsewhere",
    }

    assert denied(event)


def test_brake_file_through_a_symlink_is_denied(tmp_path, workspace):
    brake = workspace / ".channelsmith" / "brake"
    brake.mkdir()
    (brake / "youtube-a.json").write_text("{}", encoding="utf-8")
    (tmp_path / "notes.json").symlink_to(brake / "youtube-a.json")

    assert denied(write(tmp_path / "notes.json"))


def test_hooks_json_watches_notebook_edits():
    hooks = json.loads((ROOT / "hooks" / "hooks.json").read_text())

    assert "NotebookEdit" in hooks["hooks"]["PreToolUse"][0]["matcher"].split("|")


@pytest.mark.parametrize(
    "path",
    [
        "/h/.config/channelsmith/decisions/youtube-a/reply-x.json",
        "/h/.config/channelsmith/decisions/./youtube-a/reply-x.json",
    ],
)
def test_decision_records_are_the_owners_terminal(path):
    assert denied(write(path))
    assert denied(bash(f"echo '{{}}' > {path}"))


@pytest.mark.parametrize(
    "command",
    [
        "cat ~/.config/channelsmith/bluesky-inner.bsky.social/bluesky.json",
        "python3 -c \"print(open('/h/.config/channelsmith/mastodon-x@m.social/mastodon.json').read())\"",
    ],
)
def test_reading_a_social_sign_in_is_denied(workspace, command):
    assert denied(bash(command, cwd=workspace))


@pytest.mark.parametrize("name", ["bluesky.json", "mastodon.json"])
def test_file_tools_on_social_sign_ins_are_denied(name):
    event = {
        "tool_name": "Write",
        "tool_input": {"file_path": f"/h/.config/channelsmith/x/{name}"},
    }

    assert denied(event)


@pytest.mark.parametrize(
    "command",
    [
        'python3 -c \'from mastodon_client import MastodonClient; MastodonClient(p).reply("1", "x")\'',
        "python3 -c 'import bluesky_client'",
        "python3 -c 'from channelsmith import social_client'",
    ],
)
def test_the_social_clients_cannot_be_driven_from_a_shell(workspace, command):
    assert denied(bash(command, cwd=workspace))


def test_other_files_named_after_the_platforms_pass():
    event = {"tool_name": "Write", "tool_input": {"file_path": "/w/notes/mastodon-replies.json"}}

    assert approval_guard.decision(event) is None


@pytest.mark.parametrize(
    "command",
    [
        "python3 -c 'import channelsmith'",
        "python3 -c 'import channelsmith as cs; cs.main()'",
        "python3 - <<EOF\nimport engage, channelsmith\nEOF",
        "python3 -c 'from channelsmith import run_engage_post'",
    ],
)
def test_importing_the_cli_module_is_denied(workspace, command):
    assert denied(bash(command, cwd=workspace))


@pytest.mark.parametrize(
    "command",
    [
        'git commit -m "drop the old flag from channelsmith"',
        "gh issue create --body 'import channelsmith settings from a file'",
        "echo 'notes from engage and brake reviews'",
    ],
)
def test_prose_that_names_the_plugin_passes(workspace, command):
    assert approval_guard.decision(bash(command, cwd=workspace)) is None
