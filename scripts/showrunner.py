"""The one CLI every showrunner skill and command calls. Prints JSON; exit 2 on a known error.

Usage: python3 "${CLAUDE_PLUGIN_ROOT}/scripts/showrunner.py" <command> [options]
"""

import argparse
import csv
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
import doctor
import ideas
import publish
import yaml
from analyze import IDEA_ID, pull_week, write_dropoffs
from auth import mcp_config, record_auth, youtube_auth_argv
from benchmark import benchmark_bands, benchmark_features, write_benchmark
from channel_profile import credentials_dir, load_channel_profile
from channel_status import channel_status
from metrics import cadence, outlier_scores, write_outliers_csv
from package import chapters
from produce import prepare_voice, produce_faceless
from published import record_owner_post
from qc_pacing import qc_report, write_qc_report
from retention import purge_expired
from review_check import validate_claims
from script_features import script_features, write_features_csv
from script_format import parse_script
from script_lint import lint_script
from snapshot import append_snapshots, parse_instant, read_snapshots, snapshot_path
from speech import listen_report, write_wps_measured
from terminal_approval import approve_interactively, open_terminal
from tiktok_publish import exchange_code
from tools import ToolError, ffprobe_json
from transcripts import fetch_youtube_transcript, import_transcript, read_references
from trend_score import STAGES, fit_score, trend_stage
from weekly_review import iso_week, weekly_review, write_review
from workspace import (
    add_brand,
    add_channel,
    find_workspace,
    init_workspace,
    resolve_channels,
    use_channel,
)
from youtube_analytics import AnalyticsClient
from youtube_publish import yutu_env

from providers import ProviderError
from providers.manual import read_manual_csv
from providers.yt_official import YouTubeReader, read_api_key

# OSError covers a missing --body-file or CSV; yaml.YAMLError a hand-broken YAML file.
KNOWN_ERRORS = (ValueError, LookupError, OSError, yaml.YAMLError, ProviderError, ToolError)
MIN_TRANSCRIPTS_PER_FORMAT = 15
# Uploads pulled per competitor: the outlier score cuts this to the 30 most recent per format.
UPLOADS_PER_SNAPSHOT = 100


def main(argv: list[str] | None = None) -> int:
    arguments = build_parser().parse_args(argv)
    try:
        result = arguments.handler(arguments)
    except KNOWN_ERRORS as error:
        print_json({"error": str(error)})
        return 2
    print_json(result)
    return 0


def print_json(value) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2, default=str))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="showrunner")
    commands = parser.add_subparsers(required=True)

    init = command(commands, "init", run_init, start=False)
    init.add_argument("--root", type=Path, required=True)
    for name in ("brand", "platform", "handle", "language", "presentation"):
        init.add_argument(f"--{name}", required=True)

    command(commands, "use", run_use).add_argument("channel_id")
    command(commands, "resolve", run_resolve)
    command(commands, "profile", run_profile)
    command(commands, "status", run_status)
    command(commands, "doctor", run_doctor)
    command(commands, "outliers", run_outliers)
    command(commands, "retention", run_retention)
    add_snapshot_commands(commands)
    add_search_command(commands)
    add_trend_score_command(commands)
    add_queue_commands(commands)
    add_production_commands(commands)
    add_publish_commands(commands)
    add_analyze_commands(commands)
    return parser


def add_analyze_commands(commands) -> None:
    analyzing = commands.add_parser("analyze").add_subparsers(required=True)
    for name, handler in (
        ("pull", run_analyze_pull),
        ("dropoffs", run_analyze_dropoffs),
        ("review", run_analyze_review),
    ):
        command(analyzing, name, handler).add_argument("--week", help="YYYY-Www; default last week")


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

    signing_in = commands.add_parser("auth").add_subparsers(required=True)
    command(signing_in, "youtube", run_auth_youtube)
    tiktok = command(signing_in, "tiktok", run_auth_tiktok)
    tiktok.add_argument("--code", required=True)
    tiktok.add_argument("--redirect-uri", required=True)
    command(commands, "mcp-config", run_mcp_config).add_argument("--write", action="store_true")


