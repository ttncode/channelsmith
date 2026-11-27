import json
import shutil
import subprocess
from pathlib import Path

import pytest
from measure_render import measure_loudness
from produce import concat_audio, normalise_loudness, produce_faceless, tts_argv
from qc_pacing import MAX_TRUE_PEAK_DBTP
from tools import ToolError

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")
PROFILE = {"language": "en", "voice": {"tts": "chatterbox"}}


def write_script(channel_dir):
    script = channel_dir / "scripts" / "2026-12-01-trees" / "script.md"
    script.parent.mkdir(parents=True)
    script.write_text(
        "---\nidea_id: 2026-12-01-trees\nformat: short\ntitle: Trees\n---\n"
        "| time | voiceover | on-screen | visual |\n|---|---|---|---|\n"
        "| 0:00 | Trees talk. | Roots | forest |\n| 0:02 | Fungi carry it. | Fungi | macro |\n",
        encoding="utf-8",
    )
    composition = channel_dir / "renders" / "2026-12-01-trees" / "composition" / "index.html"
    composition.parent.mkdir(parents=True)
    composition.write_text("<div id='root'></div>", encoding="utf-8")
    return script


FAKE_WORDS = [
    {"word": "Trees", "start": 0.1, "end": 0.4},
    {"word": "talk.", "start": 0.4, "end": 0.8},
    {"word": "Fungi", "start": 1.0, "end": 1.4},
    {"word": "carry", "start": 1.4, "end": 1.7},
    {"word": "it.", "start": 1.7, "end": 2.0},
]


class FakeTools:
    """Plays every external tool: writes the file each step should leave behind."""

    def __init__(
        self, fail_step=None, check_code=0, check_stdout=None, silence_stderr="", words=None
    ):
        self.calls = []
        self.silence_stderr = silence_stderr
        self.words = words or FAKE_WORDS
        self.fail_step = fail_step
        self.check_code = check_code
        self.check_stdout = check_stdout

    def __call__(self, argv):
        self.calls.append(argv)
        name = self.step_name(argv)
        if name == self.fail_step:
            return subprocess.CompletedProcess(argv, 1, "", f"{name} broke")
        stdout, stderr = "", ""
        if name == "tts":
            for job in json.loads(Path(argv[argv.index("--jobs") + 1]).read_text(encoding="utf-8")):
                Path(job["out"]).write_bytes(b"wav")
        elif name in {"concat", "loudnorm", "render"}:
            Path(argv[-1]).write_bytes(b"media")
        elif name == "whisperx":
            out = Path(argv[argv.index("--output_dir") + 1]) / (Path(argv[1]).stem + ".json")
            out.write_text(
                json.dumps(
                    {
                        "segments": [],
                        "word_segments": self.words,
                    }
                ),
                encoding="utf-8",
            )
        elif name == "check":
            default = json.dumps({"ok": True, "lint": {"errorCount": 0}})
            stdout = self.check_stdout if self.check_stdout is not None else default
            return subprocess.CompletedProcess(argv, self.check_code, stdout, "")
        elif name == "events":
            stdout = json.dumps({"ok": True, "events": [], "holds": {"longest_s": 0.5}})
        elif name == "probe":
            stdout = json.dumps(
                {
                    "format": {"duration": "2.5"},
                    "streams": [{"codec_type": "video", "width": 1080, "height": 1920}],
                }
            )
        elif name == "silence":
            stderr = self.silence_stderr
        elif name == "loudness":
            stderr = "Summary:\n    I:   -14.1 LUFS\n    Peak:   -2.0 dBFS\n"
        return subprocess.CompletedProcess(argv, 0, stdout, stderr)

    @staticmethod
    def step_name(argv):
        if "--jobs" in argv:
            return "tts"
        if argv[0] == "whisperx":
            return "whisperx"
        if argv[0] == "ffprobe":
            return "probe"
        if any(part.startswith("hyperframes") for part in argv):
            return {"render": "render", "check": "check", "measure": "events"}[argv[3]]
        if "concat" in argv:
            return "concat"
        if "-af" in argv and argv[argv.index("-af") + 1].startswith("loudnorm"):
            return "loudnorm"
        if "-af" in argv and argv[argv.index("-af") + 1].startswith("silencedetect"):
            return "silence"
        return "loudness"


