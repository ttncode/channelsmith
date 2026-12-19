"""The one CLI every channelsmith skill and command calls. Prints JSON; exit 2 on a known error.

Usage: python3 "${CLAUDE_PLUGIN_ROOT}/scripts/channelsmith.py" <command> [options]
"""

import argparse
import csv
import getpass
import io
import json
import os
import shutil
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
if str(PLUGIN_ROOT) not in sys.path:
    sys.path.insert(1, str(PLUGIN_ROOT))

import approval_queue
import autopilot
import doctor
import ideas
import publish
import trend_sources
import yaml
import youtube_manage
from analyze import pull_week, write_dropoffs
from auth import mcp_config, record_auth, save_secret, youtube_auth_argv
from autopilot import early_passes_due, record_pass
from benchmark import benchmark_bands, benchmark_features, write_benchmark
from bluesky_client import CREDENTIALS_FILE as BLUESKY_CREDENTIALS
from bluesky_client import BlueskyClient
from bluesky_client import sign_in as bluesky_sign_in
from brake import brake_status, clear_brake, set_brake
from channel_profile import (
    SOCIAL_PLATFORMS,
    credentials_dir,
    load_channel_profile,
    mastodon_instance,
)
from channel_status import channel_status
from engage import (
    faq_answers,
    faq_answers_by_key,
    moderate_approved,
    post_approved,
    queue_faq,
    queue_moderation,
    queue_replies,
    record_consent,
    revoke_consent,
)
from launcher import install_launcher
from lessons import STAGES as LESSON_STAGES
from lessons import lessons_due, read_lessons, record_lesson
from mastodon_client import CREDENTIALS_FILE as MASTODON_CREDENTIALS
from mastodon_client import MastodonClient
from mastodon_client import verify as mastodon_verify
from metrics import cadence, outlier_scores, write_outliers_csv
from notify import send_digest
from overview import overview
from preflight import record_answers, run_preflight, waive
from published import record_owner_post
from reply_lint import lint_replies
from retention import purge_expired
from script_features import script_features, write_features_csv
from script_process import (
    check_script,
    queue_script,
    script_is_approved,
)
from select_replies import select_replies
from sharing import share_video
from snapshot import append_snapshots, parse_instant, read_snapshots, snapshot_path
from terminal_approval import approve_interactively, open_terminal, owner_decides
from tiktok_publish import exchange_code
from tools import ToolError
from transcripts import fetch_youtube_transcript, import_transcript, read_references
from trend_score import STAGES, fit_score, trend_stage
from weekly_review import iso_week, published_videos, weekly_review, write_review
from workspace import (
    add_brand,
    add_channel,
    all_channels,
    default_start,
    find_channel,
    find_workspace,
    init_workspace,
    remember_workspace,
    rename_channel,
    resolve_channels,
    use_channel,
)
from youtube_analytics import AnalyticsClient
from youtube_comments import CommentsClient
from youtube_publish import yutu_env

from providers import ProviderError
from providers.manual import read_manual_csv
from providers.yt_official import YouTubeReader, read_api_key

# OSError covers a missing --body-file or CSV; yaml.YAMLError a hand-broken YAML file.
KNOWN_ERRORS = (ValueError, LookupError, OSError, yaml.YAMLError, ProviderError, ToolError)
MIN_TRANSCRIPTS_PER_FORMAT = 15
# Uploads pulled per competitor: the outlier score cuts this to the 30 most recent per format.
UPLOADS_PER_SNAPSHOT = 100
LAUNCHER_DIR = Path(".local") / "bin"
PASTED_PLATFORMS = {"tiktok": "TikTok", "instagram": "Instagram"}


def main(argv: list[str] | None = None) -> int:
    arguments = build_parser().parse_args(argv)
    if getattr(arguments, "start", "") is None:
        arguments.start = default_start()
    try:
        result = arguments.handler(arguments)
    except KNOWN_ERRORS as error:
        brake_on_autopilot_error(arguments, error)
        print_json({"error": str(error)})
        return 2
    print_json(result)
    return 0


def brake_on_autopilot_error(arguments, error: Exception) -> None:
    """Under autopilot, a quota, token or tool error stops the channel (design §5.2)."""
    if not os.environ.get(autopilot.AUTOPILOT_ENV) or not isinstance(
        error, ProviderError | ToolError
    ):
        return
    start = getattr(arguments, "start", None)
    try:
        channels = resolve_channels(start) if start else []
        root = find_workspace(start.absolute()) if channels else None
        for channel_md in channels:
            set_brake(
                root, load_channel_profile(channel_md)["id"], f"autopilot: {error}", now=utc_now()
            )
    except KNOWN_ERRORS:
        return


def print_json(value) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2, default=str))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="channelsmith")
    commands = parser.add_subparsers(required=True)

    init = command(commands, "init", run_init, start=False)
    init.add_argument("--root", type=Path, required=True)
    for name in ("brand", "platform", "handle", "language", "presentation"):
        init.add_argument(f"--{name}", required=True)

    command(commands, "use", run_use).add_argument("channel_id")
    command(commands, "resolve", run_resolve)
    command(commands, "profile", run_profile)
    command(commands, "status", run_status)
    command(commands, "overview", run_overview)
    command(commands, "rename", run_rename).add_argument("--handle", required=True)
    command(
        commands.add_parser("launcher").add_subparsers(required=True),
        "install",
        run_launcher_install,
        start=False,
    )
    command(commands, "doctor", run_doctor)
    command(commands, "outliers", run_outliers)
    command(commands, "retention", run_retention)
    add_snapshot_commands(commands)
    add_search_command(commands)
    add_trend_score_command(commands)
    add_trends_commands(commands)
    add_queue_commands(commands)
    add_reference_commands(commands)
    add_script_commands(commands)
    add_preflight_commands(commands)
    add_publish_commands(commands)
    add_analyze_commands(commands)
    add_engage_commands(commands)
    add_manage_commands(commands)
    add_autopilot_commands(commands)
    return parser


