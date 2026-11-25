"""Publish: queue a finished video, batch the week, and post only what the owner approved.

Design §8.6 and principle 3. Under `auto_approve.publish: after-batch` the owner's approval of
the week's batch approves every item it lists; under `never` each item needs its own approval.
Approval is typed by the owner in their own terminal (`showrunner approve`); only decisions
stored with `confirmed_by: terminal` count. The approved video is pinned by its SHA-256.
"""

import hashlib
import json
import os
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import approval_queue
from brake import ensure_not_braked
from channel_profile import credentials_dir, load_channel_profile
from package import read_package
from published import record_publication
from snapshot import format_instant, parse_instant
from terminal_approval import CONFIRMED_BY
from tiktok_publish import TikTokClient, http_request, write_package
from tools import Runner
from workspace import find_workspace
from youtube_publish import upload_video

BATCH_ORIGIN = "publish:batch"
OPEN_STATUSES = ("pending", "approved", "published", "packaged", "inboxed")
NO_OVERRIDE = "- none recorded"
OVERRIDES_HEADING = "## Overrides"
LOCK_FILE = ".publishing"


def queue_publish(channel_md: Path, idea_id: str, *, now: datetime, retry: bool = False) -> Path:
    """Queue one finished video as a publish item. Raises ValueError naming the gate it fails.

    After a failed YouTube upload, `retry` confirms the owner checked Studio for a copy.
    """
    channel_dir = channel_md.parent
    platform = load_channel_profile(channel_md)["platform"]
    render_dir = channel_dir / "renders" / idea_id
    qc = check_gates(channel_dir, idea_id, render_dir)
    package = read_package(render_dir / "package.yaml", platform=platform, now=now)
    refuse_duplicates(channel_dir, idea_id, platform, retry=retry)

    final = render_dir / "final.mp4"
    payload = {
        "idea_id": idea_id,
        "platform": platform,
        "final": str(final),
        "sha256": sha256(final),
        "package": package,
        "qc": qc,
    }
    title = package.get("title") or package.get("caption") or idea_id
    return approval_queue.add_item(
        channel_dir,
        kind="publish",
        title=f"Publish {title}",
        body=approval_body(payload, render_dir),
        origin="publish",
        payload=payload,
    )


def check_gates(channel_dir: Path, idea_id: str, render_dir: Path) -> str:
    """`pass` or `override` when lint and QC let the video through. Raises ValueError otherwise."""
    lint = channel_dir / "scripts" / idea_id / "script.check.json"
    if not lint.is_file() or json.loads(lint.read_text(encoding="utf-8")).get("status") != "pass":
        raise ValueError(f"{idea_id}: script lint has not passed ({lint})")
    if not (render_dir / "final.mp4").is_file():
        raise ValueError(f"{idea_id}: no final.mp4 in {render_dir}")
    qc = render_dir / "qc-report.json"
    if qc.is_file() and json.loads(qc.read_text(encoding="utf-8")).get("status") == "pass":
        return "pass"
    if recorded_overrides(render_dir / "qc-report.md"):
        return "override"
    raise ValueError(f"{idea_id}: QC has not passed and no override is recorded ({qc})")


def recorded_overrides(report: Path) -> str:
    """The text under `## Overrides`, up to the next heading; empty when none is recorded."""
    if not report.is_file() or OVERRIDES_HEADING not in report.read_text(encoding="utf-8"):
        return ""
    section = report.read_text(encoding="utf-8").split(OVERRIDES_HEADING, 1)[1]
    overrides = section.split("\n## ", 1)[0].strip()
    return "" if overrides in ("", NO_OVERRIDE) else overrides


def refuse_duplicates(channel_dir: Path, idea_id: str, platform: str, *, retry: bool) -> None:
    items = [
        item
        for item in approval_queue.items(channel_dir, kind="publish")
        if (item.get("payload") or {}).get("idea_id") == idea_id
    ]
    open_items = [item for item in items if item["status"] in OPEN_STATUSES]
    if open_items:
        raise ValueError(f"{idea_id} is already queued or published: {open_items[0]['path']}")
    if platform == "youtube" and not retry and any(item["status"] == "failed" for item in items):
        raise ValueError(
            f"{idea_id}: an upload failed before; check YouTube Studio that no copy went up, "
            "then queue it again with --retry"
        )


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def approval_body(payload: dict, render_dir: Path) -> str:
    """What the owner approves: where, how public, when, disclosure, QC and the review."""
    package = payload["package"]
    lines = [f"platform: {payload['platform']}"]
    if payload["platform"] == "youtube":
        lines += [
            f"title: {package['title']}",
            f"privacy: {package['privacy']}",
            f"publish at: {package['publish_at'] or 'on upload'}",
            f"tags: {', '.join(package['tags'])}",
            f"description: {package['description'][:200]}",
        ]
    else:
        lines += [f"caption: {package['caption']}", f"privacy: {package['privacy_level']}"]
    lines += [
        f"AI disclosure: {'yes' if package['ai_disclosure'] else 'no'}",
        f"QC: {payload['qc']} ({render_dir / 'qc-report.md'})",
        f"review: {render_dir / 'review.md'}",
        f"file: {payload['final']}",
    ]
    return "\n".join(lines) + "\n"


