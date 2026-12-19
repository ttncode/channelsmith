"""Owner approvals typed in the owner's own terminal (design principle 3).

The agent's tool shell has no controlling terminal, so it cannot open `/dev/tty`; only the
owner, running `channelsmith approve` in a terminal, can answer here. Each answer also writes a
decision record outside the queue (design §5.4), bound to the item exactly as its card showed it;
posting needs that record.
"""

import io
import re
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import TextIO

import yaml
from approval_queue import (
    VERDICTS,
    decide,
    payload_digest,
    read_item,
    record_owner_decision,
    shown_digest,
)
from package import release_time
from snapshot import format_instant

# The owner answered, in a terminal or in the chat; the stored word predates chat answers.
CONFIRMED_BY = "terminal"
ATTEMPTS = 3
CHOOSE = re.compile(r"(?:choose\s+)?(\d+)")
YES = {"y", "yes", "approve"}
NO = {"n", "no", "reject"}
SKIP = {"s", "skip", "later", ""}


def open_terminal() -> TextIO:
    """The owner's terminal. Raises ValueError when there is none (the agent's shell)."""
    try:
        # Text mode "r+" raises "not seekable" on a terminal; unbuffered binary does not.
        return io.TextIOWrapper(
            open("/dev/tty", "r+b", buffering=0), encoding="utf-8", write_through=True
        )
    except OSError:
        raise ValueError(
            "this needs the owner's answer: ask them in the chat and pass their words with "
            "`--answer` (`approve --item <file name>`, `consent faq-replies`, `brake clear`). "
            "A password or token (`auth bluesky`, `auth mastodon`) is typed in your own terminal: "
            "`channelsmith <command>` (or, without the launcher, "
            '`uv run --project "<plugin>" python "<plugin>/scripts/channelsmith.py" <command>`)'
        ) from None


def approve_interactively(
    items: list[dict],
    *,
    tty: TextIO,
    now: datetime,
    already_covered: Callable[[dict], bool] = lambda item: False,
) -> list[dict]:
    """Ask the owner about each item; returns each item's path and resulting status.

    `already_covered` says that a batch approved a moment ago covers the item, so it is not
    asked about a second time.
    """
    results = []
    for number, item in enumerate(items, 1):
        if already_covered(item):
            results.append({"path": item["path"], "status": "approved by its batch"})
            continue
        show(tty, number, len(items), item)
        results.append(ask(tty, item, now))
    return results


def show(tty: TextIO, number: int, total: int, item: dict) -> None:
    title = one_printable_line(str(item["title"]))
    channel = one_printable_line(Path(item["path"]).parent.parent.name)
    lines = [
        f"\n[{number}/{total}] {channel} · {item['kind']}: {title}",
        printable(what_will_happen(item)),
    ]
    lines += [
        f"  {index}. {one_printable_line(str(option))}"
        for index, option in enumerate(item.get("options") or [], 1)
    ]
    tty.write("\n".join(lines) + "\n")
    tty.flush()


def printable(text: str) -> str:
    """Every line of a card with its control characters shown as escapes."""
    return "\n".join(one_printable_line(line) for line in text.split("\n"))


def one_printable_line(text: str) -> str:
    """Control characters shown as escapes: a title cannot hide or rewrite the card below it."""
    return "".join(char if char.isprintable() else repr(char)[1:-1] for char in text)


def what_will_happen(item: dict) -> str:
    """For items that post a payload, the payload itself: what the owner approves is what posts."""
    payload = item.get("payload") or {}
    if item.get("kind") == "reply":
        return "\n".join(
            f"- on {reply.get('comment_id')} (video {reply.get('video_id')}):\n  > {reply.get('quote', '')}\n  reply: {reply['text']}"
            for reply in payload.get("replies", [])
        )
    if item.get("kind") == "faq":
        return f"Q: {payload.get('question')}\nA (may be auto-replied word for word): {payload.get('answer')}"
    if item.get("kind") == "moderation":
        return "\n".join(
            f"- {s['status']}: {s['comment_id']} {s.get('text', '')}"
            for s in payload.get("suggestions", [])
        )
    if item.get("kind") == "manage":
        return yaml.safe_dump(payload.get("action"), sort_keys=False, allow_unicode=True).rstrip()
    if item.get("kind") == "publish":
        return publish_card(payload)
    if item.get("kind") == "decision" and "items" in payload:
        return batch_card(payload["items"])
    if payload:
        return (
            f"{item.get('body', '')}".rstrip()
            + "\npayload:\n"
            + yaml.safe_dump(payload, sort_keys=False, allow_unicode=True).rstrip()
        )
    return str(item.get("body", "")).rstrip()


