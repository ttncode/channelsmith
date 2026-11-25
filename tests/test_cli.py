import io
import json
import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import doctor
import pytest
import showrunner
import yaml
from showrunner import main
from test_yt_official import FakeYouTube

from providers.manual import MANUAL_COLUMNS
from providers.yt_official import YouTubeReader


@pytest.fixture
def workspace(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    root = tmp_path / "channels"
    assert (
        run(
            capsys,
            "init",
            "--root",
            str(root),
            "--brand",
            "acme",
            "--platform",
            "youtube",
            "--handle",
            "@acme",
            "--language",
            "en",
            "--presentation",
            "faceless",
        )
        == 0
    )
    return root


class OwnerTerminal(io.StringIO):
    """The owner's terminal, answering with the given lines."""

    def __init__(self, *lines):
        super().__init__()
        self.answers = list(lines)

    def readline(self, *args):
        return self.answers.pop(0) + "\n" if self.answers else ""


def test_approve_without_a_terminal_refuses(workspace, capsys, monkeypatch):
    import terminal_approval

    def no_tty(*args, **kwargs):
        raise OSError(6, "No such device or address")

    monkeypatch.setattr(terminal_approval, "open", no_tty, raising=False)

    assert run(capsys, "approve", "--all", "--start", str(workspace)) == 2
    assert "your own terminal" in output(capsys)["error"]


def run(capsys, *argv):
    capsys.readouterr()
    return main(list(argv))


def output(capsys):
    return json.loads(capsys.readouterr().out)


def channel_dir(root):
    return root / "brands" / "acme" / "channels" / "youtube-acme"


def test_init_then_resolve(workspace, capsys):
    assert run(capsys, "resolve", "--start", str(channel_dir(workspace) / "research")) == 0

    assert output(capsys) == {"channels": [str(channel_dir(workspace) / "channel.md")]}


def test_profile_prints_profile(workspace, capsys):
    run(capsys, "profile", "--start", str(channel_dir(workspace)))

    assert output(capsys)["handle"] == "@acme"


def test_use_then_resolve_from_root(workspace, capsys):
    run(capsys, "use", "youtube-acme", "--start", str(workspace))
    run(capsys, "resolve", "--start", str(workspace))

    assert output(capsys)["channels"] == [str(channel_dir(workspace) / "channel.md")]


def test_status(workspace, capsys):
    run(capsys, "status", "--start", str(channel_dir(workspace)))

    assert output(capsys)["channels"][0]["launch_phase"] == "P0"


def test_queue_add_list_decide(workspace, capsys, tmp_path, monkeypatch):
    body = tmp_path / "body.md"
    body.write_text("Pick one", encoding="utf-8")
    start = str(channel_dir(workspace))

    run(
        capsys,
        "queue",
        "add",
        "--start",
        start,
        "--kind",
        "decision",
        "--title",
        "Niche",
        "--body-file",
        str(body),
        "--option",
        "history",
        "--option",
        "space",
    )
    path = output(capsys)["path"]
    run(capsys, "queue", "list", "--all", "--start", str(workspace))
    assert [item["title"] for item in output(capsys)["items"]] == ["Niche"]

    monkeypatch.setattr(showrunner, "open_terminal", lambda: OwnerTerminal("choose 2"))

    assert run(capsys, "approve", "--all", "--start", str(workspace)) == 0
    assert output(capsys)["results"] == [{"path": path, "status": "approved", "choice": 2}]


def test_trend_score(capsys):
    run(
        capsys,
        "trend-score",
        "--velocity",
        "1",
        "--relevance",
        "1",
        "--competition",
        "1",
        "--feasibility",
        "1",
        "--stage",
        "stale",
        "--baseline-uploads",
        "3",
    )

    assert output(capsys) == {
        "fit": 50.0,
        "rejected": False,
        "stage": "stale",
        "low_confidence": True,
    }


def write_import_csv(path, rows):
    lines = [",".join(MANUAL_COLUMNS)]
    published = datetime.now(UTC) - timedelta(days=2)
    for video_id, views in rows:
        lines.append(f"youtube,@rival,{video_id},T,{published:%Y-%m-%dT%H:%M:%SZ},600,{views},,,")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def test_snapshot_import_then_outliers(workspace, capsys, tmp_path):
    start = str(channel_dir(workspace))
    csv_path = write_import_csv(
        tmp_path / "x.csv", [(f"p{n}", 100) for n in range(5)] + [("hit", 600)]
    )

    run(capsys, "snapshot", "import", str(csv_path), "--start", start, "--source", "manual")
    assert output(capsys)["records"] == 6

    run(capsys, "outliers", "--start", start)
    scores = {score["video_id"]: score for score in output(capsys)["outliers"]}
    assert scores["hit"]["score"] == 6.0
    assert (channel_dir(workspace) / "research" / "outliers.csv").is_file()


def test_retention(workspace, capsys):
    old = channel_dir(workspace) / "research" / "snapshots" / "2020-01-01.jsonl"
    old.parent.mkdir(parents=True)
    old.write_text("", encoding="utf-8")

    run(capsys, "retention", "--start", str(channel_dir(workspace)))

    assert output(capsys)["deleted"] == [str(old)]


def test_unknown_channel_exit_2(workspace, capsys):
    assert run(capsys, "use", "nope", "--start", str(workspace)) == 2
    assert "nope" in output(capsys)["error"]


def test_two_channels_refused_for_single_channel_command(workspace, capsys):
    run(
        capsys,
        "init",
        "--root",
        str(workspace),
        "--brand",
        "acme",
        "--platform",
        "tiktok",
        "--handle",
        "@acme",
        "--language",
        "en",
        "--presentation",
        "faceless",
    )

    assert run(capsys, "profile", "--start", str(workspace / "brands" / "acme")) == 2
    assert "2 channels" in output(capsys)["error"]


def test_outside_workspace_exit_2(tmp_path, capsys):
    assert run(capsys, "status", "--start", str(tmp_path)) == 2


def test_doctor_runs_with_fakes(workspace, capsys, monkeypatch):
    monkeypatch.setattr(doctor, "reach_url", lambda url: True)
    monkeypatch.setattr(showrunner.shutil, "which", lambda tool: "/usr/bin/" + tool)

    assert run(capsys, "doctor", "--start", str(channel_dir(workspace))) == 0
    checks = output(capsys)["channels"][0]["checks"]
    assert {check["name"] for check in checks} >= {"profile", "credentials-dir"}


ROOT = Path(__file__).resolve().parent.parent


def fake_reader(monkeypatch, tmp_path, fake):
    reader = YouTubeReader("k", tmp_path / "channels", fetch=fake)
    monkeypatch.setattr(showrunner, "youtube_reader", lambda channel_md: reader)
    return fake


def write_competitors(root, entries):
    path = channel_dir(root) / "research" / "competitors.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(entries), encoding="utf-8")


def test_script_runs_as_a_subprocess(tmp_path):
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "showrunner.py"),
            "trend-score",
            "--velocity",
            "1",
            "--relevance",
            "1",
            "--competition",
            "1",
            "--feasibility",
            "1",
            "--stage",
            "early",
            "--baseline-uploads",
            "5",
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        env={"PATH": os.environ["PATH"]},
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["fit"] == 100.0


