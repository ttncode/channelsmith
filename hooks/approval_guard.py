"""PreToolUse hook: keep the agent away from approvals, uploads and tokens (design principle 3).

The owner approves in the chat and `channelsmith approve` records their answer. This hook keeps
every approval on that one command: it denies the obvious side doors, so an agent following an
instruction hidden in a comment or transcript cannot change an item behind it.

- editing or reading queue items other than through `channelsmith queue …`;
- calling `approval_queue` or `terminal_approval` directly from Python;
- yutu write commands and yutu MCP write tools, which would post without the queue;
- reading or writing the channel's OAuth tokens and FAQ-reply consent;
- touching the safety brake files, which only the owner clears.

File-tool paths are matched as typed, normalised and resolved. Text matching on a shell is
best-effort: quoting, globs, variables, archives and interpreters get past it (design §5.4).
Standard library only (system python3); it fails closed when it cannot read an event.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

CHANNEL_QUEUE = re.compile(r"channels/[^/\s'\"]+/queue(/|\b)", re.IGNORECASE)
QUEUE_YAML = re.compile(r"(^|[\s'\"=/])queue/[^\s'\"]*\.ya?ml")
CD_QUEUE = re.compile(r"\bcd\s+\S*queue/?(\s|$|&|;)")
CHANNELSMITH_MODULES = (
    "approval_queue|terminal_approval|engage|youtube_comments|google_signin|brake|publish"
    "|youtube_publish|tiktok_publish|autopilot|notify|published|youtube_manage"
    "|bluesky_client|mastodon_client|channelsmith"
)
# Only code positions: `from <module> import` and `import <module>` ending the statement, so a
# commit message or note that says "from channelsmith" or "import channelsmith settings" passes.
APPROVAL_CODE = re.compile(
    rf"\bfrom\s+({CHANNELSMITH_MODULES})\s+import\b"
    rf"|\bimport\s+(?:\w+\s*,\s*)*({CHANNELSMITH_MODULES})\b(?=\s*(?:$|[;,'\"#)]|as\s))",
    re.MULTILINE,
)
CHANNELSMITH_STATE = re.compile(r"\.channelsmith\b")
REMOVE = re.compile(r"\b(rm|mv|unlink|rmdir|truncate|shred)\b")
YUTU_WRITE = re.compile(
    r"\byutu\b.*\b(insert|update|delete|set|setModerationStatus|markAsSpam|rate)\b", re.DOTALL
)
TOKEN_FILE = re.compile(
    r"(youtube\.token|tiktok-token|tiktok-app|client_secret|consent)[^/\s'\"]*\.json"
    r"|\b(bluesky|mastodon)\.json"
)
BRAKE_FILE = re.compile(r"\.channelsmith/brake(/|\b)")
DECISION_RECORD = re.compile(r"\.config/channelsmith/decisions(/|\b)")
MCP_YUTU_WRITE = re.compile(
    r"^mcp__.*yutu.*__.*(insert|update|delete|set|mark|rate)", re.IGNORECASE
)
FILE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
SENSITIVE_WORDS = ("queue", "yutu", "approval", "token")


def decision(event: dict) -> dict | None:
    """None to let the call through, or a PreToolUse deny decision."""
    tool, tool_input = str(event.get("tool_name", "")), event.get("tool_input") or {}
    if MCP_YUTU_WRITE.search(tool):
        return deny(
            "yutu write tools post without the approval queue; use `channelsmith publish run`"
        )
    if tool in FILE_TOOLS:
        path = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
        return file_decision(str(path), str(event.get("cwd", "")))
    if tool == "Bash":
        return bash_decision(str(tool_input.get("command", "")), str(event.get("cwd", "")))
    return None


def file_decision(path: str, cwd: str = "") -> dict | None:
    """Match the path as typed, with `.` and `//` folded, and with symlinks followed."""
    seen = path_spellings(path, cwd)
    if any(CHANNEL_QUEUE.search(spelling) for spelling in seen) or in_a_queue(seen[-1]):
        return deny(
            "queue items change only through `channelsmith queue …` and `channelsmith approve`"
        )
    if any(TOKEN_FILE.search(spelling) for spelling in seen):
        return deny(
            "OAuth tokens and consent are only written by `channelsmith auth …` and `consent …`"
        )
    if any(DECISION_RECORD.search(spelling) for spelling in seen):
        return deny(
            "decision records are written only by `channelsmith approve`, with the owner's answer"
        )
    if any(BRAKE_FILE.search(spelling) for spelling in seen):
        return deny(
            "the safety brake is cleared with `channelsmith brake clear`, on the owner's answer"
        )
    return None


def path_spellings(path: str, cwd: str) -> list[str]:
    """The path as given, normalised, and resolved; the resolved one last."""
    full = os.path.join(cwd or os.sep, path)
    return [path, os.path.normpath(full), os.path.realpath(full)]


def in_a_queue(resolved: str) -> bool:
    folder = os.path.dirname(resolved)
    # casefold: on a case-insensitive filesystem `QUEUE/` is the queue.
    return os.path.basename(folder).casefold() == "queue" and in_workspace(folder)


def bash_decision(command: str, cwd: str) -> dict | None:
    if APPROVAL_CODE.search(command):
        return deny(
            "channelsmith's modules run through `channelsmith …`; approvals are the owner's: ask them, then `channelsmith approve`"
        )
    if YUTU_WRITE.search(command):
        return deny(
            "uploads and edits go through `channelsmith publish run` or `manage apply`, after the owner approves"
        )
    if TOKEN_FILE.search(command):
        return deny(
            "OAuth tokens and consent stay unread; `channelsmith doctor` reports their state"
        )
    if DECISION_RECORD.search(command):
        return deny(
            "decision records are written only by `channelsmith approve`, with the owner's answer"
        )
    if BRAKE_FILE.search(command) or (
        CHANNELSMITH_STATE.search(command) and REMOVE.search(command)
    ):
        return deny(
            "the safety brake is cleared with `channelsmith brake clear`, on the owner's answer"
        )
    touches_queue = CHANNEL_QUEUE.search(command) or (
        in_workspace(cwd) and (QUEUE_YAML.search(command) or CD_QUEUE.search(command))
    )
    if touches_queue:
        return deny(
            "queue items change only through `channelsmith queue …` and `channelsmith approve`"
        )
    return None


def in_workspace(cwd: str) -> bool:
    """True inside a channelsmith workspace, so other projects' `queue/` dirs are left alone."""
    if not cwd:
        return False
    start = Path(cwd)
    return any(
        (folder / ".channelsmith" / "config.yaml").is_file() for folder in [start, *start.parents]
    )


def deny(reason: str) -> dict:
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": f"channelsmith: {reason}",
        }
    }


def main(raw: str) -> dict | None:
    """Decide on the raw event; an unreadable event that mentions a guarded word is denied."""
    try:
        return decision(json.loads(raw))
    except (ValueError, TypeError, AttributeError, KeyError):
        if any(word in raw for word in SENSITIVE_WORDS):
            return deny("the approval guard could not read this call, so it is refused")
        return None


if __name__ == "__main__":
    result = main(sys.stdin.read())
    if result:
        print(json.dumps(result))