def add_engage_commands(commands) -> None:
    engaging = commands.add_parser("engage").add_subparsers(required=True)
    fetch = command(engaging, "fetch", run_engage_fetch)
    fetch.add_argument("--days", type=int, default=7)
    for name, handler in (("select", run_engage_select), ("lint", run_engage_lint)):
        command(engaging, name, handler).add_argument("--file", type=Path, required=True)
    queueing = command(engaging, "queue", run_engage_queue)
    queueing.add_argument("--file", type=Path, required=True, help="the drafts")
    queueing.add_argument(
        "--comments", type=Path, required=True, help="the triaged comments file the drafts answer"
    )
    faq = command(engaging, "faq", run_engage_faq)
    faq.add_argument("--question", required=True)
    faq.add_argument("--answer", required=True)
    faq.add_argument("--key", help="the question cluster, as triage writes it in `faq`")
    command(engaging, "post", run_engage_post)
    command(engaging, "moderation", run_engage_moderation).add_argument(
        "--file", type=Path, required=True
    )
    command(engaging, "moderate", run_engage_moderate)
    due = command(engaging, "due", run_engage_due)
    due.add_argument("--exit-code", action="store_true", help="exit 2 when no early pass is due")
    due.add_argument(
        "--claim", action="store_true", help="mark the due passes as started, so each runs once"
    )
    done = command(engaging, "pass-done", run_engage_pass_done)
    done.add_argument("video_id")
    done.add_argument("name", choices=("early-45", "early-4h"))


def add_manage_commands(commands) -> None:
    managing = commands.add_parser("manage").add_subparsers(required=True)
    command(managing, "queue", run_manage_queue).add_argument(
        "--file", type=Path, required=True, help="YAML: the action and its fields"
    )
    command(managing, "apply", run_manage_apply)


def add_autopilot_commands(commands) -> None:
    consenting = commands.add_parser("consent").add_subparsers(required=True)
    add_answer_argument(command(consenting, "faq-replies", run_consent_faq))
    command(consenting, "revoke", run_consent_revoke)
    braking = commands.add_parser("brake").add_subparsers(required=True)
    command(braking, "status", run_brake_status)
    command(braking, "set", run_brake_set).add_argument("--reason", required=True)
    add_answer_argument(command(braking, "clear", run_brake_clear))
    command(commands, "notify", run_notify).add_argument("--line", action="append", default=[])
    piloting = commands.add_parser("autopilot").add_subparsers(required=True)
    for name, handler in (
        ("on", run_autopilot_on),
        ("off", run_autopilot_off),
        ("check", run_autopilot_check),
    ):
        command(piloting, name, handler)


def add_analyze_commands(commands) -> None:
    analyzing = commands.add_parser("analyze").add_subparsers(required=True)
    for name, handler in (
        ("pull", run_analyze_pull),
        ("dropoffs", run_analyze_dropoffs),
        ("review", run_analyze_review),
    ):
        command(analyzing, name, handler).add_argument("--week", help="YYYY-Www; default last week")
    learning = commands.add_parser("lessons").add_subparsers(required=True)
    command(learning, "list", run_lessons_list)
    lesson = command(learning, "add", run_lessons_add)
    lesson.add_argument("idea_id")
    lesson.add_argument("--stage", choices=LESSON_STAGES, required=True)
    lesson.add_argument("--views", type=int, required=True)
    lesson.add_argument("--lesson", required=True)


def add_script_commands(commands) -> None:
    scripting = commands.add_parser("script").add_subparsers(required=True)
    for name, handler in (
        ("check", run_script_check),
        ("queue", run_script_queue),
        ("status", run_script_status),
    ):
        command(scripting, name, handler).add_argument("idea_id")


def add_preflight_commands(commands) -> None:
    checking = commands.add_parser("preflight").add_subparsers(required=True)
    command(checking, "run", run_preflight_run).add_argument("idea_id")
    answer = command(checking, "answer", run_preflight_answer)
    answer.add_argument("idea_id")
    answer.add_argument("--file", type=Path, required=True, help="YAML: {check id: {result, note}}")
    waiver = command(checking, "waive", run_preflight_waive)
    waiver.add_argument("idea_id")
    waiver.add_argument("check_id")
    waiver.add_argument("--reason", required=True, help="the owner's own words")


def add_publish_commands(commands) -> None:
    publishing = commands.add_parser("publish").add_subparsers(required=True)
    queueing = command(publishing, "queue", run_publish_queue)
    queueing.add_argument("idea_id")
    queueing.add_argument(
        "--retry", action="store_true", help="after a failed upload the owner checked in Studio"
    )
    command(publishing, "batch", run_publish_batch).add_argument("--week", required=True)
    posting = command(publishing, "run", run_publish_run)
    posting.add_argument("idea_id", nargs="?")
    posting.add_argument("--all", action="store_true", help="every approved or batch-approved item")
    record = command(publishing, "record", run_publish_record)
    record.add_argument("idea_id")
    record.add_argument("--url", required=True)
    record.add_argument("--video-id", required=True)
    record.add_argument(
        "--published-at", type=parse_instant, help="when it went live, with a time zone"
    )
    sharing = command(commands, "share", run_share)
    sharing.add_argument("idea_id")
    sharing.add_argument("--to", required=True, help="the id of a channel of the same brand")

    signing_in = commands.add_parser("auth").add_subparsers(required=True)
    command(signing_in, "youtube", run_auth_youtube)
    tiktok = command(signing_in, "tiktok", run_auth_tiktok)
    tiktok.add_argument("--code", required=True)
    tiktok.add_argument("--redirect-uri", required=True)
    command(signing_in, "bluesky", run_auth_bluesky)
    command(signing_in, "mastodon", run_auth_mastodon)
    command(commands, "mcp-config", run_mcp_config).add_argument("--write", action="store_true")


def add_reference_commands(commands) -> None:
    transcript = commands.add_parser("transcript").add_subparsers(required=True)
    command(transcript, "fetch", run_transcript_fetch).add_argument("video_id")
    imported = command(transcript, "import", run_transcript_import)
    imported.add_argument("file", type=Path, help=".vtt, .json3 or whisperX .json")
    imported.add_argument("--video-id", required=True)
    imported.add_argument("--platform", choices=("youtube", "tiktok"), required=True)
    imported.add_argument("--source-url", required=True)
    command(commands, "features", run_features)
    benchmark = command(commands, "benchmark", run_benchmark)
    benchmark.add_argument("--format", choices=("short", "long"), required=True)
    benchmark.add_argument("--marks", type=Path, help="YAML {video_id: {intro_end_s, payoff_s}}")
    add_ideas_commands(commands)


def add_ideas_commands(commands) -> None:
    backlog = commands.add_parser("ideas").add_subparsers(required=True)
    add = command(backlog, "add", run_ideas_add)
    for name in ("title", "pillar", "target-date", "source"):
        add.add_argument(f"--{name}", required=True)
    add.add_argument("--format", choices=ideas.FORMATS, required=True)
    add.add_argument("--series", help="the owner's name for a running series")
    add.add_argument("--id", help="the owner's own id; default <target date>-<slug>")
    command(backlog, "list", run_ideas_list).add_argument("--status", choices=ideas.STATUSES)
    status = command(backlog, "status", run_ideas_status)
    status.add_argument("idea_id")
    status.add_argument("status", choices=ideas.STATUSES)