def test_snapshot_youtube_only_approved_and_survives_a_bad_handle(
    workspace, capsys, monkeypatch, tmp_path
):
    class OneBadHandle(FakeYouTube):
        def channels(self, params):
            if params.get("forHandle") == "gone":
                return {"items": []}
            return super().channels(params)

    fake = fake_reader(monkeypatch, tmp_path, OneBadHandle(video_count=40))
    write_competitors(
        workspace,
        [
            {"handle": "@rival", "platform": "youtube", "approved": True},
            {"handle": "@gone", "platform": "youtube", "approved": True},
            {"handle": "@maybe", "platform": "youtube", "approved": False},
            {"handle": "@tok", "platform": "tiktok", "approved": True},
        ],
    )
    old = channel_dir(workspace) / "research" / "snapshots" / "2020-01-01.jsonl"
    old.parent.mkdir(parents=True)
    old.write_text("", encoding="utf-8")

    assert run(capsys, "snapshot", "youtube", "--start", str(channel_dir(workspace))) == 0
    result = output(capsys)

    handles = [params["forHandle"] for endpoint, params in fake.calls if endpoint == "channels"]
    assert handles == ["rival", "gone"]
    assert result["records"] == 40
    assert result["errors"] == [
        {"handle": "@gone", "error": "no YouTube channel with handle @gone"}
    ]
    assert result["deleted"] == [str(old)]
    assert "research/snapshots" in result["file"]


def test_snapshot_youtube_own_goes_to_analytics(workspace, capsys, monkeypatch, tmp_path):
    fake = fake_reader(monkeypatch, tmp_path, FakeYouTube(video_count=3))

    run(capsys, "snapshot", "youtube", "--own", "--start", str(channel_dir(workspace)))

    assert "analytics/snapshots" in output(capsys)["file"]
    assert fake.calls[0][1]["forHandle"] == "acme"


def test_snapshot_youtube_own_refused_on_tiktok(workspace, capsys):
    run(
        capsys,
        "init",
        "--root",
        str(workspace),
        "--brand",
        "acme",
        "--platform",
        "tiktok",
        "--handle",
        "@acme",
        "--language",
        "en",
        "--presentation",
        "faceless",
    )
    tiktok = workspace / "brands" / "acme" / "channels" / "tiktok-acme"

    assert run(capsys, "snapshot", "youtube", "--own", "--start", str(tiktok)) == 2
    assert "YouTube channel" in output(capsys)["error"]


def test_snapshot_youtube_without_competitors_names_h5(workspace, capsys):
    assert run(capsys, "snapshot", "youtube", "--start", str(channel_dir(workspace))) == 2
    assert "H5" in output(capsys)["error"]


def test_competitors_file_must_be_a_list_of_handles(workspace, capsys):
    write_competitors(workspace, {"handle": "@rival"})

    assert run(capsys, "snapshot", "youtube", "--start", str(channel_dir(workspace))) == 2
    assert "competitors.yaml" in output(capsys)["error"]


def test_search_youtube_ranks_and_enriches(workspace, capsys, monkeypatch, tmp_path):
    class TwoChannels(FakeYouTube):
        def search(self, params):
            items = (
                [("a1", "UC1"), ("a2", "UC1")]
                if params["q"] == "one"
                else [("b1", "UC1"), ("b2", "UC9")]
            )
            return {
                "items": [
                    {
                        "id": {"videoId": video},
                        "snippet": {"channelId": channel, "channelTitle": channel, "title": video},
                    }
                    for video, channel in items
                ]
            }

    fake = fake_reader(monkeypatch, tmp_path, TwoChannels())

    run(capsys, "search", "youtube", "one", "two", "--start", str(channel_dir(workspace)))
    candidates = output(capsys)["candidates"]

    assert [candidate["channel_id"] for candidate in candidates] == ["UC1", "UC9"]
    assert candidates[0]["hits"] == 3
    assert candidates[0]["handle"] == "@rival"
    assert candidates[0]["subscribers"] == 20000
    assert candidates[0]["uploads"] == 120
    assert {
        params["relevanceLanguage"] for endpoint, params in fake.calls if endpoint == "search"
    } == {"en"}


def test_trend_score_computes_stage_from_vph(capsys):
    run(
        capsys,
        "trend-score",
        "--velocity",
        "1",
        "--relevance",
        "1",
        "--competition",
        "1",
        "--feasibility",
        "1",
        "--first-seen",
        "2026-01-01T00:00:00Z",
        "--current-vph",
        "40",
        "--peak-vph",
        "100",
        "--baseline-uploads",
        "9",
    )

    assert output(capsys)["stage"] == "stale"


def test_missing_body_file_exit_2(workspace, capsys, tmp_path):
    code = run(
        capsys,
        "queue",
        "add",
        "--start",
        str(channel_dir(workspace)),
        "--kind",
        "decision",
        "--title",
        "x",
        "--body-file",
        str(tmp_path / "missing.md"),
    )

    assert code == 2
    assert "missing.md" in output(capsys)["error"]


def test_queue_edit_and_origin(workspace, capsys, tmp_path):
    body = tmp_path / "body.md"
    body.write_text("draft", encoding="utf-8")
    start = str(channel_dir(workspace))
    run(
        capsys,
        "queue",
        "add",
        "--start",
        start,
        "--kind",
        "reply",
        "--title",
        "Hi",
        "--body-file",
        str(body),
        "--origin",
        "engage",
    )
    path = output(capsys)["path"]
    body.write_text("owner text", encoding="utf-8")

    run(capsys, "queue", "edit", path, "--body-file", str(body))

    assert output(capsys)["body"] == "owner text"
    run(capsys, "queue", "list", "--start", start)
    assert output(capsys)["items"][0]["origin"] == "engage"


def test_outliers_report_cadence(workspace, capsys, tmp_path):
    start = str(channel_dir(workspace))
    run(
        capsys,
        "snapshot",
        "import",
        str(write_import_csv(tmp_path / "x.csv", [("a", 1)])),
        "--start",
        start,
    )

    run(capsys, "outliers", "--start", start)

    assert output(capsys)["cadence"]["@rival"]["uploads_per_week"] == 0.25


def write_reference(root, video_id, seconds=20.0):
    cues = [{"start": 0.2, "end": seconds, "text": "Trees talk through roots. Fungi carry it."}]
    reference = {
        "platform": "youtube",
        "video_id": video_id,
        "source_url": "u",
        "fetched_on": "2026-11-25",
        "punctuated": True,
        "cues": cues,
    }
    path = channel_dir(root) / "research" / "reference-scripts" / f"youtube-{video_id}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(reference), encoding="utf-8")