def add_production_commands(commands) -> None:
    transcript = commands.add_parser("transcript").add_subparsers(required=True)
    command(transcript, "fetch", run_transcript_fetch).add_argument("video_id")
    imported = command(transcript, "import", run_transcript_import)
    imported.add_argument("file", type=Path, help=".vtt, .json3 or whisperX .json")
    imported.add_argument("--video-id", required=True)
    imported.add_argument("--platform", choices=("youtube", "tiktok"), required=True)
    imported.add_argument("--source-url", required=True)
    command(commands, "features", run_features)
    command(commands, "lint", run_lint).add_argument("idea_id")
    command(commands, "voice", run_voice).add_argument("idea_id")
    listen = command(commands, "listen", run_listen)
    listen.add_argument("idea_id")
    listen.add_argument("--whisperx-json", type=Path, help="default: the voice step's voice.json")
    benchmark = command(commands, "benchmark", run_benchmark)
    benchmark.add_argument("--format", choices=("short", "long"), required=True)
    benchmark.add_argument("--marks", type=Path, help="YAML {video_id: {intro_end_s, payoff_s}}")
    command(commands, "make", run_make).add_argument("idea_id")
    command(commands, "qc", run_qc).add_argument("idea_id")
    review = command(commands, "review-check", run_review_check)
    review.add_argument("idea_id")
    review.add_argument("--claims", type=Path, required=True)
    command(commands, "chapters", run_chapters).add_argument("idea_id")
    add_ideas_commands(commands)


def add_ideas_commands(commands) -> None:
    backlog = commands.add_parser("ideas").add_subparsers(required=True)
    add = command(backlog, "add", run_ideas_add)
    for name in ("title", "pillar", "target-date", "source"):
        add.add_argument(f"--{name}", required=True)
    add.add_argument("--format", choices=ideas.FORMATS, required=True)
    command(backlog, "list", run_ideas_list).add_argument("--status", choices=ideas.STATUSES)
    status = command(backlog, "status", run_ideas_status)
    status.add_argument("idea_id")
    status.add_argument("status", choices=ideas.STATUSES)


def command(commands, name: str, handler, *, start: bool = True) -> argparse.ArgumentParser:
    parser = commands.add_parser(name)
    parser.set_defaults(handler=handler)
    if start:
        parser.add_argument("--start", type=Path, default=Path.cwd())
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


def add_queue_commands(commands) -> None:
    queue = commands.add_parser("queue").add_subparsers(required=True)
    add = command(queue, "add", run_queue_add)
    add.add_argument("--kind", choices=approval_queue.KINDS, required=True)
    add.add_argument("--title", required=True)
    add.add_argument("--body-file", type=Path, required=True)
    add.add_argument("--option", action="append", default=[])
    add.add_argument("--origin", help="the skill step that acts on the decision")
    edit = command(queue, "edit", run_queue_edit, start=False)
    edit.add_argument("path", type=Path)
    edit.add_argument("--body-file", type=Path, required=True)
    listing = command(queue, "list", run_queue_list)
    listing.add_argument("--all", action="store_true", help="every channel in the workspace")
    approve = command(commands, "approve", run_approve)
    approve.add_argument("--all", action="store_true", help="every channel in the workspace")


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
    return {"workspace": str(root), "brand": str(brand_md), "channel": str(channel_md)}


def run_use(arguments) -> dict:
    use_channel(find_workspace(arguments.start.absolute()), arguments.channel_id)
    return {"default_channel": arguments.channel_id}


def run_resolve(arguments) -> dict:
    return {"channels": [str(path) for path in resolve_channels(arguments.start)]}


def run_profile(arguments) -> dict:
    return load_channel_profile(single_channel(arguments.start))


