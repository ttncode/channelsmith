"""`engage`: reply batches, FAQ auto-approve, posting and moderation (design §8.7, §5.2).

The comments file `engage fetch` wrote (and the skill triaged) is the source of truth: a draft
may only answer a comment in it that the triage routes to a reply, and the comment's id, video,
quote, category and FAQ key come from that file, never from the draft.

A reply batch is one `reply` queue item. It posts only when the owner approved it in their own
terminal, or when every reply in it passes all FAQ auto-approve conditions:

1. `auto_approve.replies: [faq]` in `channel.md`;
2. the owner's consent, typed in their terminal and stored in the credentials directory;
3. the comment is a question whose FAQ key has an answer the owner approved in the terminal,
   and the reply is that answer word for word;

and fewer than 5 replies were auto-approved today. A comment is never queued twice, a batch is
posted reply by reply with each posted reply recorded, and a braked channel posts nothing.
"""

import hashlib
import json
import os
import time
from collections.abc import Callable
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import TextIO

import approval_queue
from brake import ensure_not_braked
from channel_profile import SOCIAL_PLATFORMS, credentials_dir, load_channel_profile
from reply_lint import lint_replies
from select_replies import decided_action
from snapshot import format_instant, parse_instant
from terminal_approval import CONFIRMED_BY
from workspace import find_workspace

AUTO_FAQ = "auto-approve:faq"
AUTO_ORIGIN = "engage:faq-auto"
REPLY_ORIGIN = "engage"
CONSENT_FILE = "consent.json"
CONSENT_WORDS = "I consent"
AUTO_PER_DAY = 5
AUTO_CATEGORIES = ("question",)
SPACING_SECONDS = 20
REPLY_UNITS = 50
MODERATION_STATUSES = ("published", "rejected", "heldForReview")
QUEUED_STATUSES = ("pending", "approved", "published", "packaged", "failed")
CONSENT_TEXT = (
    "FAQ auto-approve posts a YouTube reply without asking you each time, but only when the reply "
    "is word for word an FAQ answer you approved, at most 5 a day.\n"
    "YouTube's API policy (III.E.3.d) asks for your specific and express consent to that.\n"
    f"Type {CONSENT_WORDS!r} to give it, anything else to stop: "
)
CONSENT_HASH = hashlib.sha256(CONSENT_TEXT.encode()).hexdigest()


def queue_replies(channel_md: Path, drafts: list[dict], *, comments: Path, now: datetime) -> dict:
    """Queue the drafts: FAQ auto-approved ones as an approved item, the rest pending.

    Returns `{"auto", "pending", "skipped"}` (skipped: comments already in a batch). Raises
    ValueError for a draft that answers no fetched comment, a comment the triage does not route
    to a reply, or a batch that fails `reply_lint`.
    """
    channel_dir = channel_md.parent
    profile = load_channel_profile(channel_md)
    fetched = fetched_comments(comments)
    replies = [reply_for(draft, fetched) for draft in drafts]
    queued = queued_comment_ids(channel_dir)
    skipped = [reply["comment_id"] for reply in replies if reply["comment_id"] in queued]
    replies = [reply for reply in replies if reply["comment_id"] not in queued]
    answers = faq_answers_by_key(channel_dir)
    findings = lint_replies(replies, faq_answers=frozenset(answers.values()))
    if findings:
        raise ValueError(
            "reply lint: "
            + "; ".join(f"{f['comment_id']} {f['rule']}: {f['detail']}" for f in findings)
        )

    auto, rest = split_auto(channel_md, profile, replies, answers, now)
    result = {"auto": None, "pending": None, "skipped": skipped}
    if auto:
        path = add_batch(channel_dir, profile, auto, origin=AUTO_ORIGIN, now=now)
        approval_queue.decide(
            path, "approve", answer="FAQ auto-approve", confirmed_by=AUTO_FAQ, now=now
        )
        result["auto"] = path
    if rest:
        result["pending"] = add_batch(channel_dir, profile, rest, origin=REPLY_ORIGIN, now=now)
    return result