def write_idea_script(root, voiceover="This tree is older than the pyramids."):
    path = channel_dir(root) / "scripts" / "2026-12-01-trees" / "script.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "---\nidea_id: 2026-12-01-trees\nformat: short\ntitle: Trees\n---\n"
        f"| time | voiceover | on-screen | visual |\n|---|---|---|---|\n| 0:00 | {voiceover} | Old | tree |\n",
        encoding="utf-8",
    )
    return path


def test_features_writes_csv(workspace, capsys):
    write_reference(workspace, "a")

    run(capsys, "features", "--start", str(channel_dir(workspace)))

    result = output(capsys)
    assert result["rows"][0]["video_id"] == "a"
    assert result["low_confidence"] == {"short": True, "long": True}
    assert (channel_dir(workspace) / "research" / "script-features.csv").is_file()


def test_lint_writes_check(workspace, capsys):
    write_idea_script(workspace)
    write_reference(workspace, "a")

    run(capsys, "lint", "2026-12-01-trees", "--start", str(channel_dir(workspace)))

    assert output(capsys)["status"] == "pass"
    assert (channel_dir(workspace) / "scripts" / "2026-12-01-trees" / "script.check.json").is_file()


def test_listen_writes_first_wps(workspace, capsys, tmp_path):
    write_idea_script(workspace, voiceover="Trees talk.")
    words = {
        "word_segments": [
            {"word": "Trees", "start": 0.0, "end": 0.5},
            {"word": "talk.", "start": 0.5, "end": 1.0},
        ]
    }
    (tmp_path / "w.json").write_text(json.dumps(words), encoding="utf-8")

    run(
        capsys,
        "listen",
        "2026-12-01-trees",
        "--whisperx-json",
        str(tmp_path / "w.json"),
        "--start",
        str(channel_dir(workspace)),
    )

    result = output(capsys)
    assert result["wer"] == 0.0
    assert result["wps_written"] == 2.0
    run(capsys, "profile", "--start", str(channel_dir(workspace)))
    assert output(capsys)["voice"]["wps_measured"] == 2.0


def test_benchmark_uses_outliers_of_the_format(workspace, capsys):
    research = channel_dir(workspace) / "research"
    write_reference(workspace, "hit")
    write_reference(workspace, "meh")
    research.joinpath("outliers.csv").write_text(
        "video_id,level\nhit,study\nmeh,\n", encoding="utf-8"
    )

    run(capsys, "benchmark", "--format", "short", "--start", str(channel_dir(workspace)))

    bands = output(capsys)
    assert bands["n"] == 1
    assert bands["low_confidence"] is True
    assert (research / "benchmark" / "short" / "benchmark.yaml").is_file()


def test_qc_reads_inputs_file(workspace, capsys):
    render_dir = channel_dir(workspace) / "renders" / "2026-12-01-trees"
    render_dir.mkdir(parents=True)
    write_idea_script(workspace)
    measure = {
        "duration_s": 20.0,
        "width": 1080,
        "height": 1920,
        "first_word_s": 0.1,
        "tail_s": 0.4,
        "gaps": [],
        "wer": 0.0,
        "words_per_minute": 150.0,
        "integrated_lufs": -14.0,
        "true_peak_dbtp": -2.0,
        "check_errors": 0,
    }
    (render_dir / "measure.json").write_text(json.dumps(measure), encoding="utf-8")
    (render_dir / "qc-inputs.yaml").write_text(
        "verdicts: {captions_safe_zone: pass, originality: pass, policy: pass}\n", encoding="utf-8"
    )

    run(capsys, "qc", "2026-12-01-trees", "--start", str(channel_dir(workspace)))

    assert output(capsys)["status"] == "pass"
    assert (render_dir / "qc-report.md").is_file()


def test_review_check_drops_unanchored(workspace, capsys, tmp_path):
    render_dir = channel_dir(workspace) / "renders" / "2026-12-01-trees"
    render_dir.mkdir(parents=True)
    (render_dir / "words.json").write_text(
        json.dumps([{"word": "a", "start": 1.0, "end": 1.2}]), encoding="utf-8"
    )
    claims = [
        {"timestamp": 1.1, "reason": "r", "cut": "c"},
        {"timestamp": 9.0, "reason": "r", "cut": "c"},
    ]
    (tmp_path / "claims.json").write_text(json.dumps(claims), encoding="utf-8")

    run(
        capsys,
        "review-check",
        "2026-12-01-trees",
        "--claims",
        str(tmp_path / "claims.json"),
        "--start",
        str(channel_dir(workspace)),
    )

    result = output(capsys)
    assert len(result["kept"]) == 1
    assert len(result["dropped"]) == 1


def test_ideas_add_list_status(workspace, capsys):
    start = str(channel_dir(workspace))
    run(
        capsys,
        "ideas",
        "add",
        "--title",
        "Why trees talk",
        "--pillar",
        "hub",
        "--format",
        "short",
        "--target-date",
        "2026-12-01",
        "--source",
        "gaps.md",
        "--start",
        start,
    )
    idea_id = output(capsys)["id"]

    run(capsys, "ideas", "status", idea_id, "approved", "--start", start)
    run(capsys, "ideas", "list", "--status", "approved", "--start", start)

    assert [idea["id"] for idea in output(capsys)["ideas"]] == [idea_id]


def test_make_runs_pipeline_and_qc(workspace, capsys, monkeypatch):
    write_idea_script(workspace)

    def fake_produce(script_path, *, profile, runner=None):
        render_dir = script_path.parents[2] / "renders" / "2026-12-01-trees"
        render_dir.mkdir(parents=True, exist_ok=True)
        measure = {
            "duration_s": 10.0,
            "width": 1080,
            "height": 1920,
            "first_word_s": 0.1,
            "tail_s": 0.3,
            "gaps": [],
            "wer": 0.0,
            "integrated_lufs": -14.0,
            "true_peak_dbtp": -2.0,
            "check_errors": 0,
        }
        (render_dir / "measure.json").write_text(json.dumps(measure), encoding="utf-8")
        return {"render_dir": str(render_dir), "measure": measure}

    monkeypatch.setattr(showrunner, "produce_faceless", fake_produce)

    assert run(capsys, "make", "2026-12-01-trees", "--start", str(channel_dir(workspace))) == 0
    result = output(capsys)
    assert result["qc"]["status"] == "fail"
    assert {fail["check"] for fail in result["qc"]["hard_fails"]} == {
        "captions_safe_zone",
        "originality",
        "policy",
    }