def command(commands, name: str, handler, *, start: bool = True) -> argparse.ArgumentParser:
    parser = commands.add_parser(name)
    parser.set_defaults(handler=handler)
    if start:
        parser.add_argument("--start", type=Path, help="default: here, else the last workspace")
    return parser


def add_snapshot_commands(commands) -> None:
    snapshot = commands.add_parser("snapshot").add_subparsers(required=True)
    youtube = command(snapshot, "youtube", run_snapshot_youtube)
    youtube.add_argument("--own", action="store_true")
    imported = command(snapshot, "import", run_snapshot_import)
    imported.add_argument("csv", type=Path)
    imported.add_argument("--source", default="manual")


def add_search_command(commands) -> None:
    search = commands.add_parser("search").add_subparsers(required=True)
    youtube = command(search, "youtube", run_search_youtube)
    youtube.add_argument("queries", nargs="+")
    youtube.add_argument("--days", type=int, default=90)


def add_trend_score_command(commands) -> None:
    trend = command(commands, "trend-score", run_trend_score, start=False)
    for name in ("velocity", "relevance", "competition", "feasibility"):
        trend.add_argument(f"--{name}", type=float, required=True)
    trend.add_argument("--stage", choices=STAGES, help="or give the three VPH options below")
    trend.add_argument("--first-seen", type=parse_instant)
    trend.add_argument("--current-vph", type=float)
    trend.add_argument("--peak-vph", type=float)
    trend.add_argument("--baseline-uploads", type=int, required=True)


def add_trends_commands(commands) -> None:
    trends = commands.add_parser("trends").add_subparsers(required=True)
    pull = command(trends, "pull", run_trends_pull)
    pull.add_argument(
        "--source",
        action="append",
        choices=trend_sources.SOURCES,
        help="repeat for several; default: all",
    )


def add_queue_commands(commands) -> None:
    queue = commands.add_parser("queue").add_subparsers(required=True)
    add = command(queue, "add", run_queue_add)
    # A manage item runs its payload, so only `manage queue` may make one.
    hand_made = [kind for kind in approval_queue.KINDS if kind != youtube_manage.KIND]
    add.add_argument("--kind", choices=hand_made, required=True)
    add.add_argument("--title", required=True)
    add.add_argument("--body-file", type=Path, required=True)
    add.add_argument("--option", action="append", default=[])
    add.add_argument("--origin", help="the skill step that acts on the decision")
    edit = command(queue, "edit", run_queue_edit, start=False)
    edit.add_argument("path", type=Path)
    edit.add_argument("--body-file", type=Path, required=True)
    listing = command(queue, "list", run_queue_list)
    listing.add_argument("--all", action="store_true", help="every channel in the workspace")
    listing.add_argument("--status", choices=approval_queue.STATUSES, default="pending")
    approve = command(commands, "approve", run_approve)
    approve.add_argument("--all", action="store_true", help="every channel in the workspace")
    approve.add_argument("--item", help="a pending item's file name, to decide it from the chat")
    approve.add_argument("--reject", action="store_true")
    approve.add_argument("--choice", type=int, help="the option number, from 1")
    add_answer_argument(approve)


def add_answer_argument(parser) -> None:
    parser.add_argument(
        "--answer", help="the owner's words in the chat; without it, a terminal asks"
    )


def single_channel(start: Path) -> Path:
    """The one channel `start` resolves to. Raises LookupError for none or several."""
    channels = resolve_channels(start)
    if len(channels) != 1:
        raise LookupError(
            f"{start} resolves to {len(channels)} channels; run it inside one channel's directory"
            " or set a default with `use <id>`"
        )
    return channels[0]


def run_init(arguments) -> dict:
    root = init_workspace(arguments.root)
    brand_md = add_brand(root, arguments.brand)
    channel_md = add_channel(
        root,
        arguments.brand,
        platform=arguments.platform,
        handle=arguments.handle,
        language=arguments.language,
        presentation=arguments.presentation,
    )
    return {
        "workspace": str(root),
        "brand": str(brand_md),
        "channel": str(channel_md),
        "remembered": remember_workspace(root),
    }


def run_use(arguments) -> dict:
    root = find_workspace(arguments.start.absolute())
    use_channel(root, arguments.channel_id)
    return {"default_channel": arguments.channel_id, "remembered": remember_workspace(root)}


def run_rename(arguments) -> dict:
    channel_md = single_channel(arguments.start)
    root = find_workspace(channel_md)
    return {"channel": str(rename_channel(root, channel_md.parent.name, arguments.handle))}


def run_launcher_install(arguments) -> dict:
    return {"launcher": str(install_launcher(PLUGIN_ROOT, Path.home() / LAUNCHER_DIR))}


def run_resolve(arguments) -> dict:
    return {"channels": [str(path) for path in resolve_channels(arguments.start)]}


def run_profile(arguments) -> dict:
    return load_channel_profile(single_channel(arguments.start))


def run_status(arguments) -> dict:
    channels = resolve_channels(arguments.start) or workspace_channels(arguments.start)
    return {"channels": [channel_status(path) for path in channels]}


def workspace_channels(start: Path) -> list[Path]:
    return all_channels(find_workspace(start.absolute()))


def run_overview(arguments) -> dict:
    root = find_workspace(arguments.start.absolute())
    return overview(root, all_channels(root), now=utc_now())


def run_doctor(arguments) -> dict:
    now = datetime.now(UTC)
    return {
        "channels": [
            {
                "channel": path.parent.name,
                "checks": doctor.run_checks(
                    path, now=now, reach=doctor.reach_url, which=shutil.which
                ),
            }
            for path in resolve_channels(arguments.start)
        ]
    }


def run_outliers(arguments) -> dict:
    channel_dir = single_channel(arguments.start).parent
    records = read_snapshots(sorted((channel_dir / "research" / "snapshots").glob("*.jsonl")))
    scores = outlier_scores(records)
    write_outliers_csv(channel_dir / "research" / "outliers.csv", scores)
    return {
        "outliers": [score for score in scores if score["level"]],
        "scored": sum(score["score"] is not None for score in scores),
        "videos": len(scores),
        "file": str(channel_dir / "research" / "outliers.csv"),
        "cadence": channel_cadence(records),
    }


def channel_cadence(records: list[dict]) -> dict:
    published: dict[str, set] = {}
    for record in records:
        published.setdefault(record["channel_handle"], set()).add(record["published_at"])
    now = datetime.now(UTC)
    return {
        handle: cadence([parse_instant(instant) for instant in instants], now)
        for handle, instants in published.items()
    }


def run_retention(arguments) -> dict:
    deleted = [
        path
        for channel_md in resolve_channels(arguments.start)
        for path in purge(channel_md.parent)
    ]
    return {"deleted": deleted}


