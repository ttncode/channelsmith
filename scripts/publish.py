"""Publish: queue the owner's finished video, batch the week, and post only what the owner approved.

Design §8.6 and principle 3. Under `auto_approve.publish: after-batch` the owner's approval of
the week's batch approves every item it lists; under `never` each item needs its own approval.
Approval is typed by the owner in their own terminal (`channelsmith approve`); only an item
with the decision record that terminal wrote counts (design §5.4). The approved video is pinned
by its SHA-256.
"""

import hashlib
import os
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import approval_queue
from brake import ensure_not_braked
from channel_profile import VIDEO_PLATFORMS, credentials_dir, load_channel_profile
from package import post_text, read_package
from preflight import for_the_owner, refuse_unready, run_preflight
from published import is_published, record_publication
from snapshot import format_instant, parse_instant
from tiktok_publish import TikTokClient, http_request, write_package
from tools import Runner, default_runner, ffprobe_json
from workspace import find_workspace
from youtube_publish import upload_video

BATCH_ORIGIN = "publish:batch"
OPEN_STATUSES = ("pending", "approved", "published", "packaged", "inboxed")
VIDEO_FILE = "video.mp4"
LOCK_FILE = ".publishing"


def queue_publish(
    channel_md: Path,
    idea_id: str,
    *,
    now: datetime,
    retry: bool = False,
    runner: Runner | None = None,
) -> Path:
    """Queue the owner's finished video as a publish item.

    Raises ValueError when `videos/<idea-id>/video.mp4` is missing, is a link or has no length,
    or `package.yaml` is not valid.
    After a failed YouTube upload, `retry` confirms the owner checked Studio for a copy.
    """
    channel_dir = channel_md.parent
    platform = load_channel_profile(channel_md)["platform"]
    if platform not in VIDEO_PLATFORMS:
        raise ValueError(f"{platform} channels have no videos to publish")
    video_dir = channel_dir / "videos" / idea_id
    video = video_dir / VIDEO_FILE
    if not video.is_file():
        raise ValueError(f"{idea_id}: no {VIDEO_FILE} in {video_dir}")
    if video.is_symlink():
        raise ValueError(f"{video} is a link: put the video file itself there")
    package = read_package(video_dir / "package.yaml", platform=platform, now=now)
    refuse_duplicates(channel_dir, idea_id, platform, retry=retry)
    duration_s = video_seconds(video, runner)
    report = run_preflight(channel_md, idea_id, now=now, runner=runner or default_probe)
    refuse_unready(report)

    payload = {
        "idea_id": idea_id,
        "platform": platform,
        "video": str(video),
        "sha256": sha256(video),
        "duration_s": duration_s,
        "package": package,
        "files": attached_files(video_dir, package),
        "preflight": for_the_owner(report),
    }
    title = package.get("title") or package.get("caption") or idea_id
    return approval_queue.add_item(
        channel_dir,
        kind="publish",
        title=f"Publish {title}",
        body=approval_body(payload),
        origin="publish",
        payload=payload,
    )


def attached_files(video_dir: Path, package: dict) -> dict[str, str]:
    """SHA-256 of the thumbnail and captions, so what was approved is what goes up.

    Raises ValueError when package.yaml names a file that is not there.
    """
    names = [package[field] for field in ("thumbnail", "captions") if package.get(field)]
    for name in names:
        if not (video_dir / name).is_file():
            raise ValueError(f"package.yaml names {name}, which is not in {video_dir}")
    return {name: sha256(video_dir / name) for name in names}


def video_seconds(video: Path, runner: Runner | None = None) -> float:
    """The video's length; `analyze` reads it from the publish record to tell Shorts from long.

    Raises ValueError when ffprobe finds no length in the file.
    """
    probed = ffprobe_json(video, runner or default_probe).get("format") or {}
    try:
        seconds = float(probed.get("duration"))
    except (TypeError, ValueError):
        seconds = 0.0
    if seconds <= 0:
        raise ValueError(f"{video}: ffprobe reports no length; is it a video file?")
    return round(seconds, 2)


def default_probe(argv: list[str]) -> subprocess.CompletedProcess:
    return default_runner(argv, None)


def refuse_duplicates(channel_dir: Path, idea_id: str, platform: str, *, retry: bool) -> None:
    if is_published(channel_dir, idea_id):
        raise ValueError(f"{idea_id} is already live: see published/{idea_id}.yaml")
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


def approval_body(payload: dict) -> str:
    """What the owner approves: where, how public, when, disclosure and the file."""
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
        lines += [f"caption: {post_text(package)}"]
        if "privacy_level" in package:
            lines += [f"privacy: {package['privacy_level']}"]
    lines += [
        f"AI disclosure: {'yes' if package['ai_disclosure'] else 'no'}",
        f"length: {payload['duration_s']} s",
        f"file: {payload['video']}",
    ]
    return "\n".join(lines) + "\n"


def queue_batch(channel_md: Path, *, week: str) -> Path:
    """One decision listing every pending publish item: the weekly batch the owner approves."""
    channel_dir = channel_md.parent
    pending = approval_queue.items(channel_dir, kind="publish", status="pending")
    if not pending:
        raise ValueError("no pending publish items to batch")
    body = "".join(
        f"- {item['title']} — {batch_line(item.get('payload') or {})} ({item['path']})\n"
        for item in pending
    )
    return approval_queue.add_item(
        channel_dir,
        kind="decision",
        title=f"Approve batch {week}",
        body=body,
        origin=BATCH_ORIGIN,
        payload={
            "items": [
                {
                    "path": item["path"],
                    "payload_sha256": approval_queue.payload_digest(item["payload"]),
                }
                for item in pending
            ]
        },
    )