def test_chapters_keep_silent_beats_aligned(workspace, capsys, monkeypatch):
    path = channel_dir(workspace) / "scripts" / "2026-12-01-trees" / "script.md"
    path.parent.mkdir(parents=True)
    rows = "\n".join(
        f"| 0:00 | {voice} | {label} | |"
        for voice, label in [
            ("one", "A"),
            ("", "Card"),
            ("three", "C"),
            ("four", "D"),
            ("five", "E"),
        ]
    )
    path.write_text(
        "---\nidea_id: 2026-12-01-trees\nformat: long\ntitle: T\n---\n"
        f"| time | voiceover | on-screen | visual |\n|---|---|---|---|\n{rows}\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(showrunner, "ffprobe_json", lambda wav: {"format": {"duration": "20"}})

    run(capsys, "chapters", "2026-12-01-trees", "--start", str(channel_dir(workspace)))

    assert output(capsys)["chapters"] == ["0:00 A", "0:20 C", "0:40 D", "1:00 E"]


@pytest.mark.parametrize("command", ["lint", "qc", "review-check"])
def test_idea_id_with_path_parts_refused(workspace, capsys, tmp_path, command):
    extra = ["--claims", str(tmp_path / "c.json")] if command == "review-check" else []

    assert run(capsys, command, "../../escape", *extra, "--start", str(channel_dir(workspace))) == 2
    assert "idea id" in output(capsys)["error"]


def test_front_matter_idea_id_must_match_folder(workspace, capsys):
    path = write_idea_script(workspace)
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            "idea_id: 2026-12-01-trees", "idea_id: 2026-12-02-other"
        ),
        encoding="utf-8",
    )

    assert run(capsys, "lint", "2026-12-01-trees", "--start", str(channel_dir(workspace))) == 2
    assert "must match" in output(capsys)["error"]


def test_qc_inputs_with_nulls(workspace, capsys):
    render_dir = channel_dir(workspace) / "renders" / "2026-12-01-trees"
    render_dir.mkdir(parents=True)
    write_idea_script(workspace)
    (render_dir / "measure.json").write_text(json.dumps({"duration_s": 5.0}), encoding="utf-8")
    (render_dir / "qc-inputs.yaml").write_text("verdicts:\nintentional_gaps:\n", encoding="utf-8")

    assert run(capsys, "qc", "2026-12-01-trees", "--start", str(channel_dir(workspace))) == 0
    assert output(capsys)["status"] == "fail"


def test_make_refuses_on_camera(workspace, capsys):
    run(
        capsys,
        "init",
        "--root",
        str(workspace),
        "--brand",
        "acme",
        "--platform",
        "tiktok",
        "--handle",
        "@cam",
        "--language",
        "en",
        "--presentation",
        "on-camera",
    )
    tiktok = workspace / "brands" / "acme" / "channels" / "tiktok-cam"
    script = tiktok / "scripts" / "2026-12-01-trees" / "script.md"
    script.parent.mkdir(parents=True)
    script.write_text(write_idea_script(workspace).read_text(encoding="utf-8"), encoding="utf-8")

    assert run(capsys, "make", "2026-12-01-trees", "--start", str(tiktok)) == 2
    assert "faceless" in output(capsys)["error"]


def test_voice_command_prepares_the_voice(workspace, capsys, monkeypatch):
    write_idea_script(workspace)
    seen = {}

    def fake_prepare(script_path, *, profile, runner=None):
        seen["script"] = script_path
        return {
            "render_dir": "r",
            "voice": "v.wav",
            "words": [{"word": "a"}],
            "steps": ["tts"],
            "script": {},
        }

    monkeypatch.setattr(showrunner, "prepare_voice", fake_prepare)

    run(capsys, "voice", "2026-12-01-trees", "--start", str(channel_dir(workspace)))

    assert output(capsys) == {"render_dir": "r", "voice": "v.wav", "words": 1, "steps": ["tts"]}
    assert seen["script"].name == "script.md"


def test_listen_defaults_to_the_voice_transcript(workspace, capsys):
    write_idea_script(workspace, voiceover="Trees talk.")
    render_dir = channel_dir(workspace) / "renders" / "2026-12-01-trees"
    render_dir.mkdir(parents=True)
    words = {
        "word_segments": [
            {"word": "Trees", "start": 0.0, "end": 0.5},
            {"word": "talk.", "start": 0.5, "end": 1.0},
        ]
    }
    (render_dir / "voice.json").write_text(json.dumps(words), encoding="utf-8")

    run(capsys, "listen", "2026-12-01-trees", "--start", str(channel_dir(workspace)))

    assert output(capsys)["wer"] == 0.0


def test_transcript_import(workspace, capsys, tmp_path):
    source = tmp_path / "t.vtt"
    source.write_text("WEBVTT\n\n00:00:01.000 --> 00:00:02.000\nHi.\n", encoding="utf-8")

    run(
        capsys,
        "transcript",
        "import",
        str(source),
        "--video-id",
        "7300",
        "--platform",
        "tiktok",
        "--source-url",
        "https://tiktok.com/x",
        "--start",
        str(channel_dir(workspace)),
    )

    assert output(capsys)["file"].endswith("tiktok-7300.json")


def test_manual_transcripts_setting_blocks_fetch(workspace, capsys):
    channel_md = channel_dir(workspace) / "channel.md"
    channel_md.write_text(
        channel_md.read_text(encoding="utf-8").replace(
            "credentials:", "providers:\n  transcripts: manual\ncredentials:"
        ),
        encoding="utf-8",
    )

    assert (
        run(capsys, "transcript", "fetch", "abcdefghijk", "--start", str(channel_dir(workspace)))
        == 2
    )
    assert "manual" in output(capsys)["error"]


def test_features_reports_formats_without_transcripts(workspace, capsys):
    write_reference(workspace, "a")

    run(capsys, "features", "--start", str(channel_dir(workspace)))

    assert output(capsys)["low_confidence"] == {"short": True, "long": True}


def test_marks_must_be_a_mapping(workspace, capsys, tmp_path):
    research = channel_dir(workspace) / "research"
    research.mkdir(parents=True, exist_ok=True)
    research.joinpath("outliers.csv").write_text("video_id,level\n", encoding="utf-8")
    (tmp_path / "marks.yaml").write_text("- a\n", encoding="utf-8")

    code = run(
        capsys,
        "benchmark",
        "--format",
        "short",
        "--marks",
        str(tmp_path / "marks.yaml"),
        "--start",
        str(channel_dir(workspace)),
    )

    assert code == 2
    assert "marks" in output(capsys)["error"]


def ready_to_publish(root):
    channel = channel_dir(root)
    idea = "2026-12-01-trees"
    (channel / "scripts" / idea).mkdir(parents=True, exist_ok=True)
    (channel / "scripts" / idea / "script.check.json").write_text(
        '{"status": "pass"}', encoding="utf-8"
    )
    render = channel / "renders" / idea
    render.mkdir(parents=True, exist_ok=True)
    (render / "qc-report.json").write_text('{"status": "pass"}', encoding="utf-8")
    (render / "final.mp4").write_bytes(b"v")
    (render / "package.yaml").write_text(
        yaml.safe_dump({"title": "T", "category_id": 27, "ai_disclosure": False}), encoding="utf-8"
    )
    return idea


