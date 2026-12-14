"""Preflight: every check a video must pass before it can be queued for posting.

Checks come in layers: `platforms/common.yaml`, `platforms/<platform>.yaml`, then the owner's
`brands/<brand>/preflight.yaml` and `<channel>/preflight.yaml`. Code measures what it can, a
reviewer agent answers the rest with evidence, and the owner's own checks are printed on the
approval card: approving confirms them. Answers belong to one exact video and package; change
either and they are asked again.
"""

import hashlib
import json
from datetime import datetime
from pathlib import Path

import yaml
from channel_profile import FORMATS, load_channel_profile
from metrics import video_format
from package import expect, read_package
from platform_rules import COMMON, platform_rules
from preflight_rules import RULE_VALUES, RULES, SHAPES, Facts
from script_process import SCRIPT_NAMES
from snapshot import format_instant
from tools import Runner, ffprobe_json

LAYER_FILE = "preflight.yaml"
ANSWERS_FILE = "preflight-answers.yaml"
VIDEO_FILE = "video.mp4"
WHO = ("code", "reviewer", "owner")
SEVERITIES = ("recommended", "required", "blocker")
ANSWERS = ("pass", "fail")
STOPS_QUEUE = ("blocker", "required")
# What the answers are about: a change to any of these asks the questions again.
ANSWERED_FILES = (VIDEO_FILE, "package.yaml", *SCRIPT_NAMES, "rights.yaml")


def run_preflight(
    channel_md: Path, idea_id: str, *, now: datetime, runner: Runner | None = None
) -> dict:
    """Every check's result, and `ready` when no blocker or required check is failed or open.

    Raises ValueError when the video or a valid package.yaml is missing, or a layer is broken.
    """
    channel_dir, platform = channel_md.parent, load_channel_profile(channel_md)["platform"]
    video_dir = channel_dir / "videos" / idea_id
    if not (video_dir / VIDEO_FILE).is_file():
        raise ValueError(f"{idea_id}: no {VIDEO_FILE} in {video_dir}")

    facts = Facts(
        channel_dir=channel_dir,
        video=video_dir / VIDEO_FILE,
        idea_id=idea_id,
        package=read_package(video_dir / "package.yaml", platform=platform, now=now),
        probe=ffprobe_json(video_dir / VIDEO_FILE, runner),
        runner=runner,
    )
    saved = current_answers(video_dir, facts.package)
    checks = [
        check
        for check in load_checks(channel_dir, platform)
        if video_format(facts.seconds) in check.get("formats", ("short", "long"))
    ]
    results = [result(check, facts, saved) for check in checks]
    stopping = [
        entry
        for entry in results
        if entry["severity"] in STOPS_QUEUE and entry["result"] in ("fail", "open")
    ]
    return {"idea_id": idea_id, "ready": not stopping, "results": results}


def result(check: dict, facts: Facts, saved: dict) -> dict:
    entry = {key: check[key] for key in ("id", "who", "severity", "text")}
    waiver = saved["waivers"].get(check["id"]) if check["severity"] != "blocker" else None
    if check["who"] == "owner":
        return {**entry, "result": "owner", "detail": "confirmed on the approval card"}
    if check["who"] == "code":
        passed, detail = RULES[check["rule"]](facts, check.get("value"))
        answer = "pass" if passed else "fail"
    else:
        answered = saved["answers"].get(check["id"]) or {}
        # A reworded check is a new question.
        answered = answered if answered.get("text") == check["text"] else {}
        # Anything but a clear pass or fail, e.g. typed by hand, is no answer.
        answered = answered if answered.get("result") in ANSWERS else {}
        answer, detail = answered.get("result", "open"), answered.get("note", "not answered yet")
    if answer != "pass" and waiver:
        return {**entry, "result": "waived", "detail": waiver}
    return {**entry, "result": answer, "detail": detail}


def load_checks(channel_dir: Path, platform: str) -> list[dict]:
    """The checks of all four layers, in order. Raises ValueError for a broken or weaker one."""
    checks: dict[str, dict] = {}
    for name in (COMMON, platform):
        for check in platform_rules(name).get("checks", []):
            checks[check["id"]] = {**validated(check, name), "fixed": True}
    for folder in (channel_dir.parents[1], channel_dir):
        path = folder / LAYER_FILE
        for check in owner_layer(path) if path.is_file() else []:
            checks[check["id"]] = layered(checks.get(check["id"]), check, path)
    return list(checks.values())