def purge(channel_dir: Path) -> list[str]:
    """Retention runs after every snapshot job (design §7); file names carry UTC dates."""
    return [str(path) for path in purge_expired(channel_dir, datetime.now(UTC).date())]


def youtube_reader(channel_md: Path) -> YouTubeReader:
    profile = load_channel_profile(channel_md)
    api_key = read_api_key(credentials_dir(profile["credentials"], channel_md.parent))
    return YouTubeReader(api_key, find_workspace(channel_md))


def run_snapshot_youtube(arguments) -> dict:
    """Snapshot competitors (or `--own`); a failing handle is reported, the rest are kept."""
    channel_md = single_channel(arguments.start)
    if arguments.own:
        profile = load_channel_profile(channel_md)
        if profile["platform"] != "youtube":
            raise ValueError("snapshot youtube --own needs a YouTube channel")
        handles = [profile["handle"]]
        directory = channel_md.parent / "analytics" / "snapshots"
    else:
        handles = approved_competitors(channel_md.parent)
        directory = channel_md.parent / "research" / "snapshots"

    reader = youtube_reader(channel_md)
    records, errors = [], []
    for handle in handles:
        try:
            records += snapshot_handle(reader, handle)
        except ProviderError as error:
            errors.append({"handle": handle, "error": str(error)})
    path = snapshot_path(directory, datetime.now(UTC))
    append_snapshots(path, records)
    return {
        "file": str(path),
        "channels": len(handles),
        "records": len(records),
        "errors": errors,
        "deleted": purge(channel_md.parent),
    }


def snapshot_handle(reader: YouTubeReader, handle: str) -> list[dict]:
    channel = reader.channel_by_handle(handle)
    upload_ids = reader.upload_ids(channel["uploads_playlist"], limit=UPLOADS_PER_SNAPSHOT)
    return reader.video_records(upload_ids, channel=channel)


def approved_competitors(channel_dir: Path) -> list[str]:
    """Handles of `approved: true` YouTube entries in `research/competitors.yaml`.

    Raises LookupError when the file is missing, ValueError when it is not a list of entries
    that each have a handle.
    """
    path = channel_dir / "research" / "competitors.yaml"
    if not path.is_file():
        raise LookupError(f"{path} is missing: approve competitors first (H5)")
    entries = yaml.safe_load(path.read_text(encoding="utf-8")) or []
    if not isinstance(entries, list) or not all(
        isinstance(entry, dict) and entry.get("handle") for entry in entries
    ):
        raise ValueError(f"{path} must be a list of entries, each with a handle")
    return [
        entry["handle"]
        for entry in entries
        if entry.get("approved") is True and entry.get("platform", "youtube") == "youtube"
    ]


def run_snapshot_import(arguments) -> dict:
    channel_md = single_channel(arguments.start)
    now = datetime.now(UTC)
    records = read_manual_csv(arguments.csv, source=arguments.source, fetched_at=now)
    path = snapshot_path(channel_md.parent / "research" / "snapshots", now)
    append_snapshots(path, records)
    return {"file": str(path), "records": len(records), "deleted": purge(channel_md.parent)}


def run_search_youtube(arguments) -> dict:
    """Candidate channels ranked by search hits, with handle, subscribers and upload count."""
    channel_md = single_channel(arguments.start)
    language = load_channel_profile(channel_md)["language"]
    reader = youtube_reader(channel_md)
    published_after = datetime.now(UTC) - timedelta(days=arguments.days)

    candidates: dict[str, dict] = {}
    errors = []
    for query in arguments.queries:
        try:
            videos = reader.search_videos(
                query, published_after=published_after, relevance_language=language
            )
        except ProviderError as error:
            errors.append({"query": query, "error": str(error)})
            continue
        for video in videos:
            candidate = candidates.setdefault(
                video["channel_id"], {"channel_id": video["channel_id"], "hits": 0, "titles": []}
            )
            candidate["hits"] += 1
            candidate["titles"].append(video["title"])

    for summary in reader.channels_by_ids(list(candidates)) if candidates else []:
        candidates[summary["channel_id"]].update(summary)
    ranked = sorted(candidates.values(), key=lambda item: -item["hits"])
    return {"candidates": ranked, "errors": errors}


def run_trend_score(arguments) -> dict:
    return fit_score(
        velocity=arguments.velocity,
        relevance=arguments.relevance,
        competition=arguments.competition,
        feasibility=arguments.feasibility,
        stage=chosen_stage(arguments),
        baseline_uploads=arguments.baseline_uploads,
    )


def chosen_stage(arguments) -> str:
    """`--stage`, or the stage computed from first-seen and VPH (design §8.3)."""
    vph_inputs = (arguments.first_seen, arguments.current_vph, arguments.peak_vph)
    if arguments.stage and not any(value is not None for value in vph_inputs):
        return arguments.stage
    if arguments.stage is None and all(value is not None for value in vph_inputs):
        return trend_stage(arguments.first_seen, datetime.now(UTC), *vph_inputs[1:])
    raise ValueError("give either --stage, or all of --first-seen, --current-vph and --peak-vph")


def run_trends_pull(arguments) -> dict:
    """Today's keyless hot-topic signals into `trends/signals/`; a failing feed is reported."""
    channel_md = single_channel(arguments.start)
    now = utc_now()
    pulled = trend_sources.pull_signals(
        load_channel_profile(channel_md),
        sources=list(dict.fromkeys(arguments.source or trend_sources.SOURCES)),
        fetch=trend_sources.fetch_url,
        now=now,
    )
    if not pulled["signals"]:
        reasons = "; ".join(f"{error['source']}: {error['error']}" for error in pulled["errors"])
        raise ProviderError(f"every trend feed failed: {reasons}")
    paths = trend_sources.write_signals(channel_md.parent, pulled, now=now)
    return {"files": [str(path) for path in paths], "errors": pulled["errors"]}


def run_queue_add(arguments) -> dict:
    path = approval_queue.add_item(
        single_channel(arguments.start).parent,
        kind=arguments.kind,
        title=arguments.title,
        body=arguments.body_file.read_text(encoding="utf-8"),
        options=arguments.option,
        origin=arguments.origin,
    )
    return {"path": str(path)}


def run_queue_edit(arguments) -> dict:
    return approval_queue.edit_item(
        arguments.path, body=arguments.body_file.read_text(encoding="utf-8")
    )


def run_queue_list(arguments) -> dict:
    channels = queue_channels(arguments.start, everything=arguments.all)
    return {
        "items": [
            item
            for path in channels
            for item in approval_queue.items(path.parent, status=arguments.status)
        ]
    }