def run_status(arguments) -> dict:
    return {"channels": [channel_status(path) for path in resolve_channels(arguments.start)]}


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
    return {"outliers": scores, "cadence": channel_cadence(records)}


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
    return {"items": approval_queue.list_pending([path.parent for path in channels])}


def queue_channels(start: Path, *, everything: bool) -> list[Path]:
    if everything:
        return sorted(find_workspace(start.absolute()).glob("brands/*/channels/*/channel.md"))
    return resolve_channels(start)


def run_approve(arguments) -> dict:
    """The owner answers each pending item in their own terminal (the agent's shell has none)."""
    channels = queue_channels(arguments.start, everything=arguments.all)
    items = approval_queue.list_pending([path.parent for path in channels])
    with open_terminal() as tty:
        return {"results": approve_interactively(items, tty=tty, now=datetime.now(UTC))}


def today():
    return datetime.now(UTC).date()


def idea_paths(start: Path, idea_id: str) -> tuple[Path, Path, Path]:
    """(channel.md, script.md, render dir) for an idea of the channel `start` resolves to.

    Raises ValueError for an id that is not `YYYY-MM-DD-slug` or a script whose front-matter
    `idea_id` differs from its folder, LookupError when the script is missing.
    """
    channel_md, render_dir = single_channel(start), idea_render_dir(start, idea_id)
    script = channel_md.parent / "scripts" / idea_id / "script.md"
    if not script.is_file():
        raise LookupError(f"no script for {idea_id}: {script} is missing")
    if parse_script(script)["idea_id"] != idea_id:
        raise ValueError(f"{script}: front-matter idea_id must match its folder {idea_id!r}")
    return channel_md, script, render_dir


def idea_render_dir(start: Path, idea_id: str) -> Path:
    if not IDEA_ID.fullmatch(idea_id):
        raise ValueError(f"not an idea id (YYYY-MM-DD-slug): {idea_id!r}")
    return single_channel(start).parent / "renders" / idea_id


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