CARD_FIELDS = ("title", "caption", "privacy", "privacy_level", "publish_at", "tags", "hashtags")
CARD_FIELDS += ("description", "ai_disclosure")


def publish_card(payload: dict) -> str:
    confirms = (payload.get("preflight") or {}).get("owner_confirms", [])
    return "\n".join([*publish_lines(payload), *confirm_lines(confirms)])


def publish_lines(payload: dict) -> list[str]:
    """Everything that will be posted, from the payload the approval is bound to."""
    package = payload.get("package") or {}
    privacy = package.get("privacy") or package.get("privacy_level")
    lines = [
        f"platform: {payload.get('platform')}",
        f"title: {package.get('title') or package.get('caption')}",
        f"privacy: {privacy}",
        f"publish at: {release_time(package)}",
        f"tags: {', '.join(package.get('tags') or package.get('hashtags') or [])}",
        f"description: {package.get('description', '')}",
        f"AI disclosure: {'yes' if package.get('ai_disclosure') else 'no'}",
        f"length: {payload.get('duration_s')} s",
        f"file: {payload.get('video')}",
    ]
    lines += [
        f"{field.replace('_', ' ')}: {value}"
        for field, value in package.items()
        if field not in CARD_FIELDS and value not in (None, "")
    ]
    return [*lines, *preflight_lines(payload.get("preflight"))]


def preflight_lines(preflight: dict | None) -> list[str]:
    """What the owner must know before approving: what was skipped and what could be better."""
    if preflight is None:
        return ["preflight: not run, queued before the check existed"]
    return [
        *(f"preflight skipped: {line}" for line in preflight.get("waived", [])),
        *(f"preflight advice: {line}" for line in preflight.get("advice", [])),
    ]


def confirm_lines(texts: list[str]) -> list[str]:
    return ["By approving you confirm:", *(f"- {text}" for text in texts)] if texts else []


def batch_card(entries: list) -> str:
    """Each item the batch approves, read now, and flagged when it differs from what was batched."""
    lines, confirms = [], {}
    for entry in entries:
        path = Path(str(entry.get("path") if isinstance(entry, dict) else entry))
        try:
            item = read_item(path)
        except (OSError, ValueError):
            lines.append(f"- MISSING {path}")
            continue
        payload = item.get("payload") or {}
        same = isinstance(entry, dict) and entry.get("payload_sha256") == payload_digest(
            item.get("payload")
        )
        flag = "" if same else "  CHANGED since it was batched: reject this batch"
        lines.append(f"- {payload.get('idea_id')}{flag}")
        lines += [f"  {line}" for line in "\n".join(publish_lines(payload)).split("\n")]
        confirms |= dict.fromkeys((payload.get("preflight") or {}).get("owner_confirms", []))
    lines.append("Approving posts all of them. To leave one out: reject this, reject that one,")
    lines.append("then batch the rest again.")
    return "\n".join([*lines, *confirm_lines(list(confirms))])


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
            try:
                decided = owner_decides(
                    Path(item["path"]), verdict, answer=answer, choice=choice, now=now, shown=item
                )
            except (ValueError, OSError) as error:
                tty.write(f"Not decided, it stays pending: {error}\n")
                return {"path": item["path"], "status": "pending"}
            return {
                "path": item["path"],
                "status": decided["status"],
                "choice": decided.get("choice"),
            }
        tty.write("Not understood.\n")
    return {"path": item["path"], "status": "pending"}


def owner_decides(
    item_path: Path,
    verdict: str,
    *,
    answer: str,
    now: datetime,
    choice: int | None = None,
    shown: dict | None = None,
) -> dict:
    """Record the owner's decision outside the queue, then decide in the queue.

    `shown` is the item as its card showed it. Raises ValueError when the file changed since
    (nothing is recorded or decided) and OSError when the record cannot be written (the item
    stays pending).
    """
    current = read_item(item_path)
    if shown is not None and shown_digest(current) != shown_digest(shown):
        raise ValueError(f"{item_path.name} changed after its card was shown")
    if verdict not in VERDICTS:
        raise ValueError(f"verdict must be one of {list(VERDICTS)}, got {verdict!r}")
    decided = {**current, "status": VERDICTS[verdict], "choice": choice}
    record_owner_decision(item_path, {**decided, "decided_at": format_instant(now)})
    return decide(
        item_path, verdict, answer=answer, choice=choice, now=now, confirmed_by=CONFIRMED_BY
    )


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