def fetched_comments(path: Path) -> dict[str, dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return {str(comment["comment_id"]): comment for comment in data.get("comments", [])}


def reply_for(draft: dict, fetched: dict[str, dict]) -> dict:
    comment = fetched.get(str(draft.get("comment_id")))
    if comment is None:
        raise ValueError(
            f"draft for {draft.get('comment_id')}: no such comment in the fetched comments file"
        )
    if decided_action(comment) != "reply":
        raise ValueError(
            f"{comment['comment_id']}: the triage has it as {comment.get('category')}, not routed to a reply"
        )
    return {
        "comment_id": str(comment["comment_id"]),
        "video_id": comment.get("video_id"),
        "quote": comment.get("text", ""),
        "category": comment["category"],
        "faq": comment.get("faq"),
        "text": str(draft["text"]).strip(),
    }


def queued_comment_ids(channel_dir: Path) -> set[str]:
    return {
        str(reply["comment_id"])
        for item in approval_queue.items(channel_dir, kind="reply")
        if item.get("status") in QUEUED_STATUSES
        for reply in item["payload"]["replies"]
    }


def split_auto(
    channel_md: Path, profile: dict, replies: list[dict], answers: dict[str, str], now: datetime
) -> tuple[list, list]:
    if not faq_auto_enabled(channel_md, profile):
        return [], replies
    room = AUTO_PER_DAY - auto_replies_today(channel_md.parent, now)
    auto, rest = [], []
    for reply in replies:
        (auto if is_faq_reply(reply, answers) and len(auto) < room else rest).append(reply)
    return auto, rest


def is_faq_reply(reply: dict, answers: dict[str, str]) -> bool:
    return (
        reply.get("category") in AUTO_CATEGORIES and answers.get(reply.get("faq")) == reply["text"]
    )


def faq_auto_enabled(channel_md: Path, profile: dict) -> bool:
    # The consent the owner signs (CONSENT_TEXT) names YouTube's policy, not these platforms'.
    if profile["platform"] in SOCIAL_PLATFORMS:
        return False
    credentials = credentials_dir(profile["credentials"], channel_md.parent)
    return (
        "faq" in profile["auto_approve"]["replies"]
        and has_consent(credentials)
        and not braked(channel_md, profile)
    )


def braked(channel_md: Path, profile: dict) -> bool:
    try:
        ensure_not_braked(find_workspace(channel_md), profile["id"])
    except ValueError:
        return True
    return False


def faq_answers_by_key(channel_dir: Path) -> dict[str, str]:
    """FAQ key → the answer the owner approved for it in their terminal."""
    return {
        str(item["payload"].get("key") or item["payload"]["question"]): str(
            item["payload"]["answer"]
        ).strip()
        for item in approval_queue.items(channel_dir, kind="faq", status="approved")
        if approval_queue.owner_decision(Path(item["path"]), item)
    }


def faq_answers(channel_dir: Path) -> list[str]:
    return list(faq_answers_by_key(channel_dir).values())


def auto_replies_today(channel_dir: Path, now: datetime) -> int:
    today = now.date()
    return sum(
        len(item["payload"]["replies"])
        for item in approval_queue.items(channel_dir, kind="reply")
        if item.get("confirmed_by") == AUTO_FAQ
        and parse_instant(item["decided_at"]).date() == today
    )


def add_batch(
    channel_dir: Path, profile: dict, replies: list[dict], *, origin: str, now: datetime
) -> Path:
    platform = profile["platform"]
    cost = {
        "youtube": f"{len(replies) * REPLY_UNITS} units",
        "tiktok": "pasted by hand",
        "instagram": "pasted by hand",
    }.get(platform, "no quota")
    body = f"{len(replies)} replies on {platform} ({cost}):\n" + "".join(
        f"\n> {reply['quote']}\n  {reply['category']} → {reply['text']}\n" for reply in replies
    )
    return approval_queue.add_item(
        channel_dir,
        kind="reply",
        title=f"Replies {now.date().isoformat()}",
        body=body,
        origin=origin,
        payload={"platform": platform, "replies": replies},
    )


def queue_faq(
    channel_md: Path, *, question: str, answer: str, key: str | None = None, now: datetime
) -> Path:
    """An FAQ answer for the owner to approve; approved answers may be auto-replied (§5.2)."""
    return approval_queue.add_item(
        channel_md.parent,
        kind="faq",
        title=f"FAQ: {question[:60]}",
        body=f"Q: {question}\nA: {answer}\n",
        origin="engage:faq",
        payload={"question": question, "answer": answer, "key": key or question},
    )


def has_consent(credentials: Path) -> bool:
    """True when the owner consented, in their terminal, to the consent text as it reads now."""
    path = credentials / CONSENT_FILE
    try:
        record = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    except ValueError:
        return False
    return (
        isinstance(record, dict)
        and bool(record.get("faq_replies"))
        and record.get("text_sha256") == CONSENT_HASH
    )


def record_consent(credentials: Path, *, tty: TextIO, now: datetime) -> dict:
    """Ask the owner in their terminal; store the consent and its date. Raises ValueError otherwise."""
    tty.write(CONSENT_TEXT)
    tty.flush()
    if tty.readline().strip() != CONSENT_WORDS:
        raise ValueError("consent not recorded: FAQ replies stay owner-approved")
    credentials.mkdir(mode=0o700, parents=True, exist_ok=True)
    record = {"faq_replies": format_instant(now), "text_sha256": CONSENT_HASH}
    path = credentials / CONSENT_FILE
    path.unlink(missing_ok=True)
    descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as file:
        json.dump(record, file)
    return record


def revoke_consent(credentials: Path) -> dict:
    """Withdraw FAQ auto-reply consent; queued auto batches then no longer post."""
    (credentials / CONSENT_FILE).unlink(missing_ok=True)
    return {"faq_replies": None}


def post_replies(
    channel_md: Path,
    item_path: Path,
    *,
    client,
    now: datetime,
    sleep: Callable[[float], None] = time.sleep,
) -> dict:
    """Post an approved batch (YouTube) or write its paste sheet (TikTok, Instagram); never a reply twice.

    Each posted reply is recorded on the item at once, so a run that was stopped resumes with
    the replies not posted yet.
    """
    approval_queue.own_item(channel_md.parent, item_path)
    with posting_lock(item_path):
        item = approval_queue.read_item(item_path)
        check_postable(channel_md, item, item_path)
        replies = item["payload"]["replies"]
        if item["payload"]["platform"] in ("tiktok", "instagram"):
            sheet = write_paste_sheet(channel_md.parent, item["payload"]["platform"], replies, now)
            approval_queue.set_outcome(
                item_path, "packaged", details={"sheet": str(sheet)}, now=now
            )
            return {"status": "packaged", "sheet": str(sheet)}
        posted = post_each(item_path, item, client, sleep, now)
        approval_queue.set_outcome(item_path, "published", details={"posted": posted}, now=now)
    return {"status": "published", "posted": posted}


def post_approved(
    channel_md: Path,
    *,
    client,
    now: datetime,
    sleep: Callable[[float], None] = time.sleep,
) -> dict:
    """Post every approved reply batch of this channel's queue, spaced like the replies in one.

    A refused batch is reported and the rest still post; a quota or token error stops the run.
    """
    started = []

    def post(path: Path) -> dict:
        if started:
            sleep(SPACING_SECONDS)
        started.append(path)
        return post_replies(channel_md, path, client=client, now=now, sleep=sleep)

    return for_each_approved(channel_md, "reply", post)


def moderate_approved(channel_md: Path, *, client, now: datetime) -> dict:
    """Apply every approved moderation item of this channel's queue."""
    return for_each_approved(
        channel_md,
        "moderation",
        lambda path: apply_moderation(channel_md, path, client=client, now=now),
    )


def for_each_approved(channel_md: Path, kind: str, act: Callable[[Path], dict]) -> dict:
    """`act` on each approved item of `kind`; a refused item goes in `errors`.

    A ProviderError (quota, token) is not caught: the batches after it would fail the same way
    and be lost, and under autopilot it sets the channel's brake (design §5.2).
    """
    results, errors = [], []
    for item in approval_queue.items(channel_md.parent, kind=kind, status="approved"):
        try:
            results.append({"item": item["path"], **act(Path(item["path"]))})
        except (ValueError, LookupError, OSError) as error:
            errors.append({"item": item["path"], "error": f"{type(error).__name__}: {error}"})
    return {"results": results, "errors": errors}


def post_each(
    item_path: Path, item: dict, client, sleep: Callable[[float], None], now: datetime
) -> list[dict]:
    replies = item["payload"]["replies"]
    posted = list(item.get("posted") or [])
    done = {entry["comment_id"] for entry in posted}
    try:
        for reply in (reply for reply in replies if reply["comment_id"] not in done):
            if posted:
                sleep(SPACING_SECONDS)
            reply_id = client.reply(reply["comment_id"], reply["text"], quote=reply["quote"])
            posted.append({"comment_id": reply["comment_id"], "reply_id": reply_id})
            approval_queue.record_posted(item_path, posted)
    except Exception as error:
        sent = {entry["comment_id"] for entry in posted}
        remaining = [reply["comment_id"] for reply in replies if reply["comment_id"] not in sent]
        details = {"posted": posted, "remaining": remaining, "error": str(error)}
        approval_queue.set_outcome(item_path, "failed", details=details, now=now)
        raise
    return posted


def check_postable(channel_md: Path, item: dict, item_path: Path) -> None:
    profile = load_channel_profile(channel_md)
    ensure_not_braked(find_workspace(channel_md), profile["id"])
    if item.get("kind") != "reply":
        raise ValueError(f"{item_path} is not a reply batch")
    if item.get("status") in approval_queue.OUTCOMES:
        raise ValueError(f"{item_path} is already {item['status']}")
    if item.get("status") != "approved":
        raise ValueError(f"{item_path} is not approved: the owner runs `channelsmith approve`")
    approval_queue.approved_payload(item, item_path)
    if item.get("confirmed_by") == CONFIRMED_BY:
        approval_queue.require_owner_approval(item_path, item)
        return
    answers = faq_answers_by_key(channel_md.parent)
    faq_only = all(is_faq_reply(reply, answers) for reply in item["payload"]["replies"])
    auto_rule = item.get("confirmed_by") == AUTO_FAQ and item.get("origin") == AUTO_ORIGIN
    if not (auto_rule and faq_only and faq_auto_enabled(channel_md, profile)):
        raise ValueError(f"{item_path} was not approved by the owner or an FAQ rule")


@contextmanager
def posting_lock(item_path: Path):
    """One posting run per batch: a second, overlapping run is refused."""
    lock = item_path.with_suffix(".posting")
    try:
        os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    except FileExistsError:
        raise ValueError(f"{item_path.name} is already being posted ({lock})") from None
    try:
        yield
    finally:
        lock.unlink(missing_ok=True)


def write_paste_sheet(channel_dir: Path, platform: str, replies: list[dict], now: datetime) -> Path:
    path = channel_dir / "comments" / f"{platform}-replies-{now.date().isoformat()}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    blocks = [
        f"## {reply['comment_id']}\n\n> {reply.get('quote', '')}\n\n{reply['text']}\n"
        for reply in replies
    ]
    with path.open("a", encoding="utf-8") as sheet:
        sheet.write("\n".join(blocks) + "\n")
    return path


