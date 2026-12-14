"""The script process: brief, draft, separate review, originality, then the owner's approval.

Files in `videos/<idea-id>/`: `brief.yaml` (sources, questions, hooks, claims), `script.md`
(each numbered line is spoken) and `script-review.yaml` (a fresh agent's verdicts, saved by
`channelsmith script review`). The owner approves one exact script and brief; changing either
asks for a new review and a new approval. Nothing is voiced or rendered before that.
"""

import hashlib
import re
import unicodedata
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

import approval_queue
import yaml
from metrics import latest_records
from package import expect
from snapshot import format_instant, read_snapshots
from transcripts import read_references

# `SCRIPT.md` is how channels made before this process named it.
SCRIPT_NAMES = ("script.md", "SCRIPT.md")
BRIEF_FILE = "brief.yaml"
REVIEW_FILE = "script-review.yaml"
SHARED_FILE = "shared.yaml"
ORIGIN = "script"
SOURCE_KINDS = ("competitor", "research", "own")
MIN_SOURCES = 3
MAX_COMPETITORS = 1
MIN_QUESTIONS = 5
MIN_HOOKS = 5
# This many words in a row shared with someone else's text reads as a copy, not a common phrase.
COPIED_RUN_WORDS = 8
PHRASE_WORDS = 4
# Share of a script's phrases also in one of our last scripts: above it, it is a refill.
REFILL_SHARE = 0.25
RECENT_SCRIPTS = 5
# A number, plain or bold, then the text and any wrapped lines up to a blank, heading or list line.
SPOKEN_LINE = re.compile(
    r"^[ \t]*(?:\*\*)?\d+[.)](?:\*\*)?[ \t]+"
    r"(.+(?:\n(?![ \t]*(?:\n|$|#|>|[-*+][ \t]|(?:\*\*)?\d+[.)])).+)*)",
    re.MULTILINE,
)
# shortcut: Chinese and Japanese count one character as a word, so 8 in a row is a low bar there;
# raise the run length for them when such a channel exists.
WORD = re.compile(r"[぀-ヿ㐀-鿿]|[^\W_]+")
VERDICTS = ("supported", "wrong", "unsure")


def script_path(video_dir: Path) -> Path:
    """Raises LookupError when the video has no script."""
    for name in SCRIPT_NAMES:
        if (video_dir / name).is_file():
            return video_dir / name
    raise LookupError(f"no {SCRIPT_NAMES[0]} in {video_dir}")


def spoken_lines(text: str) -> list[str]:
    return [" ".join(line.split()) for line in SPOKEN_LINE.findall(text)]


def check_script(channel_dir: Path, idea_id: str) -> dict:
    """What code can judge: a complete brief, a source per claim, and no copied wording."""
    video_dir = channel_dir / "videos" / idea_id
    brief = read_mapping(video_dir / BRIEF_FILE)
    lines = spoken_lines(script_path(video_dir).read_text(encoding="utf-8"))
    problems = brief_problems(brief, len(lines))
    if not lines:
        problems.append("the script has no numbered lines: number each spoken line")

    copied = copied_runs(lines, reference_texts(channel_dir))
    problems += [f"copies {entry['source']}: “{entry['words']}”" for entry in copied]
    refills = refill_shares(lines, recent_scripts(channel_dir, idea_id))
    problems += [
        f"{entry['share']:.0%} of its phrases are also in {entry['idea_id']}"
        for entry in refills
        if entry["share"] > REFILL_SHARE
    ]
    return {"ok": not problems, "problems": problems, "lines": len(lines), "like_ours": refills}


def brief_problems(brief: dict, line_count: int) -> list[str]:
    sources = brief.get("sources") or []
    if not isinstance(sources, list) or not all(isinstance(source, dict) for source in sources):
        return ["sources must be a list of {url, kind, takeaway}"]
    hooks, questions = brief.get("hooks") or [], brief.get("questions") or []
    if not is_texts(hooks) or not is_texts(questions):
        return ["hooks and questions must be lists of text: put quotes around one with a colon"]
    competitors = [source for source in sources if source.get("kind") == "competitor"]
    chosen = brief.get("hook")
    rules = {
        "promise: say in one line what the viewer gets": bool(brief.get("promise")),
        "adds: say what this video adds that its sources do not have": bool(brief.get("adds")),
        f"sources: at least {MIN_SOURCES}, each with a url, a kind and a takeaway": len(sources)
        >= MIN_SOURCES
        and all(is_source(source) for source in sources),
        f"sources: at most {MAX_COMPETITORS} competitor video": len(competitors) <= MAX_COMPETITORS,
        f"questions: at least {MIN_QUESTIONS} a viewer would ask": len(set(questions))
        >= MIN_QUESTIONS,
        f"hooks: at least {MIN_HOOKS} different ones": len(set(hooks)) >= MIN_HOOKS,
        "hook: the number of the chosen hook": isinstance(chosen, int)
        and 1 <= chosen <= len(hooks),
    }
    return [rule for rule, kept in rules.items() if not kept] + claim_problems(
        brief, sources, line_count
    )