def layered(below: dict | None, check: dict, path: Path) -> dict:
    """The owner's check, or a plugin check whose severity the owner raised."""
    if below is None or not below.get("fixed"):
        return validated(check, path)
    raised = check.get("severity")
    if set(check) != {"id", "severity"} or raised not in SEVERITIES:
        raise ValueError(f"{path}: {check['id']} is a plugin check: only its severity can change")
    if SEVERITIES.index(raised) < SEVERITIES.index(below["severity"]):
        raise ValueError(f"{path}: {check['id']} cannot be weaker than {below['severity']}")
    return {**below, "severity": raised}


def owner_layer(path: Path) -> list[dict]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    expect(isinstance(data, dict), f"{path} must be a mapping with `checks` and `include`")
    unknown = set(data) - {"include", "checks"}
    expect(not unknown, f"{path}: unknown keys {sorted(map(str, unknown))}; use include and checks")
    for key in data:
        expect(is_mappings(data[key] or []), f"{path}: {key} must be a list of mappings")
    included = [check for entry in data.get("include") or [] for check in handbook(path, entry)]
    checks = [*included, *(data.get("checks") or [])]
    if not all(isinstance(check, dict) and isinstance(check.get("id"), str) for check in checks):
        raise ValueError(f"{path}: every check needs an id")
    return checks


def is_mappings(value: object) -> bool:
    return isinstance(value, list) and all(isinstance(entry, dict) for entry in value)


def handbook(path: Path, entry: dict) -> list[dict]:
    """Checks of an owner's handbook, `{checklists: [{id, items: [{id, severity, who, check}]}]}`.

    `stages` picks checklists, `skip` leaves out items that cannot be answered before posting,
    and `owner` names the items only a person can answer.
    """
    source = path.parent / entry["file"]
    stages, skip, owner = (set(entry.get(key) or []) for key in ("stages", "skip", "owner"))
    checklists = json.loads(source.read_text(encoding="utf-8"))["checklists"]
    known = {checklist["id"] for checklist in checklists}
    items = {item["id"] for checklist in checklists for item in checklist["items"]}
    missing = (stages - known) | ((skip | owner) - items)
    expect(bool(stages), f"{path}: include needs stages, from {sorted(known)}")
    expect(not missing, f"{path}: {source.name} has no {sorted(missing)}")
    return [
        {
            "id": item["id"],
            "who": "owner" if item["id"] in owner or item.get("who") == "Owner" else "reviewer",
            "severity": item["severity"],
            "text": item["check"],
            **({"source": item["source"]} if item.get("source") else {}),
        }
        for checklist in checklists
        if checklist["id"] in stages
        for item in checklist["items"]
        if item["id"] not in skip
    ]


def validated(check: dict, where) -> dict:
    name = f"{where}: {check['id']}"
    if check.get("who") not in WHO:
        raise ValueError(f"{name}: who must be one of {list(WHO)}")
    if check.get("severity") not in SEVERITIES:
        raise ValueError(f"{name}: severity must be one of {list(SEVERITIES)}")
    expect(isinstance(check.get("text"), str), f"{name}: text must say what is checked")
    if check["who"] == "code" and check.get("rule") not in RULES:
        raise ValueError(f"{name}: rule must be one of {sorted(RULES)}")
    formats = check.get("formats", ["short"])
    expect(
        isinstance(formats, list) and bool(formats) and set(formats) <= FORMATS,
        f"{name}: formats must be a list of {sorted(FORMATS)}",
    )
    if check["who"] == "code" and check["rule"] in RULE_VALUES:
        fits, wanted = RULE_VALUES[check["rule"]]
        expect(fits(check.get("value")), f"{name}: value must be {wanted}")
    if check.get("rule") == "shape":
        expect(set(check["value"]) <= SHAPES, f"{name}: value must be from {sorted(SHAPES)}")
    return check


