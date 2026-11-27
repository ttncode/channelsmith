"""The faceless production pipeline behind `showrunner make` (design §8.5 step 2).

Voice: TTS for every beat whose text or voice settings changed (one model load), one voice
track, whisperX words. Video: hyperframes render and check, loudness to −14 LUFS at 48 kHz,
measurement. The `produce` skill writes the hyperframes composition (scenes, captions) into
`renders/<idea-id>/composition/` before the video half runs; code never invents visuals.
"""

import json
import shutil
from pathlib import Path

from measure_render import measure_loudness, measure_render, measure_silences
from script_format import parse_script
from speech import whisperx_words
from tools import (
    Runner,
    ToolError,
    ffmpeg_argv,
    ffprobe_json,
    hyperframes_argv,
    run_tool,
    whisperx_argv,
)

TTS_SCRIPT = Path(__file__).resolve().parent / "tts_chatterbox.py"
CHATTERBOX = "chatterbox-tts==0.1.7"
# Perth, chatterbox's watermarker, imports pkg_resources; without it the watermarker is None.
PERTH_PKG_RESOURCES = "setuptools<81"
# The AAC encode after loudnorm adds about 0.5 dB of true peak; QC's limit is -1.5 dBTP.
LOUDNORM = "loudnorm=I=-14:TP=-2.5:LRA=11"
DELIVERY_SAMPLE_RATE = "48000"
CHECK_EXIT_WITH_FINDINGS = 1


def tts_argv(engine: str, jobs_file: Path, *, voice_prompt: Path | None, device: str) -> list[str]:
    """The command that speaks every job in `jobs_file`. Raises ValueError for an engine without one."""
    if engine == "human":
        raise ValueError("voice.tts is human: record the voiceover; make covers the TTS voice only")
    if engine != "chatterbox":
        raise ValueError(
            f"no adapter for voice.tts {engine!r} yet; use chatterbox or record the voice"
        )

    argv = [
        "uv",
        "run",
        "--quiet",
        "--with",
        CHATTERBOX,
        "--with",
        "torchaudio",
        "--with",
        PERTH_PKG_RESOURCES,
        "python",
        str(TTS_SCRIPT),
    ]
    if voice_prompt:
        argv += ["--voice-prompt", str(voice_prompt)]
    return [*argv, "--jobs", str(jobs_file), "--device", device]


def concat_audio(parts: list[Path], out: Path, runner: Runner | None = None) -> None:
    listing = out.with_suffix(".txt")
    listing.write_text("".join(concat_line(part) for part in parts), encoding="utf-8")
    argv = ffmpeg_argv(
        "-f", "concat", "-safe", "0", "-i", str(listing), "-c:a", "pcm_s16le", str(out)
    )
    run_tool(argv, step="concat", runner=runner)


def concat_line(part: Path) -> str:
    """One concat-demuxer line; a quote inside the quoted path is written as '\\''."""
    quoted = str(part.resolve()).replace("'", "'\\''")
    return f"file '{quoted}'\n"


def normalise_loudness(source: Path, out: Path, runner: Runner | None = None) -> None:
    """Loudness to −14 LUFS, true peak target −2.5 dBTP, 48 kHz; video is copied untouched."""
    video = ["-c:v", "copy"] if source.suffix == ".mp4" else []
    argv = ffmpeg_argv(
        "-i", str(source), "-af", LOUDNORM, "-ar", DELIVERY_SAMPLE_RATE, *video, str(out)
    )
    run_tool(argv, step="loudnorm", runner=runner)


def prepare_voice(script_path: Path, *, profile: dict, runner: Runner | None = None) -> dict:
    """Speak changed beats, join the voice and transcribe it; an unchanged voice is reused.

    Writes `renders/<idea-id>/{audio/, voice.wav, voice.json, words.json}`. Raises ValueError
    when the script has no voiceover or its `idea_id` is not its folder's name.
    """
    script = parse_script(script_path)
    if script["idea_id"] != script_path.parent.name:
        raise ValueError(f"{script_path}: idea_id {script['idea_id']!r} must match its folder")
    channel_dir = script_path.parents[2]
    render_dir = channel_dir / "renders" / script["idea_id"]
    steps: list[str] = []

    spoken = speak_beats(script, render_dir, voice_settings(profile, channel_dir), runner, steps)
    voice, words_path = render_dir / "voice.wav", render_dir / "words.json"
    if spoken or not words_path.is_file():
        concat_audio(beat_audio(script, render_dir), voice, runner)
        transcribe(voice, render_dir, profile["language"], runner)
        steps += ["concat", "whisperx"]
    words = json.loads(words_path.read_text(encoding="utf-8"))
    return {
        "script": script,
        "render_dir": render_dir,
        "voice": voice,
        "words": words,
        "steps": steps,
    }


def beat_audio(script: dict, render_dir: Path) -> list[Path]:
    return [
        render_dir / "audio" / f"beat-{beat['index']}.wav"
        for beat in script["beats"]
        if beat["voiceover"]
    ]


