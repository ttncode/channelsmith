import json
import shutil
import subprocess
from datetime import UTC, date, datetime
from pathlib import Path

import pytest
import yaml
from approval_queue import read_item
from platform_rules import PLATFORMS_DIR, platform_rules, rules_to_recheck
from preflight import load_checks, record_answers, refuse_unready, run_preflight, waive
from preflight_rules import RULES
from publish import queue_publish
from terminal_approval import publish_card
from workspace import add_brand, add_channel, init_workspace

NOW = datetime(2026, 12, 14, 9, tzinfo=UTC)
IDEA = "2026-12-20-trees"
VERTICAL = [
    {"codec_type": "video", "codec_name": "h264", "width": 1080, "height": 1920},
    {"codec_type": "audio", "codec_name": "aac"},
]


def make_channel(tmp_path, platform="tiktok"):
    root = init_workspace(tmp_path / "channels")
    add_brand(root, "acme")
    return add_channel(
        root, "acme", platform=platform, handle="@acme", language="en", presentation="faceless"
    )


def make_video(channel_md, idea=IDEA, content=b"video", **package):
    folder = channel_md.parent / "videos" / idea
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "video.mp4").write_bytes(content)
    fields = {"caption": "Trees", "privacy_level": "SELF_ONLY", "ai_disclosure": False, **package}
    (folder / "package.yaml").write_text(yaml.safe_dump(fields), encoding="utf-8")
    return folder


def probe(streams=VERTICAL, duration="45.0"):
    answer = json.dumps({"format": {"duration": duration}, "streams": streams})
    return lambda argv: subprocess.CompletedProcess(argv, 0, answer, "")


def run(channel_md, streams=VERTICAL, duration="45.0"):
    return run_preflight(channel_md, IDEA, now=NOW, runner=probe(streams, duration))


def by_id(report):
    return {entry["id"]: entry for entry in report["results"]}


def pass_every_reviewer_check(channel_md):
    checks = load_checks(channel_md.parent, channel_md.parent.name.split("-")[0])
    answers = {
        check["id"]: {"result": "pass", "note": "watched it"}
        for check in checks
        if check["who"] == "reviewer"
    }
    record_answers(channel_md, IDEA, answers, now=NOW)


def write_layer(folder, **layer):
    (folder / "preflight.yaml").write_text(yaml.safe_dump(layer), encoding="utf-8")


@pytest.mark.parametrize("path", sorted(PLATFORMS_DIR.glob("*.yaml")), ids=lambda path: path.stem)
def test_platform_files_are_valid_and_dated(path, tmp_path):
    rules = platform_rules(path.stem)

    assert isinstance(rules["verified"], date)
    for check in rules["checks"]:
        assert check["severity"] in ("recommended", "required", "blocker")
        assert check["who"] != "code" or check["rule"] in RULES


def test_open_reviewer_checks_stop_the_queue_until_answered(tmp_path):
    channel_md = make_channel(tmp_path)
    make_video(channel_md)

    with pytest.raises(ValueError, match=r"honest-packaging \(blocker, open\)"):
        queue_publish(channel_md, IDEA, now=NOW, runner=probe())

    pass_every_reviewer_check(channel_md)
    item = read_item(queue_publish(channel_md, IDEA, now=NOW, runner=probe()))
    card = publish_card(item["payload"])
    assert "By approving you confirm:" in card and "watched the final file" in card


@pytest.mark.parametrize("changed", ["video.mp4", "package.yaml", "script.md", "rights.yaml"])
def test_changing_a_file_makes_the_answers_stale(tmp_path, changed):
    channel_md = make_channel(tmp_path)
    folder = make_video(channel_md)
    pass_every_reviewer_check(channel_md)
    assert by_id(run(channel_md))["honest-packaging"]["result"] == "pass"

    with (folder / changed).open("a", encoding="utf-8") as file:
        file.write("\n# changed\n")

    assert by_id(run(channel_md))["honest-packaging"]["result"] == "open"