def record_answers(channel_md: Path, idea_id: str, answers: object, *, now: datetime) -> dict:
    """Save the reviewer's `{check id: {result, note}}`; every answer needs its evidence.

    Raises ValueError for an unknown check, one the reviewer may not answer, or an empty note.
    """
    channel_dir, platform = channel_md.parent, load_channel_profile(channel_md)["platform"]
    checks = {check["id"]: check for check in load_checks(channel_dir, platform)}
    expect(isinstance(answers, dict), "answers must map each check id to {result, note}")

    recorded = {}
    for check_id, answer in answers.items():
        check = checks.get(check_id)
        if check is None or check["who"] != "reviewer":
            raise ValueError(f"{check_id} is not a reviewer check of this channel")
        if not isinstance(answer, dict) or answer.get("result") not in ANSWERS:
            raise ValueError(f"{check_id}: result must be one of {list(ANSWERS)}")
        if not str(answer.get("note") or "").strip():
            raise ValueError(f"{check_id}: note must say what you looked at")
        recorded[check_id] = {
            "result": answer["result"],
            "note": str(answer["note"]).strip(),
            "text": check["text"],
            "at": format_instant(now),
        }
    return save(channel_dir / "videos" / idea_id, platform, now, answers=recorded)


def waive(channel_md: Path, idea_id: str, check_id: str, reason: str, *, now: datetime) -> dict:
    """Skip a `required` check for this video; the reason is printed on the owner's card.

    Raises ValueError for a blocker, an owner check or an empty reason.
    """
    channel_dir, platform = channel_md.parent, load_channel_profile(channel_md)["platform"]
    checks = {check["id"]: check for check in load_checks(channel_dir, platform)}
    check = checks.get(check_id)
    if check is None:
        raise ValueError(f"{check_id} is not a check of this channel")
    if check["who"] == "owner" or check["severity"] == "blocker":
        raise ValueError(f"{check_id} cannot be waived: fix it")
    if not reason.strip():
        raise ValueError("a waiver needs the owner's reason")
    video_dir = channel_dir / "videos" / idea_id
    return save(video_dir, platform, now, waivers={check_id: reason.strip()})


def save(video_dir: Path, platform: str, now: datetime, **new: dict) -> dict:
    package = read_package(video_dir / "package.yaml", platform=platform, now=now)
    saved = current_answers(video_dir, package)
    for kind, entries in new.items():
        saved[kind].update(entries)
    (video_dir / ANSWERS_FILE).write_text(
        yaml.safe_dump(saved, sort_keys=False, allow_unicode=True), encoding="utf-8"
    )
    return saved


def current_answers(video_dir: Path, package: dict) -> dict:
    """The saved answers when they are about these exact files, else none."""
    digest = fingerprint(video_dir, package)
    path = video_dir / ANSWERS_FILE
    saved = yaml.safe_load(path.read_text(encoding="utf-8")) if path.is_file() else None
    if not isinstance(saved, dict) or saved.get("fingerprint") != digest:
        return {"fingerprint": digest, "answers": {}, "waivers": {}}
    return saved


def fingerprint(video_dir: Path, package: dict) -> str:
    digest = hashlib.sha256()
    attached = [package[name] for name in ("thumbnail", "captions") if package.get(name)]
    for name in (*ANSWERED_FILES, *attached):
        path = video_dir / name
        digest.update(name.encode())
        if path.is_file():
            with path.open("rb") as file:
                digest.update(hashlib.file_digest(file, "sha256").digest())
    return digest.hexdigest()


def refuse_unready(report: dict) -> None:
    """Raises ValueError naming every check that stops this video from being queued."""
    if report["ready"]:
        return
    stopping = [
        f"{entry['id']} ({entry['severity']}, {entry['result']}): {entry['text']} — {entry['detail']}"
        for entry in report["results"]
        if entry["severity"] in STOPS_QUEUE and entry["result"] in ("fail", "open")
    ]
    raise ValueError(f"{report['idea_id']} is not ready to queue:\n- " + "\n- ".join(stopping))


def for_the_owner(report: dict) -> dict:
    """What the approval card says about the preflight."""
    results = report["results"]
    return {
        "passed": sum(entry["result"] == "pass" for entry in results),
        "waived": [
            f"{entry['text']} — skipped: {entry['detail']}"
            for entry in results
            if entry["result"] == "waived"
        ],
        "advice": [
            f"{entry['text']} — {entry['detail']}"
            for entry in results
            if entry["severity"] == "recommended" and entry["result"] in ("fail", "open")
        ],
        "owner_confirms": [entry["text"] for entry in results if entry["result"] == "owner"],
    }
