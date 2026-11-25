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


def test_queue_add_list_decide(workspace, capsys, tmp_path):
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

    assert run(capsys, "queue", "decide", path, "approve", "--choice", "2") == 0
    assert output(capsys)["choice"] == 2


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