def queue_channels(start: Path, *, everything: bool) -> list[Path]:
    """Raises LookupError when no channel is chosen: an empty list would read as "nothing waits"."""
    channels = workspace_channels(start) if everything else resolve_channels(start)
    if not channels and not everything:
        raise LookupError(f"no channel chosen in {start}: pass --all, or run `use <id>` once")
    return channels


def run_approve(arguments) -> dict:
    """Record the owner's chat answer on one item, or ask about each pending item in a terminal."""
    if arguments.item:
        return approve_from_chat(arguments)
    channels = queue_channels(arguments.start, everything=arguments.all)
    items = approval_queue.list_pending([path.parent for path in channels])
    with open_terminal() as tty:
        results = approve_interactively(
            items, tty=tty, now=datetime.now(UTC), already_covered=is_covered_by_batch
        )
    return {"results": results}


def approve_from_chat(arguments) -> dict:
    refuse_unattended()
    if not arguments.answer:
        raise ValueError("--item needs --answer: the owner's own words in the chat")
    queue = single_channel(arguments.start).parent / "queue"
    decided = owner_decides(
        queue / Path(arguments.item).name,
        "reject" if arguments.reject else "approve",
        answer=arguments.answer,
        choice=arguments.choice,
        now=datetime.now(UTC),
    )
    return {"status": decided["status"], "choice": decided.get("choice")}


def refuse_unattended() -> None:
    if os.environ.get(autopilot.AUTOPILOT_ENV):
        raise ValueError("an unattended run cannot answer for the owner: it waits for them")


class ChatAnswer(io.StringIO):
    """The owner's chat answer, read where a terminal would be asked; the prompt is dropped."""

    def write(self, text: str) -> int:
        return len(text)

    def readline(self, *args) -> str:
        # One answer covers every channel the command asks about.
        return self.getvalue()


def owner_reply(arguments) -> io.TextIOBase:
    """The owner's answer from the chat (`--answer`), else their terminal."""
    if arguments.answer is None:
        return open_terminal()
    refuse_unattended()
    return ChatAnswer(arguments.answer + "\n")


def is_covered_by_batch(item: dict) -> bool:
    """A batch approved a moment ago already approves this pending publish item."""
    if item["kind"] != "publish":
        return False
    channel_dir = Path(item["path"]).parent.parent
    mode = load_channel_profile(channel_dir / "channel.md")["auto_approve"]["publish"]
    return publish.is_approved(item, mode=mode, batches=publish.publish_batches(channel_dir))


def today():
    return datetime.now(UTC).date()


def idea_video_dir(start: Path, idea_id: str) -> Path:
    if not ideas.IDEA_ID.fullmatch(idea_id):
        raise ValueError(f"not an idea id (letters, digits, - and _): {idea_id!r}")
    return single_channel(start).parent / "videos" / idea_id


def run_transcript_fetch(arguments) -> dict:
    """Fetch a reference transcript, unless the owner set `providers.transcripts: manual`."""
    channel_md = single_channel(arguments.start)
    profile = load_channel_profile(channel_md)
    if profile["providers"]["transcripts"] == "manual":
        raise ValueError("providers.transcripts is manual: paste it and use `transcript import`")
    language = profile["language"].split("-")[0]
    path = fetch_youtube_transcript(
        channel_md.parent, arguments.video_id, language=language, today=today()
    )
    return {"file": str(path)}


def run_transcript_import(arguments) -> dict:
    channel_dir = single_channel(arguments.start).parent
    path = import_transcript(
        channel_dir,
        arguments.file,
        platform=arguments.platform,
        video_id=arguments.video_id,
        source_url=arguments.source_url,
        today=today(),
    )
    return {"file": str(path)}


def run_features(arguments) -> dict:
    """§8.4 features of every reference script, and which formats are still low-confidence."""
    channel_md = single_channel(arguments.start)
    references = read_references(channel_md.parent)
    rows = [script_features(reference) for reference in references]
    write_features_csv(channel_md.parent / "research" / "script-features.csv", rows)
    counts = dict.fromkeys(load_channel_profile(channel_md)["formats"], 0)
    for row in rows:
        counts[row["format"]] = counts.get(row["format"], 0) + 1
    low = {name: count < MIN_TRANSCRIPTS_PER_FORMAT for name, count in counts.items()}
    return {"rows": rows, "transcripts_per_format": counts, "low_confidence": low}


def run_benchmark(arguments) -> dict:
    """Bands over the reference scripts of outliers (3× or more) of one format."""
    channel_dir = single_channel(arguments.start).parent
    outlier_ids = notable_outliers(channel_dir / "research" / "outliers.csv")
    marks = yaml.safe_load(arguments.marks.read_text(encoding="utf-8")) if arguments.marks else {}
    marks = require_mapping(marks or {}, "--marks (video_id → {intro_end_s, payoff_s})")
    rows = [
        benchmark_features(reference, (marks or {}).get(reference["video_id"]))
        for reference in read_references(channel_dir)
        if reference["video_id"] in outlier_ids
    ]
    rows = [row for row in rows if row and row["format"] == arguments.format]
    bands = benchmark_bands(rows, outliers=len(rows), computed_on=today())
    write_benchmark(channel_dir / "research" / "benchmark" / arguments.format, rows, bands)
    return bands


def require_mapping(value, label: str) -> dict:
    """`value` when it is a YAML mapping. Raises ValueError naming `label` otherwise."""
    if isinstance(value, dict):
        return value
    raise ValueError(f"{label} must be a mapping")


def notable_outliers(path: Path) -> set[str]:
    if not path.is_file():
        raise LookupError(f"{path} is missing: run `outliers` first")
    with path.open(encoding="utf-8") as file:
        return {
            row["video_id"]
            for row in csv.DictReader(file)
            if row.get("level") in {"notable", "study"}
        }


def run_ideas_add(arguments) -> dict:
    return ideas.add_idea(
        single_channel(arguments.start).parent,
        title=arguments.title,
        pillar=arguments.pillar,
        format=arguments.format,
        target_date=arguments.target_date,
        source=arguments.source,
        series=arguments.series,
        idea_id=arguments.id,
    )


def run_ideas_list(arguments) -> dict:
    return {"ideas": ideas.list_ideas(single_channel(arguments.start).parent, arguments.status)}


def run_ideas_status(arguments) -> dict:
    return ideas.set_status(
        single_channel(arguments.start).parent, arguments.idea_id, arguments.status
    )


def run_script_check(arguments) -> dict:
    return check_script(idea_channel_dir(arguments), arguments.idea_id)


def idea_channel_dir(arguments) -> Path:
    """The channel's folder, once the idea id is known to be safe as a folder name."""
    return idea_video_dir(arguments.start, arguments.idea_id).parent.parent