def test_publish_queue_batch_run(workspace, capsys, monkeypatch):
    import publish

    idea = ready_to_publish(workspace)
    start = str(channel_dir(workspace))
    monkeypatch.setattr(
        publish, "upload_video", lambda *a, **k: {"video_id": "v9", "url": "https://youtu.be/v9"}
    )

    run(capsys, "publish", "queue", idea, "--start", start)
    item = output(capsys)["path"]
    run(capsys, "publish", "batch", "--week", "2026-W49", "--start", start)
    batch = output(capsys)["path"]
    monkeypatch.setattr(showrunner, "open_terminal", lambda: OwnerTerminal("y"))
    run(capsys, "approve", "--start", start)
    assert output(capsys)["results"][0]["path"] == batch

    assert run(capsys, "publish", "run", "--all", "--start", start) == 0
    result = output(capsys)
    assert result["results"] == [
        {
            "item": item,
            "status": "published",
            "video_id": "v9",
            "url": "https://youtu.be/v9",
            "go_live_at": None,
            "privacy": "private",
        }
    ]
    assert result["errors"] == []


def test_publish_run_reports_unapproved(workspace, capsys):
    idea = ready_to_publish(workspace)
    start = str(channel_dir(workspace))
    run(capsys, "publish", "queue", idea, "--start", start)

    run(capsys, "publish", "run", idea, "--start", start)

    assert "not approved" in output(capsys)["errors"][0]["error"]


def test_publish_record(workspace, capsys):
    published = channel_dir(workspace) / "published"
    published.mkdir(exist_ok=True)
    (published / "2026-12-01-trees.yaml").write_text(
        "idea_id: 2026-12-01-trees\nplatform: tiktok\nstatus: packaged\n", encoding="utf-8"
    )

    run(
        capsys,
        "publish",
        "record",
        "2026-12-01-trees",
        "--url",
        "u",
        "--video-id",
        "1",
        "--start",
        str(channel_dir(workspace)),
    )

    assert output(capsys)["file"].endswith("2026-12-01-trees.yaml")


def test_auth_youtube_runs_yutu_interactively_and_records(workspace, capsys, monkeypatch):
    seen = {}

    def fake_run(argv, **kwargs):
        seen["argv"], seen["kwargs"] = argv, kwargs
        return subprocess.CompletedProcess(argv, 0)

    monkeypatch.setattr(showrunner.subprocess, "run", fake_run)

    assert run(capsys, "auth", "youtube", "--start", str(channel_dir(workspace))) == 0
    assert seen["argv"][:2] == ["yutu", "auth"]
    assert "capture_output" not in seen["kwargs"]
    assert output(capsys)["platform"] == "youtube"


def test_mcp_config_written(workspace, capsys):
    run(capsys, "mcp-config", "--write", "--start", str(workspace))

    config = json.loads((workspace / ".mcp.json").read_text(encoding="utf-8"))
    assert "yutu-youtube-acme" in config["mcpServers"]


def test_publish_run_continues_after_an_unexpected_error(workspace, capsys, monkeypatch):
    import publish

    idea = ready_to_publish(workspace)
    start = str(channel_dir(workspace))
    run(capsys, "publish", "queue", idea, "--start", start)

    def explode(*args, **kwargs):
        raise KeyError("payload")

    monkeypatch.setattr(publish, "run_publish", explode)

    assert run(capsys, "publish", "run", "--all", "--start", start) == 0
    assert "payload" in output(capsys)["errors"][0]["error"]


def test_publish_run_for_an_unknown_idea(workspace, capsys):
    assert (
        run(capsys, "publish", "run", "2026-12-09-nope", "--start", str(channel_dir(workspace)))
        == 2
    )
    assert "2026-12-09-nope" in output(capsys)["error"]


def test_auth_youtube_failure_records_nothing(workspace, capsys, monkeypatch):
    from auth import last_auth

    monkeypatch.setattr(
        showrunner.subprocess, "run", lambda argv, **kwargs: subprocess.CompletedProcess(argv, 1)
    )

    assert run(capsys, "auth", "youtube", "--start", str(channel_dir(workspace))) == 2
    credentials = workspace.parent / "home" / ".config" / "showrunner" / "youtube-acme"
    assert last_auth(credentials, "youtube") is None


def test_auth_youtube_uses_the_channel_env(workspace, capsys, monkeypatch):
    seen = {}

    def fake_run(argv, **kwargs):
        seen.update(kwargs)
        return subprocess.CompletedProcess(argv, 0)

    monkeypatch.setattr(showrunner.subprocess, "run", fake_run)

    run(capsys, "auth", "youtube", "--start", str(channel_dir(workspace)))

    assert seen["env"]["YUTU_ROOT"] == "/"


def test_mcp_config_keeps_other_servers(workspace, capsys):
    (workspace / ".mcp.json").write_text(
        json.dumps({"mcpServers": {"other": {"command": "x"}}, "x": 1}), encoding="utf-8"
    )

    run(capsys, "mcp-config", "--write", "--start", str(workspace))

    config = json.loads((workspace / ".mcp.json").read_text(encoding="utf-8"))
    assert {"other", "yutu-youtube-acme"} <= set(config["mcpServers"])
    assert config["x"] == 1


def test_publish_record_for_an_unknown_idea(workspace, capsys):
    code = run(
        capsys,
        "publish",
        "record",
        "2026-12-09-nope",
        "--url",
        "u",
        "--video-id",
        "1",
        "--start",
        str(channel_dir(workspace)),
    )

    assert code == 2


LONG = "vidlong0001"
SHORT = "vidshort001"


class FakeAnalytics:
    def __init__(self):
        self.curves = []

    def video_stats(self, start, end):
        return [
            {"video": LONG, "creatorContentType": "VIDEO_ON_DEMAND", "views": 900},
            {"video": SHORT, "creatorContentType": "SHORTS", "views": 3000, "engagedViews": 2100},
        ]

    def traffic_sources(self, start, end):
        return [{"insightTrafficSourceType": "YT_SEARCH", "views": 500}]

    def countries(self, start, end):
        return [{"country": "US", "views": 700}, {"country": "IN", "views": 300}]

    def retention_curve(self, video_id):
        self.curves.append(video_id)
        return retention_rows()


def retention_rows(steep_at=None):
    rows, watch = [], 1.0
    for index in range(1, 101):
        ratio = index / 100
        watch -= 0.004 + (0.06 if steep_at == round(ratio, 2) else 0)
        rows.append(
            {
                "elapsedVideoTimeRatio": ratio,
                "audienceWatchRatio": watch,
                "relativeRetentionPerformance": 0.55,
            }
        )
    return rows