def speak_beats(
    script: dict, render_dir: Path, settings: dict, runner: Runner | None, steps: list[str]
) -> int:
    """TTS for the beats whose text or voice settings changed, in one run; returns how many."""
    if not beat_audio(script, render_dir):
        raise ValueError(f"{script['path']}: the script has no voiceover to speak")

    audio_dir = render_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    stamp = audio_dir / "voice-settings.json"
    same_voice = stamp.is_file() and json.loads(stamp.read_text(encoding="utf-8")) == settings
    jobs = [
        job
        for beat in script["beats"]
        if beat["voiceover"] and (job := changed_beat(beat, audio_dir, same_voice))
    ]
    if not jobs:
        return 0

    jobs_file = audio_dir / "jobs.json"
    jobs_file.write_text(json.dumps(jobs, indent=1), encoding="utf-8")
    prompt = Path(settings["prompt"]) if settings["prompt"] else None
    run_tool(
        tts_argv(settings["tts"], jobs_file, voice_prompt=prompt, device=settings["device"]),
        step="tts",
        runner=runner,
    )
    stamp.write_text(json.dumps(settings), encoding="utf-8")
    steps.append("tts")
    return len(jobs)


def changed_beat(beat: dict, audio_dir: Path, same_voice: bool) -> dict | None:
    """The TTS job for a beat, or None when its audio already speaks this text in this voice."""
    text_file = audio_dir / f"beat-{beat['index']}.txt"
    out = audio_dir / f"beat-{beat['index']}.wav"
    spoken_before = same_voice and out.is_file() and text_file.is_file()
    if spoken_before and text_file.read_text(encoding="utf-8") == beat["voiceover"]:
        return None
    text_file.write_text(beat["voiceover"], encoding="utf-8")
    return {"text_file": str(text_file), "out": str(out)}


def voice_settings(profile: dict, channel_dir: Path) -> dict:
    """Engine, device and voice prompt; a relative prompt path is read from the channel directory."""
    voice = profile.get("voice") or {}
    prompt = voice.get("prompt")
    return {
        "tts": voice.get("tts", "chatterbox"),
        "device": voice.get("device", "cpu"),
        "prompt": str(channel_dir / Path(prompt).expanduser()) if prompt else None,
    }


def transcribe(voice: Path, render_dir: Path, language: str, runner: Runner | None) -> list[dict]:
    run_tool(
        whisperx_argv(voice, language.split("-")[0], render_dir), step="whisperx", runner=runner
    )
    result = json.loads((render_dir / f"{voice.stem}.json").read_text(encoding="utf-8"))
    words = whisperx_words(result)
    write_json(render_dir / "words.json", words)
    return words


def produce_faceless(script_path: Path, *, profile: dict, runner: Runner | None = None) -> dict:
    """Voice, render, check, loudness and measurement for one script.

    Returns the paths, the measurement and `steps`, the tools that ran in order. Raises
    ValueError when the composition is missing, ToolError naming the failing step.
    """
    voice = prepare_voice(script_path, profile=profile, runner=runner)
    render_dir, steps = voice["render_dir"], voice["steps"]
    composition = render_dir / "composition"
    if not (composition / "index.html").is_file():
        raise ValueError(f"write the hyperframes composition first: {composition / 'index.html'}")
    shutil.copyfile(voice["voice"], composition / "voice.wav")

    video, final = render_dir / "video.mp4", render_dir / "final.mp4"
    render = hyperframes_argv("render", str(composition), "--output", str(video))
    run_tool(render, step="render", runner=runner)
    check = hyperframes_check(composition, runner)
    normalise_loudness(video, final, runner)
    measure = measure_final(final, voice["words"], check, voice["script"], runner)
    steps += ["render", "check", "loudnorm", "events", "probe", "loudness", "silence"]

    write_json(render_dir / "check.json", check)
    write_json(render_dir / "measure.json", measure)
    return {
        "render_dir": str(render_dir),
        "voice": str(voice["voice"]),
        "final": str(final),
        "measure": measure,
        "steps": steps,
    }


def hyperframes_check(composition: Path, runner: Runner | None) -> dict:
    """`hyperframes check --json`; exit 1 still carries the findings report."""
    output = run_tool(
        hyperframes_argv("check", str(composition), "--json"),
        step="check",
        runner=runner,
        ok_codes=(0, CHECK_EXIT_WITH_FINDINGS),
    )
    try:
        return json.loads(output)
    except ValueError:
        raise ToolError("check: no JSON report from hyperframes check") from None


def measure_final(
    final: Path, words: list[dict], check: dict, script: dict, runner: Runner | None
) -> dict:
    events_argv = hyperframes_argv("measure", "events", str(final))
    events = json.loads(run_tool(events_argv, step="events", runner=runner))
    probe = ffprobe_json(final, runner)
    loudness = measure_loudness(final, runner)
    duration = float(probe["format"]["duration"])
    return measure_render(
        probe=probe,
        words=words,
        loudness=loudness,
        check=check,
        events=events,
        script=script,
        captions=None,
        silences=measure_silences(final, duration, runner),
    )


def write_json(path: Path, value) -> None:
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding="utf-8")