def queue_moderation(channel_md: Path, suggestions: list[dict], *, now: datetime) -> Path:
    """Held or likely-spam comments with a suggested `published` or `rejected` each."""
    for suggestion in suggestions:
        if suggestion.get("status") not in MODERATION_STATUSES:
            raise ValueError(
                f"{suggestion.get('comment_id')}: moderation status must be one of {MODERATION_STATUSES}"
            )
    body = "".join(f"- {s['status']}: {s.get('text', '')}\n" for s in suggestions)
    return approval_queue.add_item(
        channel_md.parent,
        kind="moderation",
        title=f"Held comments {now.date().isoformat()}",
        body=body,
        origin="engage:moderation",
        payload={"suggestions": suggestions},
    )


def apply_moderation(channel_md: Path, item_path: Path, *, client, now: datetime) -> dict:
    ensure_not_braked(find_workspace(channel_md), load_channel_profile(channel_md)["id"])
    approval_queue.own_item(channel_md.parent, item_path)
    with posting_lock(item_path):
        return moderate_item(item_path, client=client, now=now)


def moderate_item(item_path: Path, *, client, now: datetime) -> dict:
    item = approval_queue.read_item(item_path)
    approved = item.get("status") == "approved" and item.get("confirmed_by") == CONFIRMED_BY
    if item.get("kind") != "moderation" or not approved:
        raise ValueError(f"{item_path} is not approved: the owner runs `channelsmith approve`")
    approval_queue.approved_payload(item, item_path)
    approval_queue.require_owner_approval(item_path, item)
    by_status: dict[str, list[str]] = {}
    for suggestion in item["payload"]["suggestions"]:
        by_status.setdefault(suggestion["status"], []).append(suggestion["comment_id"])
    done: dict[str, list[str]] = {}
    try:
        for status, comment_ids in by_status.items():
            client.moderate(comment_ids, status)
            done[status] = comment_ids
    except Exception as error:
        details = {"moderated": done, "error": str(error)}
        approval_queue.set_outcome(item_path, "failed", details=details, now=now)
        raise
    approval_queue.set_outcome(item_path, "published", details={"moderated": by_status}, now=now)
    return {"status": "published", "moderated": by_status}