def test_a_failed_blocker_cannot_be_waived_but_a_required_check_can(tmp_path):
    channel_md = make_channel(tmp_path)
    make_video(channel_md)
    pass_every_reviewer_check(channel_md)
    silent = VERTICAL[:1]
    assert run(channel_md, silent)["ready"] is False

    with pytest.raises(ValueError, match="cannot be waived"):
        waive(channel_md, IDEA, "no-third-party", "hurry", now=NOW)
    with pytest.raises(ValueError, match="reason"):
        waive(channel_md, IDEA, "has-sound", "  ", now=NOW)
    waive(channel_md, IDEA, "has-sound", "silent on purpose", now=NOW)

    report = run(channel_md, silent)
    assert report["ready"] is True
    assert by_id(report)["has-sound"]["detail"] == "silent on purpose"


def test_a_hand_written_waiver_of_a_blocker_is_ignored(tmp_path):
    channel_md = make_channel(tmp_path)
    folder = make_video(channel_md)
    waive(channel_md, IDEA, "has-sound", "x", now=NOW)
    path = folder / "preflight-answers.yaml"
    saved = yaml.safe_load(path.read_text(encoding="utf-8"))
    saved["waivers"]["honest-packaging"] = "because"
    path.write_text(yaml.safe_dump(saved), encoding="utf-8")

    assert by_id(run(channel_md))["honest-packaging"]["result"] == "open"


def test_layers_can_raise_a_plugin_check_never_weaken_it(tmp_path):
    channel_md = make_channel(tmp_path)
    write_layer(channel_md.parent, checks=[{"id": "vertical", "severity": "blocker"}])
    checks = {check["id"]: check for check in load_checks(channel_md.parent, "tiktok")}
    assert checks["vertical"]["severity"] == "blocker"

    write_layer(channel_md.parent, checks=[{"id": "has-sound", "severity": "recommended"}])
    with pytest.raises(ValueError, match="cannot be weaker"):
        load_checks(channel_md.parent, "tiktok")


def test_channel_overrides_the_brand_and_runs_its_code_rules(tmp_path):
    channel_md = make_channel(tmp_path)
    make_video(channel_md, caption="Cure anxiety today")
    check = {
        "id": "no-cures",
        "who": "code",
        "severity": "blocker",
        "rule": "banned_words",
        "value": ["cure"],
        "text": "No promise of a cure.",
    }
    write_layer(channel_md.parents[2], checks=[check])
    assert by_id(run(channel_md))["no-cures"]["detail"] == "Cure"

    write_layer(channel_md.parent, checks=[{**check, "value": ["heal"]}])
    assert by_id(run(channel_md))["no-cures"]["result"] == "pass"


def test_a_handbook_is_included_by_stage(tmp_path):
    channel_md = make_channel(tmp_path)
    make_video(channel_md)
    items = [
        {"id": "C8-1", "severity": "blocker", "who": "Agent", "check": "After upload"},
        {"id": "C8-2", "severity": "required", "who": "Either", "check": "Title fits"},
        {"id": "C8-3", "severity": "blocker", "who": "Agent", "check": "Watched on a phone"},
    ]
    handbook = {"checklists": [{"id": "C8", "items": items}, {"id": "C9", "items": items}]}
    (channel_md.parent / "checklists.json").write_text(json.dumps(handbook), encoding="utf-8")
    include = {"file": "checklists.json", "stages": ["C8"], "skip": ["C8-1"], "owner": ["C8-3"]}
    write_layer(channel_md.parent, include=[include])

    results = by_id(run(channel_md))

    assert "C8-1" not in results
    assert results["C8-2"]["result"] == "open" and results["C8-3"]["result"] == "owner"


def test_the_same_file_under_another_id_is_refused(tmp_path):
    channel_md = make_channel(tmp_path)
    make_video(channel_md)
    pass_every_reviewer_check(channel_md)
    queue_publish(channel_md, IDEA, now=NOW, runner=probe())
    make_video(channel_md, idea="again")

    report = run_preflight(channel_md, "again", now=NOW, runner=probe())

    assert by_id(report)["not-posted-before"]["detail"] == f"same file as {IDEA}"