def publish_batches(channel_dir: Path) -> list[dict]:
    return [
        item
        for item in approval_queue.items(channel_dir, kind="decision")
        if item.get("origin") == BATCH_ORIGIN
    ]


def batch_line(payload: dict) -> str:
    """What makes a post risky, on the one line the owner reads before approving the batch."""
    package = payload.get("package") or {}
    privacy = package.get("privacy") or package.get("privacy_level")
    return f"{privacy}, AI disclosure: {'yes' if package.get('ai_disclosure') else 'no'}"


def is_approved(item: dict, *, mode: str, batches: list[dict]) -> bool:
    """Approved in the owner's terminal, on its own or (after-batch) through its batch.

    Only a decision record the terminal program wrote counts (design §5.4); a batch's record
    covers each item's payload as it was when the owner approved the batch.
    """
    if item.get("status") == "approved":
        if approval_queue.owner_decision(Path(item["path"]), item):
            return True
        return mode == "after-batch" and any(
            owner_approved_batch(batch, item)
            for batch in batches
            if batch.get("path") == item.get("approved_by")
        )
    if mode != "after-batch" or item.get("status") != "pending":
        return False
    return any(owner_approved_batch(batch, item) for batch in batches)


def owner_approved_batch(batch: dict, item: dict) -> bool:
    listed = {
        "path": item.get("path"),
        "payload_sha256": approval_queue.payload_digest(item.get("payload")),
    }
    return approval_queue.owner_decision(Path(batch["path"]), batch) is not None and listed in (
        batch.get("payload") or {}
    ).get("items", [])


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
    approval_queue.own_item(channel_dir, item_path)
    item = {**approval_queue.read_item(item_path), "path": str(item_path)}
    if item.get("status") in approval_queue.OUTCOMES:
        raise ValueError(f"{item_path} is already {item['status']}")
    batches = publish_batches(channel_dir)
    if not is_approved(item, mode=profile["auto_approve"]["publish"], batches=batches):
        hint = (
            approval_queue.APPROVED_AGAIN_HINT
            if item.get("status") == "approved"
            else "the owner runs `channelsmith approve`"
        )
        raise ValueError(f"{item_path} is not approved: {hint}")
    payload = item["payload"]
    if is_published(channel_dir, payload["idea_id"]):
        raise ValueError(f"{payload['idea_id']} is already live: reject this item")
    check_still_valid(payload, now)
    if item["status"] == "pending":
        approval_queue.approve_by_batch(item_path, batch_for(item, batches), now=now)

    with publishing_lock(Path(payload["video"]).parent):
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
        details={**details, "duration_s": payload["duration_s"], "sha256": payload["sha256"]},
        now=now,
    )
    return {"status": status, **details}


def check_still_valid(payload: dict, now: datetime) -> None:
    if "video" not in payload or "duration_s" not in payload:
        raise ValueError(
            "this item was queued before videos/<id>/video.mp4 replaced renders/: "
            "reject it and queue it again"
        )
    if sha256(Path(payload["video"])) != payload["sha256"]:
        raise ValueError(f"{payload['video']} changed since it was approved: queue it again")
    if "files" not in payload and any(map(payload["package"].get, ("thumbnail", "captions"))):
        raise ValueError("queued before thumbnails were pinned: reject it and queue it again")
    for name, digest in payload.get("files", {}).items():
        path = Path(payload["video"]).parent / name
        if not path.is_file() or sha256(path) != digest:
            raise ValueError(f"{path} changed since it was approved: queue it again")
    publish_at = payload["package"].get("publish_at")
    if publish_at and parse_instant(publish_at) <= now:
        raise ValueError(
            f"publish_at {publish_at} has passed: change package.yaml and queue it again"
        )


@contextmanager
def publishing_lock(video_dir: Path) -> Iterator[None]:
    """One publish at a time per video: a second run is refused, never a second upload."""
    path = video_dir / LOCK_FILE
    try:
        os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    except FileExistsError:
        raise ValueError(f"{video_dir.name} is already being published ({path})") from None
    try:
        yield
    finally:
        path.unlink(missing_ok=True)


def batch_for(item: dict, batches: list[dict]) -> dict:
    return next(batch for batch in batches if owner_approved_batch(batch, item))


def post(
    channel_dir: Path, profile: dict, payload: dict, *, runner, http, now: datetime
) -> tuple[str, dict]:
    final, package = Path(payload["video"]), payload["package"]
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

    platform = payload["platform"]
    folder = write_package(
        channel_dir, payload["idea_id"], final, package, platform=platform, runner=runner
    )
    inbox = (profile.get("publish") or {}).get("tiktok_mode", "package") == "inbox"
    if platform != "tiktok" or not inbox:
        return "packaged", {"package": str(folder)}
    client = TikTokClient(credentials, http=http or http_request)
    publish_id = client.upload_to_inbox(final)
    return "inboxed", {
        "publish_id": publish_id,
        "package": str(folder),
        "inbox_status": client.status(publish_id),
    }