def run_script_queue(arguments) -> dict:
    return {"path": str(queue_script(idea_channel_dir(arguments), arguments.idea_id))}


def run_script_status(arguments) -> dict:
    return {"approved": script_is_approved(idea_channel_dir(arguments), arguments.idea_id)}


def run_preflight_run(arguments) -> dict:
    channel_md = idea_channel_dir(arguments) / "channel.md"
    return run_preflight(channel_md, arguments.idea_id, now=utc_now())


def run_preflight_answer(arguments) -> dict:
    channel_md = idea_channel_dir(arguments) / "channel.md"
    answers = yaml.safe_load(arguments.file.read_text(encoding="utf-8"))
    return record_answers(channel_md, arguments.idea_id, answers, now=utc_now())


def run_preflight_waive(arguments) -> dict:
    channel_md = idea_channel_dir(arguments) / "channel.md"
    return waive(channel_md, arguments.idea_id, arguments.check_id, arguments.reason, now=utc_now())


def run_share(arguments) -> dict:
    channel_md = idea_channel_dir(arguments) / "channel.md"
    target = find_channel(find_workspace(channel_md), arguments.to)
    return {"folder": str(share_video(channel_md, arguments.idea_id, target, now=utc_now()))}


def run_lessons_list(arguments) -> dict:
    channel_md = single_channel(arguments.start)
    platform = load_channel_profile(channel_md)["platform"]
    return {
        "due": lessons_due(channel_md.parent, platform, now=utc_now()),
        "lessons": read_lessons(channel_md.parent),
    }


def run_lessons_add(arguments) -> dict:
    channel_dir = idea_channel_dir(arguments)
    return record_lesson(
        channel_dir,
        load_channel_profile(channel_dir / "channel.md")["platform"],
        arguments.idea_id,
        stage=arguments.stage,
        views=arguments.views,
        lesson=arguments.lesson,
        now=utc_now(),
    )


def run_publish_queue(arguments) -> dict:
    idea_video_dir(arguments.start, arguments.idea_id)
    path = publish.queue_publish(
        single_channel(arguments.start),
        arguments.idea_id,
        now=datetime.now(UTC),
        retry=arguments.retry,
    )
    return {"path": str(path)}


def run_publish_batch(arguments) -> dict:
    return {"path": str(publish.queue_batch(single_channel(arguments.start), week=arguments.week))}


def run_publish_run(arguments) -> dict:
    """Post each approved item; one failure is reported and the others still run."""
    if not arguments.all and not arguments.idea_id:
        raise ValueError("name an idea id, or pass --all")
    channel_md = single_channel(arguments.start)
    candidates = [
        item
        for item in approval_queue.items(channel_md.parent, kind="publish")
        if item["status"] in {"pending", "approved"}
        and (arguments.all or (item.get("payload") or {}).get("idea_id") == arguments.idea_id)
    ]
    if arguments.idea_id and not candidates:
        raise LookupError(f"no pending or approved publish item for {arguments.idea_id}")
    results, errors = [], []
    for item in candidates:
        try:
            outcome = publish.run_publish(channel_md, Path(item["path"]), now=datetime.now(UTC))
            results.append({"item": item["path"], **outcome})
        except (*KNOWN_ERRORS, TypeError, AttributeError) as error:
            errors.append({"item": item["path"], "error": f"{type(error).__name__}: {error}"})
    return {"results": results, "errors": errors}


def run_publish_record(arguments) -> dict:
    video = idea_video_dir(arguments.start, arguments.idea_id) / publish.VIDEO_FILE
    channel_md = single_channel(arguments.start)
    path = record_owner_post(
        channel_md.parent,
        arguments.idea_id,
        platform=load_channel_profile(channel_md)["platform"],
        url=arguments.url,
        video_id=arguments.video_id,
        now=datetime.now(UTC),
        published_at=arguments.published_at,
        duration_s=known_seconds(video),
        sha256=publish.sha256(video) if video.is_file() else None,
    )
    return {"file": str(path)}


def known_seconds(video: Path) -> float | None:
    """None when the length cannot be read: a post that is live is recorded without it."""
    try:
        return publish.video_seconds(video) if video.is_file() else None
    except (ValueError, ToolError):
        return None


def channel_credentials(start: Path) -> Path:
    channel_md = single_channel(start)
    return credentials_dir(load_channel_profile(channel_md)["credentials"], channel_md.parent)


def run_auth_youtube(arguments) -> dict:
    """Sign in with yutu in this terminal (it opens a browser or prints a URL to paste back)."""
    credentials = channel_credentials(arguments.start)
    env = {**os.environ, **yutu_env(credentials)}
    completed = subprocess.run(youtube_auth_argv(credentials), check=False, env=env)
    if completed.returncode != 0:
        raise ToolError(f"auth: yutu auth exit {completed.returncode}")
    now = datetime.now(UTC)
    record_auth(credentials, "youtube", now)
    return {"platform": "youtube", "signed_in": now.isoformat()}


def run_auth_tiktok(arguments) -> dict:
    """Trade the code from TikTok's sign-in page for tokens (PKCE and redirect rules unverified)."""
    credentials = channel_credentials(arguments.start)
    now = datetime.now(UTC)
    token = exchange_code(credentials, arguments.code, arguments.redirect_uri, now=now)
    record_auth(credentials, "tiktok", now)
    return {"platform": "tiktok", "refresh_expires_at": token["refresh_expires_at"]}


def run_auth_bluesky(arguments) -> dict:
    """Save the channel's Bluesky app password, typed unseen in the owner's terminal, once it signs in."""
    channel_md = social_channel(arguments.start, "bluesky")
    handle = load_channel_profile(channel_md)["handle"][1:]
    password = ask_owner_secret(
        f"App password for @{handle} (Bluesky: Settings > Privacy and security > App passwords): "
    )
    session = bluesky_sign_in(handle, password)
    if session["handle"].lower() != handle.lower():
        raise ValueError(
            f"that app password signs in as @{session['handle']}, not @{handle}: nothing saved"
        )
    return save_sign_in(
        channel_md, "bluesky", BLUESKY_CREDENTIALS, {"handle": handle, "app_password": password}
    )


def run_auth_mastodon(arguments) -> dict:
    """Save the channel's Mastodon access token, typed unseen in the owner's terminal, once it works."""
    channel_md = social_channel(arguments.start, "mastodon")
    handle = load_channel_profile(channel_md)["handle"]
    instance = mastodon_instance(handle)
    user = handle[1:].partition("@")[0]
    confirm_instance(instance)
    token = ask_owner_secret(
        f"Access token for {handle} (https://{instance}/settings/applications, scopes "
        "read:accounts read:notifications read:statuses write:statuses): "
    )
    acct = str(mastodon_verify(instance, token).get("acct", ""))
    if acct.lower() not in (user.lower(), f"{user}@{instance}".lower()):
        raise ValueError(f"that token belongs to @{acct}, not {handle}: nothing saved")
    return save_sign_in(
        channel_md, "mastodon", MASTODON_CREDENTIALS, {"instance": instance, "access_token": token}
    )


