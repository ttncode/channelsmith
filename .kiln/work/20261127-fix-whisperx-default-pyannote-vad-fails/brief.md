# Brief — fix: whisperX transcription fails on its default voice-activity model

Follows `20261127-fix-showrunner-voice-fails-chatterbox-needs` (PR #9, merged).

## What is asked

- After PR #9, `showrunner voice` speaks every beat, then fails in whisperX: `whisperx: whisperx exit 1: Check the documentation of torch.load to learn more about types accepted by default with weights_only`. No `voice.json`, so `showrunner listen` cannot run.

## What I found

- `tools.whisperx_argv` runs whisperX with its default `--vad_method pyannote`. Under torch 2.6+ (`torch.load(weights_only=True)` by default), the pyannote VAD checkpoint is refused.
- The same audio with `--vad_method silero` added: exit 0, `voice.json` written, 77 s including a one-time 360 MB alignment-model download (whisperX 3.7.2, torch 2.8.0+cpu).
- Owner environment, not this repo: whisperX had resolved torch 2.15 / torchaudio 2.11, which removed `torchaudio.list_audio_backends`; reinstalled as `uv tool install --python 3.13 whisperx==3.7.2 --with "torch<2.9" --with "torchaudio<2.9" --index https://download.pytorch.org/whl/cpu`.
- `tests/test_tools.py::test_whisperx_argv` pins the full argv.

## Decisions taken (auto mode; overridable)

- Add `--vad_method silero` to `whisperx_argv`, rather than `TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD=1`, which would re-enable full pickle loading of a downloaded checkpoint.

## Still unknown

- None.

## Past learnings

- None: the project keeps no `.kiln/learnings/`.
