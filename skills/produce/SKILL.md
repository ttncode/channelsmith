---
name: produce
description: Produce a showrunner video from a passing script — for faceless channels TTS, hyperframes scenes, whisperX captions, render and loudness in one command; for on-camera channels the owner's footage cut and captioned. Use for /channel make, after the script skill, or when QC sends cuts back.
---

# Produce

Every `showrunner …` line means:

```
uv run --quiet --project "${CLAUDE_PLUGIN_ROOT}" python "${CLAUDE_PLUGIN_ROOT}/scripts/showrunner.py" …
```

Run `showrunner doctor` first: a faceless channel needs `tool-ffmpeg`, `tool-ffprobe`, `tool-npx` (Node 22+ for hyperframes), `tool-whisperx` and `tool-uv` (it runs Chatterbox). Show any failed check's fix and stop.

## Faceless

1. **Composition.** Write a hyperframes project in `renders/<idea-id>/composition/`:
   - `index.html` with the root `<div id="root" data-composition-id="main" data-start="0" data-duration="<seconds>" data-width="1080" data-height="1920">` for a Short or TikTok, `1920`×`1080` for a long video.
   - One scene per beat as a timed `class="clip"` element (`data-start`, `data-duration`, `data-track-index`), animated with a GSAP timeline registered as `window.__timelines.main`.
   - `<audio id="voice" src="voice.wav" data-start="0" data-duration="<seconds>">`; the pipeline copies `voice.wav` there.
   - Captions as text elements with `data-track-kind="captions"`, inside the platform safe zone, from the spoken words and their times in `words.json` (whisperX). The script's `on-screen` column is separate on-screen text, never the captions. Visuals follow the `visual` column; never a stock clip of another creator.
   - Timing comes from the voice: run `showrunner voice <idea-id>` first, read `renders/<idea-id>/words.json`, and set every clip's `data-start` and `data-duration` from it. `make` then reuses that voice unchanged.
   - Load scripts and fonts from files inside the composition, or from a CDN URL with a pinned version and an `integrity` hash; never an unpinned remote script.
2. **Make.** `showrunner make <idea-id>` speaks any beat whose text changed (`voice.tts`; Chatterbox 0.1.7 runs in its own `uv` environment, one model load for all beats), renders with hyperframes 0.9.94, runs `hyperframes check`, normalises loudness to −14 LUFS (true peak target −2.5 dBTP, under QC's −1.5 limit; 48 kHz) and measures the result into `measure.json`, then runs QC. `steps` lists what ran; a failing step is named in the `error`.
3. Hand the render to the `qc` skill.

`voice.tts: human` means the owner records the voiceover; VoxCPM and OmniVoice have no adapter yet — say so.

## On-camera or hybrid

The owner records (touchpoint O4). Cut silences with auto-editor, then add captions, B-roll and the final cut; the measurement and QC steps are the same.

At most two rounds of cuts come back from the viewer review (design §8.5 step 4). `showrunner ideas status <id> produced` when QC passes.