def confirm_instance(instance: str) -> None:
    """The owner types the instance back: the token is about to be sent there, and channel.md,
    where the handle names it, is a file the agent can edit."""
    with open_terminal() as tty:
        tty.write(f"The token will be sent to https://{instance}\nType that instance to confirm: ")
        tty.flush()
        typed = tty.readline().strip().lower()
    if typed != instance:
        raise ValueError(
            f"instance not confirmed ({typed!r} is not {instance!r}): nothing sent or saved"
        )


def social_channel(start: Path, platform: str) -> Path:
    channel_md = single_channel(start)
    if load_channel_profile(channel_md)["platform"] != platform:
        raise ValueError(f"{channel_md.parent.name} is not a {platform} channel")
    return channel_md


def ask_owner_secret(prompt: str) -> str:
    """A secret the owner types in their own terminal, without echo; refused in the agent's shell."""
    with open_terminal():
        secret = getpass.getpass(prompt).strip()
    if not secret:
        raise ValueError("nothing typed: nothing saved")
    return secret


def save_sign_in(channel_md: Path, platform: str, file_name: str, secret: dict) -> dict:
    credentials = credentials_dir(
        load_channel_profile(channel_md)["credentials"], channel_md.parent
    )
    save_secret(credentials / file_name, secret)
    now = datetime.now(UTC)
    record_auth(credentials, platform, now)
    return {
        "platform": platform,
        "signed_in": now.isoformat(),
        "saved": str(credentials / file_name),
    }


def run_mcp_config(arguments) -> dict:
    """yutu MCP servers, one per YouTube channel; `--write` merges them into the workspace .mcp.json."""
    root = find_workspace(arguments.start.absolute())
    config = mcp_config(root)
    if arguments.write:
        path = root / ".mcp.json"
        existing = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
        existing.setdefault("mcpServers", {}).update(config["mcpServers"])
        path.write_text(json.dumps(existing, indent=2), encoding="utf-8")
    return config


def utc_now() -> datetime:
    return datetime.now(UTC)


def analytics_client(channel_md: Path) -> AnalyticsClient:
    return AnalyticsClient(
        credentials_dir(load_channel_profile(channel_md)["credentials"], channel_md.parent)
    )


def analyze_week(arguments, now: datetime) -> str:
    return arguments.week or iso_week(now - timedelta(days=7))


def refuse_social(channel_md: Path) -> None:
    platform = load_channel_profile(channel_md)["platform"]
    if platform in SOCIAL_PLATFORMS:
        raise ValueError(f"{platform} channels have no videos to analyze")
    if platform == "instagram":
        raise ValueError("no Instagram numbers reach this plugin: note views with `lessons add`")


def run_analyze_pull(arguments) -> dict:
    """The week's YouTube Analytics and the retention curves now due (design §8.8)."""
    channel_md = single_channel(arguments.start)
    refuse_social(channel_md)
    if load_channel_profile(channel_md)["platform"] != "youtube":
        raise ValueError(
            "TikTok has no analytics API here: the owner drops the Studio export in "
            "analytics/tiktok-export/ (videos-<week>.csv, countries-<week>.csv)"
        )
    now = utc_now()
    return pull_week(
        channel_md.parent, analytics_client(channel_md), week=analyze_week(arguments, now), now=now
    )


def run_analyze_dropoffs(arguments) -> dict:
    now = utc_now()
    channel_md = single_channel(arguments.start)
    refuse_social(channel_md)
    if load_channel_profile(channel_md)["platform"] != "youtube":
        raise ValueError(
            "TikTok gives no retention curve outside TikTok Studio: drop-offs are YouTube only"
        )
    return write_dropoffs(channel_md.parent, week=analyze_week(arguments, now), now=now)


def run_analyze_review(arguments) -> dict:
    now = utc_now()
    channel_md = single_channel(arguments.start)
    week = analyze_week(arguments, now)
    platform = load_channel_profile(channel_md)["platform"]
    review = weekly_review(channel_md.parent, week=week, platform=platform, now=now)
    path = channel_md.parent / "analytics" / f"review-{week}.md"
    write_review(path, review)
    return {"file": str(path), **review}


crontab_runner = autopilot.run_crontab


def comments_client(channel_md: Path) -> CommentsClient:
    profile = load_channel_profile(channel_md)
    credentials = credentials_dir(profile["credentials"], channel_md.parent)
    return CommentsClient(credentials, find_workspace(channel_md))


def social_client(channel_md: Path) -> BlueskyClient | MastodonClient:
    profile = load_channel_profile(channel_md)
    credentials = credentials_dir(profile["credentials"], channel_md.parent)
    return (
        BlueskyClient(credentials)
        if profile["platform"] == "bluesky"
        else MastodonClient(credentials)
    )


def youtube_channel(channel_md: Path) -> None:
    platform = load_channel_profile(channel_md)["platform"]
    if platform in PASTED_PLATFORMS:
        raise ValueError(
            f"{PASTED_PLATFORMS[platform]} has no comment API here: paste the comments into comments/<date>.json and replies go to a paste sheet"
        )
    if platform != "youtube":
        raise ValueError(
            f"comment moderation runs on YouTube only: on {platform}, hide or block in the app"
        )


