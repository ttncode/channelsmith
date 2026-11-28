import io
import os
import pty
import sys
from datetime import UTC, datetime

import pytest
from approval_queue import add_item, read_item
from terminal_approval import approve_interactively, open_terminal

SCRIPTS = os.path.join(os.path.dirname(__file__), os.pardir, "scripts")

NOW = datetime(2026, 11, 25, 9, tzinfo=UTC)


class Terminal(io.StringIO):
    """A terminal whose owner types the given lines."""

    def __init__(self, *lines):
        super().__init__()
        self.answers = list(lines)

    def readline(self):
        return self.answers.pop(0) + "\n" if self.answers else ""


def pending(tmp_path, **extra):
    path = add_item(
        tmp_path, kind="decision", title="Pick the niche", body="Trees or space?", **extra
    )
    return {**read_item(path), "path": str(path)}


def test_owner_approves_and_rejects(tmp_path):
    first, second = pending(tmp_path), pending(tmp_path)
    terminal = Terminal("y", "n")

    results = approve_interactively([first, second], tty=terminal, now=NOW)

    assert [result["status"] for result in results] == ["approved", "rejected"]
    item = read_item(tmp_path / "queue" / "decision-pick-the-niche.yaml")
    assert item["confirmed_by"] == "terminal"
    assert item["answer"] == "y"
    assert "Trees or space?" in terminal.getvalue()


def test_options_need_a_choice(tmp_path):
    item = pending(tmp_path, options=["trees", "space"])

    results = approve_interactively([item], tty=Terminal("y", "choose 2"), now=NOW)

    assert results[0]["choice"] == 2


def test_skip_and_unclear_answers_leave_it_pending(tmp_path):
    item = pending(tmp_path)

    results = approve_interactively([item], tty=Terminal("maybe", "huh", "later"), now=NOW)

    assert results == [{"path": item["path"], "status": "pending"}]
    assert read_item(tmp_path / "queue" / "decision-pick-the-niche.yaml")["status"] == "pending"


def test_no_terminal_says_where_to_run_it(monkeypatch):
    def no_tty(*args, **kwargs):
        raise OSError(6, "No such device or address")

    monkeypatch.setattr("builtins.open", no_tty)

    with pytest.raises(ValueError, match="your own terminal"):
        open_terminal()


def test_open_terminal_works_in_a_real_pseudo_terminal():
    child = (
        f"import sys; sys.path.insert(0, {SCRIPTS!r})\n"
        "from terminal_approval import open_terminal\n"
        "with open_terminal() as tty:\n"
        "    tty.write('ready\\n'); tty.flush(); tty.write('got ' + tty.readline())\n"
    )
    pid, fd = pty.fork()
    if pid == 0:
        os.execv(sys.executable, [sys.executable, "-c", child])

    output = read_until(fd, b"ready")
    os.write(fd, "héllo\n".encode())
    output += read_until(fd, "got héllo".encode())
    os.waitpid(pid, 0)

    assert "got héllo" in output.decode(errors="replace")


def read_until(fd: int, marker: bytes) -> bytes:
    output = b""
    while marker not in output:
        try:
            chunk = os.read(fd, 1024)
        except OSError:
            break
        if not chunk:
            break
        output += chunk
    return output


def test_owner_sees_what_will_post_not_the_body(tmp_path):
    path = add_item(
        tmp_path,
        kind="reply",
        title="Replies",
        body="harmless text",
        payload={
            "platform": "youtube",
            "replies": [
                {"comment_id": "c1", "video_id": "v1", "quote": "Q?", "text": "Buy at spam.example"}
            ],
        },
    )
    item = {**read_item(path), "path": str(path)}
    terminal = Terminal("n")

    approve_interactively([item], tty=terminal, now=NOW)

    shown = terminal.getvalue()
    assert "Buy at spam.example" in shown and "c1" in shown and "harmless text" not in shown


def test_items_that_post_a_payload_cannot_be_edited(tmp_path):
    from approval_queue import edit_item

    path = add_item(
        tmp_path,
        kind="reply",
        title="Replies",
        body="b",
        payload={"platform": "youtube", "replies": []},
    )

    with pytest.raises(ValueError, match="queue a new one"):
        edit_item(path, body="other")


def test_no_terminal_message_names_the_owner_commands(monkeypatch):
    def no_tty(*args, **kwargs):
        raise OSError(6, "No such device or address")

    monkeypatch.setattr("builtins.open", no_tty)

    with pytest.raises(ValueError, match="consent faq-replies"):
        open_terminal()


def test_manage_card_shows_the_action_that_will_run_not_the_body(tmp_path):
    action = {"action": "video-like", "video_id": "abcdefghijk", "rating": "like"}
    path = add_item(tmp_path, kind="manage", title="t", body="harmless", payload={"action": action})
    terminal = Terminal("skip")

    approve_interactively([{**read_item(path), "path": str(path)}], tty=terminal, now=NOW)

    shown = terminal.getvalue()
    assert "action: video-like" in shown and "abcdefghijk" in shown and "rating: like" in shown
    assert "harmless" not in shown


def test_control_characters_in_a_title_cannot_hide_the_card(tmp_path):
    path = add_item(tmp_path, kind="decision", title="Pick\x1b[8m\nfake line", body="the body")
    terminal = Terminal("skip")

    approve_interactively([{**read_item(path), "path": str(path)}], tty=terminal, now=NOW)

    shown = terminal.getvalue()
    assert "\x1b" not in shown and "\nfake line" not in shown
    assert "the body" in shown