def is_texts(value: object) -> bool:
    return isinstance(value, list) and all(isinstance(text, str) for text in value)


def is_source(source: dict) -> bool:
    return (
        source.get("kind") in SOURCE_KINDS
        and bool(source.get("url"))
        and bool(source.get("takeaway"))
    )


def claim_problems(brief: dict, sources: list[dict], line_count: int) -> list[str]:
    """Every factual line names a source that is not a competitor's video."""
    claims = brief.get("claims")
    if not isinstance(claims, list) or not all(isinstance(claim, dict) for claim in claims):
        return ["claims: list each factual line as {line, claim, source}, or [] when there is none"]
    citable = {str(source.get("url")) for source in sources if source.get("kind") != "competitor"}
    problems = []
    for number, claim in enumerate(claims, 1):
        line = claim.get("line")
        if not isinstance(line, int) or not 1 <= line <= line_count:
            problems.append(f"claim {number}: line must be a spoken line from 1 to {line_count}")
        if not claim.get("claim"):
            problems.append(f"claim {number}: claim must say the fact")
        if str(claim.get("source")) not in citable:
            problems.append(f"claim {number}: source must be one of the research or own sources")
    return problems


def words(text: str) -> list[str]:
    return WORD.findall(unicodedata.normalize("NFC", text).lower())


def phrases(tokens: list[str], length: int) -> list[tuple[str, ...]]:
    return [tuple(tokens[at : at + length]) for at in range(len(tokens) - length + 1)]


def reference_texts(channel_dir: Path) -> Iterator[tuple[str, str]]:
    """(where, text) of every competitor transcript and caption the channel has on disk."""
    for reference in read_references(channel_dir):
        yield (
            reference.get("source_url") or reference["video_id"],
            " ".join(cue["text"] for cue in reference["cues"]),
        )
    snapshots = read_snapshots(sorted((channel_dir / "research" / "snapshots").glob("*.jsonl")))
    own_handle = channel_dir.name.partition("-")[2].lower()
    for record in latest_records(snapshots).values():
        # A research snapshot often holds our own posts too; their captions quote our scripts.
        if record["channel_handle"].lstrip("@").lower() != own_handle:
            yield f"{record['channel_handle']} {record['video_id']}", record["title"]


def copied_runs(lines: list[str], references: Iterator[tuple[str, str]]) -> list[dict]:
    """The longest run of shared words per reference, when it is long enough to be a copy."""
    tokens = words(" ".join(lines))
    found = []
    for source, text in references:
        run = longest_shared_run(tokens, words(text))
        if len(run) >= COPIED_RUN_WORDS:
            found.append({"source": source, "words": " ".join(run)})
    return found


def longest_shared_run(tokens: list[str], other: list[str]) -> list[str]:
    starts: dict[tuple[str, ...], list[int]] = {}
    for at, phrase in enumerate(phrases(other, COPIED_RUN_WORDS)):
        starts.setdefault(phrase, []).append(at)
    longest: list[str] = []
    for at, phrase in enumerate(phrases(tokens, COPIED_RUN_WORDS)):
        for start in starts.get(phrase, []):
            length = COPIED_RUN_WORDS
            while tokens[at + length : at + length + 1] and (
                tokens[at + length : at + length + 1] == other[start + length : start + length + 1]
            ):
                length += 1
            if length > len(longest):
                longest = tokens[at : at + length]
    return longest


def recent_scripts(channel_dir: Path, idea_id: str) -> list[tuple[str, list[str]]]:
    """Our other scripts, newest idea id first."""
    folders = sorted((channel_dir / "videos").glob("*/"), key=lambda path: path.name, reverse=True)
    others = [
        folder
        for folder in folders
        if folder.name != idea_id and any((folder / name).is_file() for name in SCRIPT_NAMES)
    ]
    return [
        (folder.name, spoken_lines(script_path(folder).read_text(encoding="utf-8")))
        for folder in others[:RECENT_SCRIPTS]
    ]


def refill_shares(lines: list[str], others: list[tuple[str, list[str]]]) -> list[dict]:
    ours = set(phrases(words(" ".join(lines)), PHRASE_WORDS))
    if not ours:
        return []
    return [
        {
            "idea_id": idea_id,
            "share": round(
                len(ours & set(phrases(words(" ".join(other)), PHRASE_WORDS))) / len(ours), 3
            ),
        }
        for idea_id, other in others
    ]