def read_json_file(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def run_engage_fetch(arguments) -> dict:
    """The last days' unanswered comments and the held ones, into `comments/<date>.json`."""
    channel_md = single_channel(arguments.start)
    now = utc_now()
    since = now - timedelta(days=arguments.days)
    if load_channel_profile(channel_md)["platform"] in SOCIAL_PLATFORMS:
        comments = social_client(channel_md).comments(since=since)
        data = {"fetched_at": now.isoformat(), "comments": comments, "held": []}
    else:
        data = {"fetched_at": now.isoformat(), **youtube_comments(channel_md, since)}
    path = channel_md.parent / "comments" / f"{now.date().isoformat()}.json"
    data["comments"] = keep_triage(path, data["comments"])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    return {"file": str(path), "comments": len(data["comments"]), "held": len(data["held"])}


def youtube_comments(channel_md: Path, since: datetime) -> dict:
    youtube_channel(channel_md)
    client = comments_client(channel_md)
    channel_id = client.my_channel_id()
    return {
        "comments": client.threads(channel_id, since=since),
        "held": [
            {**held, "held": status}
            for status in ("heldForReview", "likelySpam")
            for held in client.held(channel_id, status)
        ],
    }


def keep_triage(path: Path, comments: list[dict]) -> list[dict]:
    """A second fetch on the same day keeps the triage already written for a comment."""
    earlier = (
        {row["comment_id"]: row for row in read_json_file(path).get("comments", [])}
        if path.is_file()
        else {}
    )
    return [
        {
            **comment,
            **{k: v for k, v in earlier.get(comment["comment_id"], {}).items() if k not in comment},
        }
        for comment in comments
    ]


def run_engage_select(arguments) -> dict:
    channel_md = single_channel(arguments.start)
    profile = load_channel_profile(channel_md)
    comments = read_json_file(arguments.file)["comments"]
    live = {
        str(record.get("video_id")): parse_instant(str(record["go_live_at"]))
        for record in published_videos(channel_md.parent, profile["platform"], utc_now())
    }
    answered = set(faq_answers_by_key(channel_md.parent))
    return select_replies(
        comments, platform=profile["platform"], now=utc_now(), video_live_at=live, answered=answered
    )


def run_engage_lint(arguments) -> dict:
    channel_md = single_channel(arguments.start)
    answers = frozenset(faq_answers(channel_md.parent))
    return {"findings": lint_replies(read_json_file(arguments.file), faq_answers=answers)}


def run_engage_queue(arguments) -> dict:
    channel_md = single_channel(arguments.start)
    result = queue_replies(
        channel_md, read_json_file(arguments.file), comments=arguments.comments, now=utc_now()
    )
    return {
        "auto": str(result["auto"]) if result["auto"] else None,
        "pending": str(result["pending"]) if result["pending"] else None,
        "skipped": result["skipped"],
    }


def run_engage_faq(arguments) -> dict:
    channel_md = single_channel(arguments.start)
    path = queue_faq(
        channel_md,
        question=arguments.question,
        answer=arguments.answer,
        key=arguments.key,
        now=utc_now(),
    )
    return {"item": str(path)}


def run_engage_post(arguments) -> dict:
    channel_md = single_channel(arguments.start)
    platform = load_channel_profile(channel_md)["platform"]
    client = None
    if platform == "youtube":
        client = comments_client(channel_md)
    if platform in SOCIAL_PLATFORMS:
        client = social_client(channel_md)
    return post_approved(channel_md, client=client, now=utc_now())


def run_engage_moderation(arguments) -> dict:
    channel_md = single_channel(arguments.start)
    youtube_channel(channel_md)
    return {
        "item": str(queue_moderation(channel_md, read_json_file(arguments.file), now=utc_now()))
    }


def run_engage_moderate(arguments) -> dict:
    channel_md = single_channel(arguments.start)
    youtube_channel(channel_md)
    return moderate_approved(channel_md, client=comments_client(channel_md), now=utc_now())


def run_engage_due(arguments) -> dict:
    """Early comment passes due now across the channels `--start` resolves to."""
    now = utc_now()
    due = [
        {"channel": str(channel_md), **entry}
        for channel_md in queue_channels(arguments.start, everything=True)
        for entry in early_passes_due(channel_md.parent, now=now)
    ]
    if arguments.exit_code and not due:
        raise LookupError("no early comment pass is due")
    if arguments.claim:
        for entry in due:
            record_pass(Path(entry["channel"]).parent, entry["video_id"], entry["pass"], now=now)
    return {"due": due}


def run_engage_pass_done(arguments) -> dict:
    record_pass(
        single_channel(arguments.start).parent, arguments.video_id, arguments.name, now=utc_now()
    )
    return {"recorded": arguments.name}


def run_manage_queue(arguments) -> dict:
    action = yaml.safe_load(arguments.file.read_text(encoding="utf-8"))
    return {"path": str(youtube_manage.queue_action(single_channel(arguments.start), action))}


def run_manage_apply(arguments) -> dict:
    return youtube_manage.apply_approved(single_channel(arguments.start), now=utc_now())


def run_consent_faq(arguments) -> dict:
    """The owner's express consent to FAQ auto-replies, in their own words (§5.2)."""
    credentials = channel_credentials(arguments.start)
    with owner_reply(arguments) as tty:
        return record_consent(credentials, tty=tty, now=utc_now())


def run_consent_revoke(arguments) -> dict:
    return revoke_consent(channel_credentials(arguments.start))


def channel_ids(start: Path) -> tuple[Path, list[str]]:
    root = find_workspace(start.absolute())
    return root, [load_channel_profile(path)["id"] for path in resolve_channels(start)]


def run_brake_status(arguments) -> dict:
    root, ids = channel_ids(arguments.start)
    return {"brakes": {channel_id: brake_status(root, channel_id) for channel_id in ids}}


def run_brake_set(arguments) -> dict:
    root, ids = channel_ids(arguments.start)
    return {
        "brakes": {
            channel_id: set_brake(root, channel_id, arguments.reason, now=utc_now())
            for channel_id in ids
        }
    }


def run_brake_clear(arguments) -> dict:
    root, ids = channel_ids(arguments.start)
    cleared, kept = [], []
    with owner_reply(arguments) as tty:
        for channel_id in ids:
            try:
                clear_brake(root, channel_id, tty=tty)
                cleared.append(channel_id)
            except ValueError:
                kept.append(channel_id)
    return {"cleared": cleared, "still_braked": kept}


def run_notify(arguments) -> dict:
    channel_md = single_channel(arguments.start)
    profile = load_channel_profile(channel_md)
    return send_digest(
        profile, credentials_dir(profile["credentials"], channel_md.parent), arguments.line
    )


def run_autopilot_on(arguments) -> dict:
    root = find_workspace(arguments.start.absolute())
    return autopilot.install(root, Path(__file__).resolve().parent.parent, runner=crontab_runner)


def run_autopilot_off(arguments) -> dict:
    return autopilot.remove(runner=crontab_runner)


def run_autopilot_check(arguments) -> dict:
    """Which channels may run unattended; exit 2 when the brake stops every one."""
    root = find_workspace(arguments.start.absolute())
    channels = queue_channels(arguments.start, everything=True)
    braked, ready = {}, []
    for channel_md in channels:
        channel_id = load_channel_profile(channel_md)["id"]
        status = brake_status(root, channel_id)
        if status:
            braked[channel_id] = status
        else:
            ready.append(channel_id)
    if not channels:
        raise LookupError(f"no channel under {root} for autopilot to run")
    if not ready:
        raise ValueError(
            "the safety brake stops every channel: "
            + "; ".join(f"{key}: {value['reason']}" for key, value in braked.items())
        )
    return {"ready": ready, "braked": braked}


if __name__ == "__main__":
    sys.exit(main())