def publish_video(channel, idea, video_id, go_live, fmt):
    (channel / "published").mkdir(exist_ok=True)
    record = {
        "idea_id": idea,
        "platform": "youtube",
        "status": "published",
        "video_id": video_id,
        "go_live_at": go_live,
    }
    (channel / "published" / f"{idea}.yaml").write_text(yaml.safe_dump(record), encoding="utf-8")
    script = channel / "scripts" / idea
    script.mkdir(parents=True, exist_ok=True)
    (script / "script.md").write_text(
        f"---\nidea_id: {idea}\nformat: {fmt}\n---\n\n| time | voiceover | on-screen | visual |\n|---|---|---|---|\n"
        "| 0:00 | Hook | | |\n| 0:20 | Long setup | | |\n",
        encoding="utf-8",
    )
    render = channel / "renders" / idea
    render.mkdir(parents=True, exist_ok=True)
    (render / "measure.json").write_text(
        json.dumps({"duration_s": 100.0, "gaps": []}), encoding="utf-8"
    )


def test_pull_writes_the_week_and_due_curves_once(workspace, capsys, monkeypatch):
    channel = channel_dir(workspace)
    publish_video(channel, "2026-11-01-old", LONG, "2026-11-02T15:00:00Z", "long")
    publish_video(channel, "2026-11-03-short", SHORT, "2026-11-04T15:00:00Z", "short")
    publish_video(channel, "2026-11-24-new", "vidnew00001", "2026-11-24T15:00:00Z", "long")
    fake = FakeAnalytics()
    monkeypatch.setattr(showrunner, "analytics_client", lambda channel_md: fake)
    monkeypatch.setattr(showrunner, "utc_now", lambda: datetime(2026, 11, 25, 9, tzinfo=UTC))

    assert run(capsys, "analyze", "pull", "--week", "2026-W47", "--start", str(channel)) == 0
    result = output(capsys)

    week = json.loads((channel / "analytics" / "youtube-2026-W47.json").read_text(encoding="utf-8"))
    assert week["period"] == {"start": "2026-11-16", "end": "2026-11-22"}
    assert week["countries"][0] == {"country": "US", "views": 700}
    assert result["retention"] == [str(channel / "analytics" / "retention" / f"{LONG}.csv")]
    assert {skip["video_id"]: skip["reason"] for skip in result["skipped"]} == {
        SHORT: "short: loops inflate the curve (open question 10)",
        "vidnew00001": "live under 7 days",
    }

    run(capsys, "analyze", "pull", "--week", "2026-W47", "--start", str(channel))
    assert fake.curves == [LONG]


def test_pull_on_tiktok_points_to_the_export(workspace, capsys, monkeypatch):
    channel = channel_dir(workspace)
    monkeypatch.setattr(showrunner, "load_channel_profile", lambda path: {"platform": "tiktok"})

    assert run(capsys, "analyze", "pull", "--week", "2026-W47", "--start", str(channel)) == 2
    assert "tiktok-export" in output(capsys)["error"]


def test_dropoffs_report_lists_each_drop_with_an_empty_label(workspace, capsys):
    channel = channel_dir(workspace)
    retention = channel / "analytics" / "retention"
    retention.mkdir(parents=True)
    ids = ["vidbase0001", "vidbase0002", "vidbase0003", LONG]
    for number, video_id in enumerate(ids):
        publish_video(
            channel,
            f"2026-11-0{number + 1}-v",
            video_id,
            f"2026-11-0{number + 1}T15:00:00Z",
            "long",
        )
        rows = retention_rows(0.3 if video_id == LONG else None)
        lines = ["elapsedVideoTimeRatio,audienceWatchRatio,relativeRetentionPerformance"]
        lines += [f"{r['elapsedVideoTimeRatio']},{r['audienceWatchRatio']},0.5" for r in rows]
        (retention / f"{video_id}.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")

    assert run(capsys, "analyze", "dropoffs", "--week", "2026-W48", "--start", str(channel)) == 0
    result = output(capsys)

    report = (channel / "analytics" / "dropoffs-2026-W48.md").read_text(encoding="utf-8")
    assert result["videos"] == 4
    assert f"## {LONG} 2026-11-04-v" in report
    assert "- 0:30 beat 2 “Long setup”" in report
    assert report.count("label:") == 1

    run(capsys, "analyze", "dropoffs", "--week", "2026-W49", "--start", str(channel))
    assert output(capsys)["videos"] == 0


def test_review_writes_the_numbers(workspace, capsys):
    channel = channel_dir(workspace)

    assert run(capsys, "analyze", "review", "--week", "2026-W47", "--start", str(channel)) == 0

    assert output(capsys)["week"] == "2026-W47"
    assert (
        (channel / "analytics" / "review-2026-W47.md")
        .read_text(encoding="utf-8")
        .startswith("# Weekly review 2026-W47")
    )


def test_bad_video_id_in_a_record_is_skipped(workspace, capsys, monkeypatch):
    channel = channel_dir(workspace)
    publish_video(channel, "2026-11-01-old", "../../etc", "2026-11-02T15:00:00Z", "long")
    monkeypatch.setattr(showrunner, "analytics_client", lambda channel_md: FakeAnalytics())
    monkeypatch.setattr(showrunner, "utc_now", lambda: datetime(2026, 11, 25, 9, tzinfo=UTC))

    run(capsys, "analyze", "pull", "--week", "2026-W47", "--start", str(channel))

    assert output(capsys)["skipped"] == [
        {"video_id": "../../etc", "reason": "not a YouTube video id"}
    ]


def write_retention(channel, video_id, steep_at=None):
    retention = channel / "analytics" / "retention"
    retention.mkdir(parents=True, exist_ok=True)
    lines = ["elapsedVideoTimeRatio,audienceWatchRatio,relativeRetentionPerformance"]
    rows = retention_rows(steep_at)
    lines += [f"{r['elapsedVideoTimeRatio']},{r['audienceWatchRatio']},0.5" for r in rows]
    (retention / f"{video_id}.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")


def dropoffs(capsys, channel, week):
    assert run(capsys, "analyze", "dropoffs", "--week", week, "--start", str(channel)) == 0
    return output(capsys)


def four_curves(channel):
    for number, video_id in enumerate(["vidbase0001", "vidbase0002", "vidbase0003", LONG]):
        publish_video(
            channel,
            f"2026-11-0{number + 1}-v",
            video_id,
            f"2026-11-0{number + 1}T15:00:00Z",
            "long",
        )
        write_retention(channel, video_id, 0.3 if video_id == LONG else None)