def test_shorts_and_long_videos_get_their_own_checks(tmp_path):
    channel_md = make_channel(tmp_path, platform="youtube")
    make_video(channel_md, title="T", category_id=27)

    short = by_id(run(channel_md, duration="180"))
    long = by_id(run(channel_md, duration="181"))

    assert short["short-shape"]["result"] == "pass" and "thumbnail" not in short
    assert long["thumbnail"]["result"] == "fail" and "short-shape" not in long


def test_sideways_phone_video_counts_as_vertical(tmp_path):
    channel_md = make_channel(tmp_path)
    make_video(channel_md)
    stream = {"codec_type": "video", "width": 1920, "height": 1080}
    turned = [{**stream, "side_data_list": [{"rotation": -90}]}]

    assert by_id(run(channel_md, turned))["vertical"]["detail"] == "vertical (1080x1920)"


@pytest.mark.parametrize("text", ["TODO later", "see [your link]", "{{title}}"])
def test_placeholders_are_found(tmp_path, text):
    channel_md = make_channel(tmp_path)
    make_video(channel_md, caption=text)

    assert by_id(run(channel_md))["no-placeholders"]["result"] == "fail"


def test_answers_need_evidence_and_a_reviewer_check(tmp_path):
    channel_md = make_channel(tmp_path)
    make_video(channel_md)

    for answers in (
        {"honest-packaging": {"result": "pass"}},
        {"honest-packaging": {"result": "fine", "note": "n"}},
        {"watched-once": {"result": "pass", "note": "n"}},
        {"has-sound": {"result": "pass", "note": "n"}},
        ["honest-packaging"],
    ):
        with pytest.raises(ValueError):
            record_answers(channel_md, IDEA, answers, now=NOW)


def test_refusal_lists_only_what_stops_the_video(tmp_path):
    channel_md = make_channel(tmp_path)
    make_video(channel_md)

    with pytest.raises(ValueError) as refused:
        refuse_unready(run(channel_md))

    assert "honest-packaging" in str(refused.value)
    assert "rights-recorded" not in str(refused.value)


@pytest.mark.parametrize(
    ("licence", "result"),
    [
        ("CC BY 4.0", "pass"),
        ("own recording", "pass"),
        ("unknown", "fail"),
        ("Not confirmed, asked the developer", "fail"),
        ("?", "fail"),
    ],
)
def test_an_unknown_licence_fails_the_rights_check(tmp_path, licence, result):
    channel_md = make_channel(tmp_path)
    folder = make_video(channel_md)
    assets = [{"asset": "pictures", "source": "an AI model", "licence": licence}]
    (folder / "rights.yaml").write_text(yaml.safe_dump(assets), encoding="utf-8")

    assert by_id(run(channel_md))["rights-recorded"]["result"] == result


def test_rules_older_than_a_month_are_named():
    verified = platform_rules("tiktok")["verified"]

    assert rules_to_recheck({"tiktok", "bluesky"}, verified) == []
    assert rules_to_recheck({"tiktok"}, date(2027, 6, 1))[0]["platform"] == "tiktok"


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_loudness_is_measured_on_a_real_file(tmp_path):
    channel_md = make_channel(tmp_path)
    folder = make_video(channel_md)
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=s=90x160:d=4", "-f", "lavfi",
         "-i", "sine=d=4", "-shortest", str(folder / "video.mp4")],
        check=True,
    )  # fmt: skip
    loud = {"id": "loud", "who": "code", "severity": "required", "text": "Loudness"}
    peak = {"id": "peak", "who": "code", "severity": "required", "text": "Peak"}
    write_layer(
        channel_md.parent,
        checks=[
            {**loud, "rule": "loudness_lufs", "value": [-30, -10]},
            {**peak, "rule": "max_true_peak", "value": -1},
        ],
    )

    results = by_id(run_preflight(channel_md, IDEA, now=NOW))

    assert results["loud"]["result"] == "pass", results["loud"]
    assert results["peak"]["result"] == "pass", results["peak"]
    assert results["vertical"]["detail"] == "vertical (90x160)"
    assert Path(folder / "video.mp4").stat().st_size > 0