def test_tts_argv_chatterbox(tmp_path):
    argv = tts_argv("chatterbox", tmp_path / "jobs.json", voice_prompt=None, device="cpu")

    assert argv[:5] == ["uv", "run", "--quiet", "--with", "chatterbox-tts==0.1.7"]
    assert argv[-4:] == ["--jobs", str(tmp_path / "jobs.json"), "--device", "cpu"]


def test_tts_argv_pins_setuptools_for_perth(tmp_path):
    argv = tts_argv("chatterbox", tmp_path / "jobs.json", voice_prompt=None, device="cpu")

    assert argv[argv.index("setuptools<81") - 1] == "--with"


def test_human_voice_refused(tmp_path):
    with pytest.raises(ValueError, match="record"):
        tts_argv("human", tmp_path / "jobs.json", voice_prompt=None, device="cpu")


def test_pipeline_order_with_fake_runner(tmp_path):
    tools = FakeTools()

    result = produce_faceless(write_script(tmp_path), profile=PROFILE, runner=tools)

    order = [FakeTools.step_name(argv) for argv in tools.calls]
    assert order == [
        "tts",
        "concat",
        "whisperx",
        "render",
        "check",
        "loudnorm",
        "events",
        "probe",
        "loudness",
        "silence",
    ]
    assert result["steps"] == order
    render_dir = tmp_path / "renders" / "2026-12-01-trees"
    measure = json.loads((render_dir / "measure.json").read_text(encoding="utf-8"))
    assert measure["first_word_s"] == 0.1
    assert measure["wer"] == 0.0
    assert (render_dir / "composition" / "voice.wav").is_file()
    assert result["final"] == str(render_dir / "final.mp4")


def test_missing_composition_refused(tmp_path):
    script = write_script(tmp_path)
    (tmp_path / "renders" / "2026-12-01-trees" / "composition" / "index.html").unlink()

    with pytest.raises(ValueError, match="composition"):
        produce_faceless(script, profile=PROFILE, runner=FakeTools())


def test_failing_step_names_step(tmp_path):
    with pytest.raises(ToolError, match="render"):
        produce_faceless(
            write_script(tmp_path), profile=PROFILE, runner=FakeTools(fail_step="render")
        )


@needs_ffmpeg
def test_concat_and_loudnorm_real_ffmpeg(tmp_path):
    parts = []
    for number, frequency in enumerate((330, 440)):
        part = tmp_path / f"part-{number}.wav"
        subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-y",
                "-f",
                "lavfi",
                "-i",
                f"sine=frequency={frequency}:duration=2",
                str(part),
            ],
            check=True,
            capture_output=True,
        )
        parts.append(part)

    concat_audio(parts, tmp_path / "voice.wav")
    normalise_loudness(tmp_path / "voice.wav", tmp_path / "final.wav")

    loudness = measure_loudness(tmp_path / "final.wav")
    assert -15.0 <= loudness["integrated_lufs"] <= -13.0
    assert loudness["true_peak_dbtp"] <= -1.5


def test_concat_line_escapes_quotes(tmp_path):
    from produce import concat_line

    assert concat_line(tmp_path / "it's.wav").endswith("it'\\''s.wav'\n")


def test_second_run_reuses_the_voice(tmp_path):
    script = write_script(tmp_path)
    produce_faceless(script, profile=PROFILE, runner=FakeTools())
    again = FakeTools()

    produce_faceless(script, profile=PROFILE, runner=again)

    assert [FakeTools.step_name(argv) for argv in again.calls][:2] == ["render", "check"]