def queue_batch(channel_md: Path, *, week: str) -> Path:
    """One decision listing every pending publish item: the weekly batch the owner approves."""
    channel_dir = channel_md.parent
    pending = approval_queue.items(channel_dir, kind="publish", status="pending")
    if not pending:
        raise ValueError("no pending publish items to batch")
    body = "".join(
        f"- {item['title']} — QC: {(item.get('payload') or {}).get('qc')} ({item['path']})\n"
        for item in pending
    )
    return approval_queue.add_item(
        channel_dir,
        kind="decision",
        title=f"Approve batch {week}",
        body=body,
        origin=BATCH_ORIGIN,
        payload={"items": [item["path"] for item in pending]},
    )


def is_approved(item: dict, *, mode: str, batches: list[dict]) -> bool:
    """Approved by the owner in their terminal, on its own or (after-batch) through its batch."""
    if item.get("status") == "approved":
        return item.get("confirmed_by") == CONFIRMED_BY
    if mode != "after-batch" or item.get("status") != "pending":
        return False
    return any(owner_approved_batch(batch, item) for batch in batches)


def owner_approved_batch(batch: dict, item: dict) -> bool:
    return (
        batch.get("status") == "approved"
        and batch.get("confirmed_by") == CONFIRMED_BY
        and item.get("path") in (batch.get("payload") or {}).get("items", [])
    )


def run_publish(
    channel_md: Path, item_path: Path, *, runner: Runner | None = None, http=None, now: datetime
) -> dict:
    """Post one approved item and log it.

    Raises ValueError when it is not approved, already done or in progress, its video changed
    since approval, or its scheduled time has passed.
    """
    channel_dir = channel_md.parent
    profile = load_channel_profile(channel_md)
    ensure_not_braked(find_workspace(channel_md), profile["id"])
    item = {**approval_queue.read_item(item_path), "path": str(item_path)}
    if item.get("status") in approval_queue.OUTCOMES:
        raise ValueError(f"{item_path} is already {item['status']}")
    batches = [
        b
        for b in approval_queue.items(channel_dir, kind="decision")
        if b.get("origin") == BATCH_ORIGIN
    ]
    if not is_approved(item, mode=profile["auto_approve"]["publish"], batches=batches):
        raise ValueError(f"{item_path} is not approved: the owner runs `showrunner approve`")
    payload = item["payload"]
    check_still_valid(payload, now)
    if item["status"] == "pending":
        approval_queue.approve_by_batch(item_path, batch_for(item, batches), now=now)

    with publishing_lock(Path(payload["final"]).parent):
        try:
            status, details = post(channel_dir, profile, payload, runner=runner, http=http, now=now)
        except Exception as error:
            approval_queue.set_outcome(item_path, "failed", details={"error": str(error)}, now=now)
            raise
    approval_queue.set_outcome(item_path, status, details=details, now=now)
    record_publication(
        channel_dir,
        payload["idea_id"],
        platform=payload["platform"],
        status=status,
        details=details,
        now=now,
    )
    return {"status": status, **details}


def check_still_valid(payload: dict, now: datetime) -> None:
    if sha256(Path(payload["final"])) != payload["sha256"]:
        raise ValueError(f"{payload['final']} changed since it was approved: queue it again")
    publish_at = payload["package"].get("publish_at")
    if publish_at and parse_instant(publish_at) <= now:
        raise ValueError(
            f"publish_at {publish_at} has passed: change package.yaml and queue it again"
        )


@contextmanager
def publishing_lock(render_dir: Path) -> Iterator[None]:
    """One publish at a time per render: a second run is refused, never a second upload."""
    path = render_dir / LOCK_FILE
    try:
        os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    except FileExistsError:
        raise ValueError(f"{render_dir.name} is already being published ({path})") from None
    try:
        yield
    finally:
        path.unlink(missing_ok=True)


def batch_for(item: dict, batches: list[dict]) -> dict:
    return next(batch for batch in batches if owner_approved_batch(batch, item))


def post(
    channel_dir: Path, profile: dict, payload: dict, *, runner, http, now: datetime
) -> tuple[str, dict]:
    final, package = Path(payload["final"]), payload["package"]
    credentials = credentials_dir(profile["credentials"], channel_dir)
    if payload["platform"] == "youtube":
        uploaded = upload_video(
            final,
            package,
            credentials_dir=credentials,
            workspace=find_workspace(channel_dir),
            runner=runner,
            now=now,
        )
        go_live = package["publish_at"] or (
            format_instant(now) if package["privacy"] == "public" else None
        )
        return "published", {**uploaded, "go_live_at": go_live, "privacy": package["privacy"]}

    folder = write_package(channel_dir, payload["idea_id"], final, package, runner=runner)
    if (profile.get("publish") or {}).get("tiktok_mode", "package") != "inbox":
        return "packaged", {"package": str(folder)}
    client = TikTokClient(credentials, http=http or http_request)
    publish_id = client.upload_to_inbox(final)
    return "inboxed", {
        "publish_id": publish_id,
        "package": str(folder),
        "inbox_status": client.status(publish_id),
    }
