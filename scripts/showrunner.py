"""The one CLI every showrunner skill and command calls. Prints JSON; exit 2 on a known error.

Usage: python3 "${CLAUDE_PLUGIN_ROOT}/scripts/showrunner.py" <command> [options]
"""

import argparse
import json
import shutil
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
if str(PLUGIN_ROOT) not in sys.path:
    sys.path.insert(1, str(PLUGIN_ROOT))

import approval_queue
import doctor
import yaml
from channel_profile import credentials_dir, load_channel_profile
from channel_status import channel_status
from metrics import cadence, outlier_scores, write_outliers_csv
from retention import purge_expired
from snapshot import append_snapshots, parse_instant, read_snapshots, snapshot_path
from trend_score import STAGES, fit_score, trend_stage
from workspace import (
    add_brand,
    add_channel,
    find_workspace,
    init_workspace,
    resolve_channels,
    use_channel,
)

from providers import ProviderError
from providers.manual import read_manual_csv
from providers.yt_official import YouTubeReader, read_api_key

# OSError covers a missing --body-file or CSV; yaml.YAMLError a hand-broken YAML file.
KNOWN_ERRORS = (ValueError, LookupError, OSError, yaml.YAMLError, ProviderError)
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
    return parser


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
    decide = command(queue, "decide", run_queue_decide, start=False)
    decide.add_argument("path", type=Path)
    decide.add_argument("verdict", choices=tuple(approval_queue.VERDICTS))
    decide.add_argument("--choice", type=int)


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
    if arguments.all:
        root = find_workspace(arguments.start.absolute())
        channels = sorted(root.glob("brands/*/channels/*/channel.md"))
    else:
        channels = resolve_channels(arguments.start)
    return {"items": approval_queue.list_pending([path.parent for path in channels])}


def run_queue_decide(arguments) -> dict:
    return approval_queue.decide(
        arguments.path, arguments.verdict, choice=arguments.choice, now=datetime.now(UTC)
    )


if __name__ == "__main__":
    sys.exit(main())
