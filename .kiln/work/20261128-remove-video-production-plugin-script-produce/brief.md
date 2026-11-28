# Brief — refactor: the plugin no longer produces videos

## What is asked

- The owner restated the plugin's purpose on 2026-11-28: create and manage channels, research niches and trends, analyse and lift engagement, answer comments. "This plugin will not produce videos", with production possibly added again later.

## What I found

- Production is `skills/script`, `skills/produce`, `skills/qc`, `agents/qc-reviewer.md`, `templates/script.md` and the modules `produce.py`, `speech.py`, `tts_chatterbox.py`, `measure_render.py`, `qc_pacing.py`, `review_check.py`, `script_lint.py`, `script_format.py`.
- Three kept flows lean on it:
  - `publish.check_gates` needs a passing `script.check.json` and QC before a video is queued.
  - `analyze` reads a video's format from `script.md` and its length from `measure.json`; drop-offs are joined to script beats and speech gaps.
  - `package.chapters` builds chapter lines from script beats.
- `doctor` checks ffmpeg, npx, whisperx and uv for faceless channels; `channel_profile` validates `voice.tts`, `voice.wps_measured` and `providers.local_measure`; `ideas` has the statuses `scripted` and `produced`.
- `transcripts.py`, `script_features.py` and `benchmark.py` measure other channels' best videos. That is research into viral content, so they stay.

## Decisions taken (auto mode; overridable)

- Delete the production code rather than hide it. The last commit that holds it is `abf4d6a`; the design names it so production can be restored.
- The owner supplies the finished video as `videos/<idea-id>/video.mp4` (was `renders/<idea-id>/final.mp4`). `publish queue` needs that file and `package.yaml`, nothing else; the owner's approval stays the gate.
- `publish queue` stores the video's length (ffprobe) in the item and the publish record. `analyze` takes format and length from the record. Drop-offs keep their timestamps and lose the beat and speech-gap join.
- Idea statuses become `proposed`, `approved`, `ready`, `dropped`; `ready` means the owner's video is in place.
- Profile fields `voice.tts`, `voice.wps_measured` and `providers.local_measure` are no longer read. An old `channel.md` that still carries them loads.
- The rename of the plugin is a separate work.

## Still unknown

- None.

## Past learnings

- None: the project keeps no `.kiln/learnings/`.