def test_changed_beat_is_the_only_one_spoken_again(tmp_path):
    script = write_script(tmp_path)
    produce_faceless(script, profile=PROFILE, runner=FakeTools())
    text = script.read_text(encoding="utf-8").replace("Fungi carry it.", "Fungi relay it.")
    script.write_text(text, encoding="utf-8")
    again = FakeTools()

    produce_faceless(script, profile=PROFILE, runner=again)

    tts = next(argv for argv in again.calls if FakeTools.step_name(argv) == "tts")
    jobs = json.loads(Path(tts[tts.index("--jobs") + 1]).read_text(encoding="utf-8"))
    assert [Path(job["out"]).name for job in jobs] == ["beat-2.wav"]


def test_check_findings_do_not_abort(tmp_path):
    findings = json.dumps({"ok": False, "lint": {"errorCount": 2}})
    tools = FakeTools(check_code=1, check_stdout=findings)

    result = produce_faceless(write_script(tmp_path), profile=PROFILE, runner=tools)

    assert result["measure"]["check_errors"] == 2


def test_check_without_json_names_the_step(tmp_path):
    with pytest.raises(ToolError, match="check: no JSON report"):
        produce_faceless(
            write_script(tmp_path), profile=PROFILE, runner=FakeTools(check_stdout="boom")
        )


def test_check_crash_still_fails(tmp_path):
    with pytest.raises(ToolError, match="check"):
        produce_faceless(write_script(tmp_path), profile=PROFILE, runner=FakeTools(check_code=2))


def test_script_without_voiceover_refused(tmp_path):
    script = write_script(tmp_path)
    text = (
        script.read_text(encoding="utf-8").replace("Trees talk.", "").replace("Fungi carry it.", "")
    )
    script.write_text(text, encoding="utf-8")

    with pytest.raises(ValueError, match="no voiceover"):
        produce_faceless(script, profile=PROFILE, runner=FakeTools())


def test_voice_prompt_resolves_from_the_channel(tmp_path):
    tools = FakeTools()
    profile = {**PROFILE, "voice": {"tts": "chatterbox", "prompt": "voice/sample.wav"}}

    produce_faceless(write_script(tmp_path), profile=profile, runner=tools)

    tts = next(argv for argv in tools.calls if FakeTools.step_name(argv) == "tts")
    assert tts[tts.index("--voice-prompt") + 1] == str(tmp_path / "voice" / "sample.wav")


def test_loudnorm_delivers_48_khz(tmp_path):
    tools = FakeTools()

    produce_faceless(write_script(tmp_path), profile=PROFILE, runner=tools)

    loudnorm = next(argv for argv in tools.calls if FakeTools.step_name(argv) == "loudnorm")
    assert loudnorm[loudnorm.index("-ar") + 1] == "48000"


def test_loudnorm_true_peak_leaves_aac_margin(tmp_path):
    tools = FakeTools()

    produce_faceless(write_script(tmp_path), profile=PROFILE, runner=tools)

    loudnorm = next(argv for argv in tools.calls if FakeTools.step_name(argv) == "loudnorm")
    options = dict(
        part.split("=")
        for part in loudnorm[loudnorm.index("-af") + 1].removeprefix("loudnorm=").split(":")
    )
    assert float(options["TP"]) <= MAX_TRUE_PEAK_DBTP - 1.0


def test_measured_silence_confirms_the_pipeline_gaps(tmp_path):
    words = [
        *FAKE_WORDS[:2],
        *({**word, "start": word["start"] + 1, "end": word["end"] + 1} for word in FAKE_WORDS[2:]),
    ]
    silence = "silence_start: 1.2\nsilence_end: 1.6 | silence_duration: 0.4\n"
    tools = FakeTools(silence_stderr=silence, words=words)

    produce_faceless(write_script(tmp_path), profile=PROFILE, runner=tools)

    render_dir = tmp_path / "renders" / "2026-12-01-trees"
    measure = json.loads((render_dir / "measure.json").read_text(encoding="utf-8"))
    assert measure["gaps"] == [{"start": 0.8, "end": 2.0, "seconds": 0.4}]
