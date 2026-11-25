"""Owner approvals typed in the owner's own terminal (design principle 3).

The agent's tool shell has no controlling terminal, so it cannot open `/dev/tty`; only the
owner, running `showrunner approve` in a terminal, can answer here. Every decision is stored
with `confirmed_by: terminal`, and `publish` posts nothing else.
"""

import re
from datetime import datetime
from pathlib import Path
from typing import TextIO

from approval_queue import decide

CONFIRMED_BY = "terminal"
ATTEMPTS = 3
CHOOSE = re.compile(r"(?:choose\s+)?(\d+)")
YES = {"y", "yes", "approve"}
NO = {"n", "no", "reject"}
SKIP = {"s", "skip", "later", ""}


def open_terminal() -> TextIO:
    """The owner's terminal. Raises ValueError when there is none (the agent's shell)."""
    try:
        return open("/dev/tty", "r+", encoding="utf-8")
    except OSError:
        raise ValueError(
            "approvals are typed by the owner in your own terminal: run "
            '`uv run --project "<plugin>" python "<plugin>/scripts/showrunner.py" approve` there'
        ) from None


def approve_interactively(items: list[dict], *, tty: TextIO, now: datetime) -> list[dict]:
    """Ask the owner about each item; returns each item's path and resulting status."""
    results = []
    for number, item in enumerate(items, 1):
        show(tty, number, len(items), item)
        results.append(ask(tty, item, now))
    return results


def show(tty: TextIO, number: int, total: int, item: dict) -> None:
    lines = [
        f"\n[{number}/{total}] {item['kind']}: {item['title']}",
        str(item.get("body", "")).rstrip(),
    ]
    lines += [f"  {index}. {option}" for index, option in enumerate(item.get("options") or [], 1)]
    tty.write("\n".join(lines) + "\n")
    tty.flush()


def ask(tty: TextIO, item: dict, now: datetime) -> dict:
    options = item.get("options") or []
    prompt = "choose <n> / n / skip: " if options else "y / n / skip: "
    for _ in range(ATTEMPTS):
        tty.write(prompt)
        tty.flush()
        answer = tty.readline().strip()
        verdict, choice = meaning(answer.lower(), options)
        if verdict == "skip":
            break
        if verdict:
            decided = decide(
                Path(item["path"]),
                verdict,
                answer=answer,
                choice=choice,
                now=now,
                confirmed_by=CONFIRMED_BY,
            )
            return {
                "path": item["path"],
                "status": decided["status"],
                "choice": decided.get("choice"),
            }
        tty.write("Not understood.\n")
    return {"path": item["path"], "status": "pending"}


def meaning(answer: str, options: list) -> tuple[str | None, int | None]:
    """(verdict, choice) for what the owner typed; verdict None when it is not understood."""
    if answer in SKIP:
        return "skip", None
    if answer in NO:
        return "reject", None
    if answer in YES and not options:
        return "approve", None
    match = CHOOSE.fullmatch(answer)
    if options and match and 1 <= int(match.group(1)) <= len(options):
        return "approve", int(match.group(1))
    return None, None
