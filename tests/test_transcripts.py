import json
import subprocess
from datetime import date

import pytest
from transcripts import (
    cues_from_whisperx,
    fetch_youtube_transcript,
    is_punctuated,
    parse_json3,
    parse_vtt,
    save_reference,
)

TODAY = date(2026, 11, 25)
JSON3 = {
    "events": [
        {"tStartMs": 0, "dDurationMs": 1500, "segs": [{"utf8": "So in 1969"}, {"utf8": " NASA"}]},
        {"tStartMs": 1500, "dDurationMs": 10},
        {"tStartMs": 1600, "dDurationMs": 1000, "segs": [{"utf8": "\n"}]},
        {"tStartMs": 2000, "dDurationMs": 2000, "segs": [{"utf8": "went to the moon."}]},
    ]
}
VTT = """WEBVTT

00:00:01.000 --> 00:00:02.500
Hello there.

00:01:02.000 --> 00:01:03.250
Second line
"""


def test_parse_json3():
    assert parse_json3(json.dumps(JSON3)) == [
        {"start": 0.0, "end": 1.5, "text": "So in 1969 NASA"},
        {"start": 2.0, "end": 4.0, "text": "went to the moon."},
    ]


def test_parse_json3_rejects_non_json():
    with pytest.raises(ValueError, match="json3"):
        parse_json3("<html>")


def test_parse_vtt():
    assert parse_vtt(VTT) == [
        {"start": 1.0, "end": 2.5, "text": "Hello there."},
        {"start": 62.0, "end": 63.25, "text": "Second line"},
    ]


def test_whisperx_cues():
    result = {"segments": [{"start": 0.1, "end": 1.0, "text": " Hi there. "}]}

    assert cues_from_whisperx(result) == [{"start": 0.1, "end": 1.0, "text": "Hi there."}]


def test_is_punctuated():
    assert is_punctuated([{"start": 0, "end": 1, "text": "One sentence. Two."}])
    assert not is_punctuated([{"start": 0, "end": 1, "text": " ".join(["word"] * 80)}])


def test_save_reference_fields(tmp_path):
    cues = parse_json3(json.dumps(JSON3))

    path = save_reference(
        tmp_path,
        platform="youtube",
        video_id="abc",
        source_url="https://youtu.be/abc",
        cues=cues,
        fetched_on=TODAY,
    )

    saved = json.loads(path.read_text(encoding="utf-8"))
    assert path == tmp_path / "research" / "reference-scripts" / "youtube-abc.json"
    assert saved["fetched_on"] == "2026-11-25"
    assert saved["punctuated"] is True
    assert saved["cues"] == cues


def test_fetch_uses_exact_argv_and_saves(tmp_path):
    seen = []

    def runner(argv):
        seen.append(argv)
        out_dir = argv[argv.index("-o") + 1].rsplit("/", 1)[0]
        (tmp_path / "unused").mkdir(exist_ok=True)
        with open(f"{out_dir}/abcdefghijk.en.json3", "w", encoding="utf-8") as file:
            json.dump(JSON3, file)
        return subprocess.CompletedProcess(argv, 0, "", "")

    path = fetch_youtube_transcript(
        tmp_path, "abcdefghijk", language="en", runner=runner, today=TODAY
    )

    assert seen[0][:3] == ["yt-dlp", "--skip-download", "--write-subs"]
    assert seen[0][-1] == "https://www.youtube.com/watch?v=abcdefghijk"
    assert json.loads(path.read_text(encoding="utf-8"))["source_url"].endswith("v=abcdefghijk")


def test_fetch_without_subtitles_fails(tmp_path):
    def runner(argv):
        return subprocess.CompletedProcess(argv, 0, "", "")

    with pytest.raises(LookupError, match="no en subtitles"):
        fetch_youtube_transcript(tmp_path, "abcdefghijk", language="en", runner=runner, today=TODAY)


def test_empty_subtitles_refused(tmp_path):
    with pytest.raises(ValueError, match="no text"):
        save_reference(
            tmp_path, platform="youtube", video_id="abc", source_url="u", cues=[], fetched_on=TODAY
        )


def test_read_references_skips_empty_cue_files(tmp_path):
    from transcripts import read_references

    folder = tmp_path / "research" / "reference-scripts"
    folder.mkdir(parents=True)
    (folder / "youtube-old.json").write_text(
        json.dumps({"video_id": "old", "cues": []}), encoding="utf-8"
    )

    assert read_references(tmp_path) == []


def test_parse_vtt_crlf():
    assert len(parse_vtt(VTT.replace("\n", "\r\n"))) == 2


@pytest.mark.parametrize("video_id", ["../../x", "abc&list=1", "short"])
def test_bad_video_id_refused(tmp_path, video_id):
    with pytest.raises(ValueError, match="video id"):
        fetch_youtube_transcript(
            tmp_path, video_id, language="en", runner=lambda argv: None, today=TODAY
        )


def test_import_transcript_file(tmp_path):
    from transcripts import import_transcript

    source = tmp_path / "pasted.vtt"
    source.write_text(VTT, encoding="utf-8")

    path = import_transcript(
        tmp_path, source, platform="tiktok", video_id="7300", source_url="u", today=TODAY
    )

    assert json.loads(path.read_text(encoding="utf-8"))["cues"][0]["text"] == "Hello there."