def test_rerunning_dropoffs_keeps_filled_labels(workspace, capsys):
    channel = channel_dir(workspace)
    four_curves(channel)
    dropoffs(capsys, channel, "2026-W48")
    report = channel / "analytics" / "dropoffs-2026-W48.md"
    report.write_text(
        report.read_text(encoding="utf-8").replace("  label:", "  label: slow setup"),
        encoding="utf-8",
    )

    assert dropoffs(capsys, channel, "2026-W48")["videos"] == 0
    assert "label: slow setup" in report.read_text(encoding="utf-8")
    run(capsys, "analyze", "review", "--week", "2026-W48", "--start", str(channel))
    assert output(capsys)["drop_labels"] == {"slow setup": [LONG]}


def test_video_waiting_for_a_baseline_is_analysed_later(workspace, capsys):
    channel = channel_dir(workspace)
    publish_video(channel, "2026-11-04-v", LONG, "2026-11-04T15:00:00Z", "long")
    write_retention(channel, LONG, 0.3)

    assert dropoffs(capsys, channel, "2026-W47")["waiting"] == [
        {"video_id": LONG, "reason": "fewer than 3 other long videos with a curve"}
    ]
    assert "## " not in (channel / "analytics" / "dropoffs-2026-W47.md").read_text(encoding="utf-8")

    for number, video_id in enumerate(["vidbase0001", "vidbase0002", "vidbase0003"]):
        publish_video(
            channel,
            f"2026-11-0{number + 1}-v",
            video_id,
            f"2026-11-0{number + 1}T15:00:00Z",
            "long",
        )
        write_retention(channel, video_id)
    result = dropoffs(capsys, channel, "2026-W48")

    assert result["videos"] == 4
    assert "- 0:30 beat 2" in (channel / "analytics" / "dropoffs-2026-W48.md").read_text(
        encoding="utf-8"
    )


def test_unreadable_measure_waits(workspace, capsys):
    channel = channel_dir(workspace)
    four_curves(channel)
    (channel / "renders" / "2026-11-04-v" / "measure.json").write_text("{oops", encoding="utf-8")

    waiting = dropoffs(capsys, channel, "2026-W48")["waiting"]

    assert {"video_id": LONG, "reason": "no readable duration in measure.json"} in waiting


def test_drops_use_the_rendered_beat_timing(workspace, capsys):
    import wave

    channel = channel_dir(workspace)
    four_curves(channel)
    audio = channel / "renders" / "2026-11-04-v" / "audio"
    audio.mkdir(parents=True)
    for index, seconds in ((1, 35), (2, 40)):
        with wave.open(str(audio / f"beat-{index}.wav"), "wb") as file:
            file.setnchannels(1)
            file.setsampwidth(2)
            file.setframerate(8000)
            file.writeframes(b"\0\0" * 8000 * seconds)

    dropoffs(capsys, channel, "2026-W48")

    assert "- 0:30 beat 1 “Hook”" in (channel / "analytics" / "dropoffs-2026-W48.md").read_text(
        encoding="utf-8"
    )


def test_empty_curve_is_not_cached(workspace, capsys, monkeypatch):
    channel = channel_dir(workspace)
    publish_video(channel, "2026-11-01-old", LONG, "2026-11-02T15:00:00Z", "long")
    fake = FakeAnalytics()
    fake.retention_curve = lambda video_id: fake.curves.append(video_id) or []
    monkeypatch.setattr(showrunner, "analytics_client", lambda channel_md: fake)
    monkeypatch.setattr(showrunner, "utc_now", lambda: datetime(2026, 11, 25, 9, tzinfo=UTC))

    run(capsys, "analyze", "pull", "--week", "2026-W47", "--start", str(channel))
    assert {"video_id": LONG, "reason": "no retention data yet"} in output(capsys)["skipped"]
    run(capsys, "analyze", "pull", "--week", "2026-W47", "--start", str(channel))

    assert fake.curves == [LONG, LONG]
    assert not (channel / "analytics" / "retention" / f"{LONG}.csv").exists()


