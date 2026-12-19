"""The script process: brief, draft, originality, then the owner's approval.

Files in `videos/<idea-id>/`: `brief.yaml` (the idea one-pager, title, spine and hooks of the
script guides in `skills/script/guides/`) and `script.md` (each numbered line is spoken). The
owner approves one exact script and brief; changing either asks for a new approval. Nothing is
voiced or rendered before that.
"""

import hashlib
import re
import unicodedata
from collections.abc import Iterator
from pathlib import Path

import approval_queue
import yaml
from metrics import latest_records
from snapshot import read_snapshots
from transcripts import read_references

# `SCRIPT.md` is how channels made before this process named it.
SCRIPT_NAMES = ("script.md", "SCRIPT.md")
BRIEF_FILE = "brief.yaml"
SHARED_FILE = "shared.yaml"
ORIGIN = "script"
# The one-pager lines of guide 02 and the packaging of guide 03 the script is written from.
BRIEF_TEXTS = {
    "idea": "say in one sentence the pain point solved or the rabbit hole opened",
    "lens": "say why this video is different from the others on its topic",
    "mechanism": "say what pulls the viewer to the end",
    "title": "choose the title before the script",
    "last_line": "write the last line before the middle",
}
SPINE_LINES = 5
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


def script_path(video_dir: Path) -> Path:
    """Raises LookupError when the video has no script."""
    for name in SCRIPT_NAMES:
        if (video_dir / name).is_file():
            return video_dir / name
    raise LookupError(f"no {SCRIPT_NAMES[0]} in {video_dir}")


def spoken_lines(text: str) -> list[str]:
    return [" ".join(line.split()) for line in SPOKEN_LINE.findall(text)]


def check_script(channel_dir: Path, idea_id: str) -> dict:
    """What code can judge: a complete brief and no copied wording."""
    video_dir = channel_dir / "videos" / idea_id
    brief = read_mapping(video_dir / BRIEF_FILE)
    lines = spoken_lines(script_path(video_dir).read_text(encoding="utf-8"))
    problems = brief_problems(brief)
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


def brief_problems(brief: dict) -> list[str]:
    hooks, spine = brief.get("hooks") or [], brief.get("spine") or []
    if not is_texts(hooks) or not is_texts(spine):
        return ["hooks and spine must be lists of text: put quotes around one with a colon"]
    chosen = brief.get("hook")
    rules = {
        **{f"{name}: {rule}": bool(brief.get(name)) for name, rule in BRIEF_TEXTS.items()},
        f"spine: {SPINE_LINES} lines (situation, desire, conflict, change, result)": len(spine)
        == SPINE_LINES,
        f"hooks: at least {MIN_HOOKS} different ones": len(set(hooks)) >= MIN_HOOKS,
        "hook: the number of the chosen hook": isinstance(chosen, int)
        and 1 <= chosen <= len(hooks),
    }
    return [rule for rule, kept in rules.items() if not kept]


def is_texts(value: object) -> bool:
    return isinstance(value, list) and all(isinstance(text, str) for text in value)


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


def queue_script(channel_dir: Path, idea_id: str) -> Path:
    """Queue the script for the owner. Raises ValueError until the checks pass."""
    checked = check_script(channel_dir, idea_id)
    if not checked["ok"]:
        raise ValueError("the script is not ready:\n- " + "\n- ".join(checked["problems"]))
    video_dir = channel_dir / "videos" / idea_id
    digest = script_digest(video_dir)
    if any(
        item["payload"]["sha256"] == digest and item["status"] in ("pending", "approved")
        for item in script_items(channel_dir, idea_id)
    ):
        raise ValueError(f"this script of {idea_id} is already queued or approved")
    return approval_queue.add_item(
        channel_dir,
        kind="decision",
        title=f"Script {idea_id}",
        body=script_card(video_dir),
        origin=ORIGIN,
        payload={"idea_id": idea_id, "sha256": digest},
    )


def script_card(video_dir: Path) -> str:
    brief = read_mapping(video_dir / BRIEF_FILE)
    # The whole file: what the owner approves is all of it, not only the numbered lines.
    script = script_path(video_dir).read_text(encoding="utf-8")
    return "\n".join(
        [
            f"title: {brief['title']}",
            f"idea: {brief['idea']}",
            f"lens: {brief['lens']}",
            f"hook: {brief['hooks'][brief['hook'] - 1]}",
            *(f"source: {source}" for source in brief.get("sources") or []),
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
    """The script and its brief together: a change to either needs a new approval."""
    brief = video_dir / BRIEF_FILE
    digest = hashlib.sha256(script_path(video_dir).read_bytes())
    digest.update(brief.read_bytes() if brief.is_file() else b"")
    return digest.hexdigest()


def read_mapping(path: Path) -> dict:
    """Raises LookupError when the file is missing, ValueError when it is not a mapping."""
    if not path.is_file():
        raise LookupError(f"{path} is missing")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        return data
    raise ValueError(f"{path} must be a mapping")