def run_lint(arguments) -> dict:
    channel_md, script_path, _ = idea_paths(arguments.start, arguments.idea_id)
    report = lint_script(
        parse_script(script_path),
        profile=load_channel_profile(channel_md),
        references=read_references(channel_md.parent),
    )
    (script_path.parent / "script.check.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
    return report


def run_listen(arguments) -> dict:
    """WER and pacing of the TTS preview; the voice's first measured words/s is written."""
    channel_md, script_path, render_dir = idea_paths(arguments.start, arguments.idea_id)
    transcript = arguments.whisperx_json or render_dir / "voice.json"
    result = json.loads(transcript.read_text(encoding="utf-8"))
    report = listen_report(parse_script(script_path), result)
    profile = load_channel_profile(channel_md)
    written = None
    if not (profile.get("voice") or {}).get("wps_measured") and report["words_per_second"]:
        written = round(report["words_per_second"], 2)
        write_wps_measured(channel_md, written)
    return {**report, "wps_written": written}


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


def run_make(arguments) -> dict:
    """The single command: produce the faceless video, then run pacing QC on it."""
    channel_md, script_path, _ = idea_paths(arguments.start, arguments.idea_id)
    profile = load_channel_profile(channel_md)
    if profile["presentation"] != "faceless":
        raise ValueError(
            "make produces faceless videos; on-camera footage goes through the produce skill"
        )
    produced = produce_faceless(script_path, profile=profile)
    return {"produced": produced, "qc": quality_check(channel_md, script_path)}


def run_voice(arguments) -> dict:
    """The voice half of make: TTS for changed beats, the voice track and its whisperX words."""
    channel_md, script_path, _ = idea_paths(arguments.start, arguments.idea_id)
    voice = prepare_voice(script_path, profile=load_channel_profile(channel_md))
    return {
        "render_dir": str(voice["render_dir"]),
        "voice": str(voice["voice"]),
        "words": len(voice["words"]),
        "steps": voice["steps"],
    }


def run_qc(arguments) -> dict:
    channel_md, script_path, _ = idea_paths(arguments.start, arguments.idea_id)
    return quality_check(channel_md, script_path)


def quality_check(channel_md: Path, script_path: Path) -> dict:
    """QC from `measure.json`, the benchmark and `qc-inputs.yaml` (verdicts, intentional gaps)."""
    script = parse_script(script_path)
    render_dir = channel_md.parent / "renders" / script["idea_id"]
    measure = json.loads((render_dir / "measure.json").read_text(encoding="utf-8"))
    inputs_path = render_dir / "qc-inputs.yaml"
    inputs = (
        (yaml.safe_load(inputs_path.read_text(encoding="utf-8")) or {})
        if inputs_path.is_file()
        else {}
    )
    inputs = require_mapping(inputs, str(inputs_path))
    benchmark_path = (
        channel_md.parent / "research" / "benchmark" / script["format"] / "benchmark.yaml"
    )
    benchmark = (
        yaml.safe_load(benchmark_path.read_text(encoding="utf-8"))
        if benchmark_path.is_file()
        else None
    )
    report = qc_report(
        measure,
        format=script["format"],
        platform=load_channel_profile(channel_md)["platform"],
        benchmark=benchmark,
        intentional_gaps=inputs.get("intentional_gaps") or [],
        loops=bool(inputs.get("loops")),
        verdicts=inputs.get("verdicts") or {},
        creator_rewards=bool(inputs.get("creator_rewards")),
        payoff_s=inputs.get("payoff_s"),
    )
    write_qc_report(render_dir, report)
    return report


def run_review_check(arguments) -> dict:
    """Drop viewer-review claims that point at no real word or keyframe."""
    render_dir = idea_render_dir(arguments.start, arguments.idea_id)
    words = json.loads((render_dir / "words.json").read_text(encoding="utf-8"))
    keyframes_path = render_dir / "keyframes.json"
    keyframes = (
        json.loads(keyframes_path.read_text(encoding="utf-8")) if keyframes_path.is_file() else []
    )
    claims = json.loads(arguments.claims.read_text(encoding="utf-8"))
    result = validate_claims(claims, words=words, keyframes=keyframes)
    (render_dir / "review-check.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def run_chapters(arguments) -> dict:
    """YouTube chapter lines from the spoken length of each beat's audio."""
    _, script_path, render_dir = idea_paths(arguments.start, arguments.idea_id)
    script = parse_script(script_path)
    durations = [
        float(
            ffprobe_json(render_dir / "audio" / f"beat-{beat['index']}.wav")["format"]["duration"]
        )
        if beat["voiceover"]
        else 0.0
        for beat in script["beats"]
    ]
    return {"chapters": chapters(script, durations)}


def run_ideas_add(arguments) -> dict:
    return ideas.add_idea(
        single_channel(arguments.start).parent,
        title=arguments.title,
        pillar=arguments.pillar,
        format=arguments.format,
        target_date=arguments.target_date,
        source=arguments.source,
    )


def run_ideas_list(arguments) -> dict:
    return {"ideas": ideas.list_ideas(single_channel(arguments.start).parent, arguments.status)}


def run_ideas_status(arguments) -> dict:
    return ideas.set_status(
        single_channel(arguments.start).parent, arguments.idea_id, arguments.status
    )


def run_publish_queue(arguments) -> dict:
    idea_render_dir(arguments.start, arguments.idea_id)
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
    idea_render_dir(arguments.start, arguments.idea_id)
    path = record_owner_post(
        single_channel(arguments.start).parent,
        arguments.idea_id,
        url=arguments.url,
        video_id=arguments.video_id,
        now=datetime.now(UTC),
    )
    return {"file": str(path)}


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


def run_analyze_pull(arguments) -> dict:
    """The week's YouTube Analytics and the retention curves now due (design §8.8)."""
    channel_md = single_channel(arguments.start)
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


if __name__ == "__main__":
    sys.exit(main())