def record_review(channel_dir: Path, idea_id: str, review: object, *, now: datetime) -> dict:
    """Save a fresh reviewer's verdicts on the script as it is now.

    Raises ValueError when a claim has no verdict with evidence, or the structure was not compared.
    """
    video_dir = channel_dir / "videos" / idea_id
    claims = read_mapping(video_dir / BRIEF_FILE).get("claims") or []
    expect(isinstance(review, dict), "a review is {claims, structure, problems}")
    verdicts = review.get("claims") or []
    if len(verdicts) != len(claims) or not all(is_verdict(verdict) for verdict in verdicts):
        raise ValueError(
            f"claims needs {len(claims)} verdicts in the brief's order, each with verdict "
            f"({', '.join(VERDICTS)}) and evidence"
        )
    structure = review.get("structure")
    if (
        not isinstance(structure, dict)
        or not isinstance(structure.get("same_beats"), bool)
        or not structure.get("note")
    ):
        raise ValueError("structure needs same_beats (true or false) and a note on what differs")
    problems = review.get("problems") or []
    expect(isinstance(problems, list), "problems must be a list")

    passed = (
        all(verdict["verdict"] == "supported" for verdict in verdicts)
        and not structure["same_beats"]
        and not problems
    )
    saved = {
        "script_sha256": script_digest(video_dir),
        "reviewed_at": format_instant(now),
        "passed": passed,
        "claims": verdicts,
        "structure": structure,
        "problems": problems,
    }
    (video_dir / REVIEW_FILE).write_text(
        yaml.safe_dump(saved, sort_keys=False, allow_unicode=True), encoding="utf-8"
    )
    return saved


def is_verdict(verdict: object) -> bool:
    return (
        isinstance(verdict, dict)
        and verdict.get("verdict") in VERDICTS
        and bool(verdict.get("evidence"))
    )


def queue_script(channel_dir: Path, idea_id: str) -> Path:
    """Queue the script for the owner. Raises ValueError until the checks and the review pass."""
    checked = check_script(channel_dir, idea_id)
    if not checked["ok"]:
        raise ValueError("the script is not ready:\n- " + "\n- ".join(checked["problems"]))
    video_dir = channel_dir / "videos" / idea_id
    digest = script_digest(video_dir)
    review = read_review(video_dir)
    if review.get("script_sha256") != digest:
        raise ValueError("no review of this exact script: have a fresh agent review it")
    if not review.get("passed"):
        raise ValueError(
            f"the review did not pass: fix what {REVIEW_FILE} lists, then review again"
        )
    if any(
        item["payload"]["sha256"] == digest and item["status"] in ("pending", "approved")
        for item in script_items(channel_dir, idea_id)
    ):
        raise ValueError(f"this script of {idea_id} is already queued or approved")
    return approval_queue.add_item(
        channel_dir,
        kind="decision",
        title=f"Script {idea_id}",
        body=script_card(video_dir, review),
        origin=ORIGIN,
        payload={"idea_id": idea_id, "sha256": digest},
    )


def script_card(video_dir: Path, review: dict) -> str:
    brief = read_mapping(video_dir / BRIEF_FILE)
    # The whole file: what the owner approves is all of it, not only the numbered lines.
    script = script_path(video_dir).read_text(encoding="utf-8")
    return "\n".join(
        [
            f"promise: {brief['promise']}",
            f"adds: {brief['adds']}",
            f"hook: {brief['hooks'][brief['hook'] - 1]}",
            f"review: {len(review['claims'])} claims supported; {review['structure']['note']}",
            "sources:",
            *(f"- {source['kind']}: {source['url']}" for source in brief["sources"]),
            "script:",
            script.strip(),
        ]
    )


def script_items(channel_dir: Path, idea_id: str) -> list[dict]:
    return [
        item
        for item in approval_queue.items(channel_dir, kind="decision")
        if item.get("origin") == ORIGIN and (item.get("payload") or {}).get("idea_id") == idea_id
    ]


def script_is_approved(channel_dir: Path, idea_id: str) -> bool:
    """The owner approved this exact script, here or on the channel the video was shared from."""
    video_dir = channel_dir / "videos" / idea_id
    if not any((video_dir / name).is_file() for name in SCRIPT_NAMES):
        return False
    digest = script_digest(video_dir)
    channels = [channel_dir]
    if (video_dir / SHARED_FILE).is_file():
        origin = read_mapping(video_dir / SHARED_FILE).get("from_channel")
        channels.append(channel_dir.parent / Path(str(origin)).name)
    return any(
        item["payload"].get("sha256") == digest
        and approval_queue.owner_decision(Path(item["path"]), item) is not None
        for channel in channels
        for item in script_items(channel, idea_id)
    )


def script_digest(video_dir: Path) -> str:
    """The script and its brief together: new claims or sources need a new review too."""
    brief = video_dir / BRIEF_FILE
    digest = hashlib.sha256(script_path(video_dir).read_bytes())
    digest.update(brief.read_bytes() if brief.is_file() else b"")
    return digest.hexdigest()


def read_review(video_dir: Path) -> dict:
    path = video_dir / REVIEW_FILE
    return read_mapping(path) if path.is_file() else {}


def read_mapping(path: Path) -> dict:
    """Raises LookupError when the file is missing, ValueError when it is not a mapping."""
    if not path.is_file():
        raise LookupError(f"{path} is missing")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        return data
    raise ValueError(f"{path} must be a mapping")