def test_record_without_idea_is_skipped(workspace, capsys, monkeypatch):
    channel = channel_dir(workspace)
    (channel / "published").mkdir(exist_ok=True)
    (channel / "published" / "x.yaml").write_text(
        "platform: youtube\nstatus: published\nvideo_id: vidlong0001\ngo_live_at: 2026-11-02T15:00:00Z\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(showrunner, "analytics_client", lambda channel_md: FakeAnalytics())
    monkeypatch.setattr(showrunner, "utc_now", lambda: datetime(2026, 11, 25, 9, tzinfo=UTC))

    assert run(capsys, "analyze", "pull", "--week", "2026-W47", "--start", str(channel)) == 0
    assert output(capsys)["skipped"] == [
        {"video_id": LONG, "reason": "no idea id in its publish record"}
    ]


def test_default_week_is_last_iso_week(workspace, capsys, monkeypatch):
    channel = channel_dir(workspace)
    monkeypatch.setattr(showrunner, "analytics_client", lambda channel_md: FakeAnalytics())
    monkeypatch.setattr(showrunner, "utc_now", lambda: datetime(2027, 1, 4, 9, tzinfo=UTC))

    run(capsys, "analyze", "pull", "--start", str(channel))

    assert output(capsys)["file"].endswith("youtube-2026-W53.json")


def test_dropoffs_on_tiktok_points_to_studio(workspace, capsys, monkeypatch):
    monkeypatch.setattr(showrunner, "load_channel_profile", lambda path: {"platform": "tiktok"})

    assert (
        run(
            capsys,
            "analyze",
            "dropoffs",
            "--week",
            "2026-W47",
            "--start",
            str(channel_dir(workspace)),
        )
        == 2
    )
    assert "TikTok Studio" in output(capsys)["error"]


class FakeComments:
    def __init__(self):
        self.posted = []

    def my_channel_id(self):
        return "UCowner"

    def threads(self, channel_id, *, since):
        return [
            {
                "comment_id": "c1",
                "video_id": LONG,
                "author": "Ana",
                "author_channel_id": "UCana",
                "text": "How old are pines?",
                "published_at": "2026-11-24T08:00:00Z",
                "like_count": 1,
            }
        ]

    def held(self, channel_id, status):
        return []

    def reply(self, parent_id, text):
        self.posted.append((parent_id, text))
        return "r1"


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")
    return str(path)


def test_engage_fetch_select_queue_post(workspace, capsys, monkeypatch):
    import terminal_approval
    from approval_queue import decide

    channel = channel_dir(workspace)
    fake = FakeComments()
    monkeypatch.setattr(showrunner, "comments_client", lambda channel_md: fake)
    monkeypatch.setattr(showrunner, "utc_now", lambda: datetime(2026, 11, 25, 9, tzinfo=UTC))
    start = ["--start", str(channel)]

    run(capsys, "engage", "fetch", *start)
    fetched = output(capsys)["file"]
    data = json.loads(Path(fetched).read_text(encoding="utf-8"))
    assert data["comments"][0]["comment_id"] == "c1"

    data["comments"][0].update(category="question", action="reply")
    write_json(Path(fetched), data)
    run(capsys, "engage", "select", "--file", fetched, *start)
    assert [c["comment_id"] for c in output(capsys)["reply"]] == ["c1"]

    drafts = write_json(
        channel / "comments" / "drafts.json",
        [
            {
                "comment_id": "c1",
                "video_id": LONG,
                "quote": "How old are pines?",
                "category": "question",
                "text": "Some bristlecone pines pass 4,800 years.",
            }
        ],
    )
    run(capsys, "engage", "queue", "--file", drafts, "--comments", fetched, *start)
    item = output(capsys)["pending"]
    decide(
        Path(item),
        "approve",
        answer="y",
        confirmed_by=terminal_approval.CONFIRMED_BY,
        now=datetime(2026, 11, 25, tzinfo=UTC),
    )
    monkeypatch.setattr("engage.SPACING_SECONDS", 0)

    assert run(capsys, "engage", "post", item, *start) == 0
    assert output(capsys)["posted"] == [{"comment_id": "c1", "reply_id": "r1"}]
    assert fake.posted == [("c1", "Some bristlecone pines pass 4,800 years.")]


def test_engage_due_exit_code(workspace, capsys, monkeypatch):
    channel = channel_dir(workspace)
    monkeypatch.setattr(showrunner, "utc_now", lambda: datetime(2026, 11, 25, 9, tzinfo=UTC))

    assert run(capsys, "engage", "due", "--exit-code", "--start", str(workspace)) == 2
    capsys.readouterr()
    publish_video(channel, "2026-11-25-v", LONG, "2026-11-25T08:10:00Z", "long")
    assert run(capsys, "engage", "due", "--exit-code", "--start", str(workspace)) == 0
    assert output(capsys)["due"][0]["pass"] == "early-45"


def test_consent_needs_the_owners_terminal(workspace, capsys, monkeypatch):
    import terminal_approval

    def no_tty(*args, **kwargs):
        raise OSError(6, "No such device or address")

    monkeypatch.setattr(terminal_approval, "open", no_tty, raising=False)

    assert run(capsys, "consent", "faq-replies", "--start", str(channel_dir(workspace))) == 2
    assert "your own terminal" in output(capsys)["error"]


def test_brake_stops_autopilot(workspace, capsys):
    start = ["--start", str(channel_dir(workspace))]

    assert run(capsys, "autopilot", "check", *start) == 0
    capsys.readouterr()
    run(capsys, "brake", "set", "--reason", "QC failed", *start)
    capsys.readouterr()

    assert run(capsys, "autopilot", "check", *start) == 2
    assert "QC failed" in output(capsys)["error"]


def test_autopilot_on_and_off(workspace, capsys, monkeypatch):
    import autopilot

    stored = {"text": ""}

    def crontab(argv, input=None):
        if argv == ["crontab", "-l"]:
            return subprocess.CompletedProcess(argv, 0, stored["text"], "")
        stored["text"] = input
        return subprocess.CompletedProcess(argv, 0, "", "")

    monkeypatch.setattr(showrunner, "crontab_runner", crontab)

    assert run(capsys, "autopilot", "on", "--start", str(workspace)) == 0
    assert autopilot.MARK_BEGIN in stored["text"]
    run(capsys, "autopilot", "off", "--start", str(workspace))
    assert stored["text"] == ""


def test_notify_with_notify_none(workspace, capsys, monkeypatch):
    monkeypatch.setattr(
        showrunner,
        "load_channel_profile",
        lambda path: {
            "id": "youtube-acme",
            "notify": "none",
            "credentials": "~/.config/showrunner/youtube-acme/",
        },
    )

    assert (
        run(capsys, "notify", "--line", "batch ready", "--start", str(channel_dir(workspace))) == 0
    )
    assert output(capsys) == {"sent": False, "via": None}


def test_autopilot_check_with_no_channels(tmp_path, capsys):
    from workspace import init_workspace

    root = tmp_path / "empty"
    init_workspace(root)

    assert run(capsys, "autopilot", "check", "--start", str(root)) == 2


def test_quota_error_under_autopilot_sets_the_brake(workspace, capsys, monkeypatch):
    from brake import brake_status

    from providers import ProviderError

    def spent(channel_md):
        raise ProviderError("YouTube Data API quota spent for today")

    monkeypatch.setenv("SHOWRUNNER_AUTOPILOT", "1")
    monkeypatch.setattr(showrunner, "comments_client", spent)

    assert run(capsys, "engage", "fetch", "--start", str(channel_dir(workspace))) == 2
    assert "quota" in brake_status(workspace, "youtube-acme")["reason"]


def test_the_same_error_by_hand_sets_no_brake(workspace, capsys, monkeypatch):
    from brake import brake_status

    from providers import ProviderError

    def spent(channel_md):
        raise ProviderError("quota spent")

    monkeypatch.delenv("SHOWRUNNER_AUTOPILOT", raising=False)
    monkeypatch.setattr(showrunner, "comments_client", spent)

    run(capsys, "engage", "fetch", "--start", str(channel_dir(workspace)))
    assert brake_status(workspace, "youtube-acme") is None


def test_due_claim_runs_each_pass_once(workspace, capsys, monkeypatch):
    channel = channel_dir(workspace)
    monkeypatch.setattr(showrunner, "utc_now", lambda: datetime(2026, 11, 25, 9, tzinfo=UTC))
    publish_video(channel, "2026-11-25-v", LONG, "2026-11-25T08:10:00Z", "long")

    assert run(capsys, "engage", "due", "--exit-code", "--claim", "--start", str(workspace)) == 0
    capsys.readouterr()
    assert run(capsys, "engage", "due", "--exit-code", "--claim", "--start", str(workspace)) == 2


def test_consent_revoke(workspace, capsys):
    assert run(capsys, "consent", "revoke", "--start", str(channel_dir(workspace))) == 0
    assert output(capsys) == {"faq_replies": None}


def test_second_fetch_keeps_the_triage(workspace, capsys, monkeypatch):
    channel = channel_dir(workspace)
    monkeypatch.setattr(showrunner, "comments_client", lambda channel_md: FakeComments())
    monkeypatch.setattr(showrunner, "utc_now", lambda: datetime(2026, 11, 25, 9, tzinfo=UTC))
    run(capsys, "engage", "fetch", "--start", str(channel))
    path = Path(output(capsys)["file"])
    data = json.loads(path.read_text(encoding="utf-8"))
    data["comments"][0].update(category="question", action="reply")
    path.write_text(json.dumps(data), encoding="utf-8")

    run(capsys, "engage", "fetch", "--start", str(channel))

    assert json.loads(path.read_text(encoding="utf-8"))["comments"][0]["category"] == "question"
