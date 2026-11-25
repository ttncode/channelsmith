# Brief — phase 2

Follows `20261125-build-phase-1-remainder-docs-design` (PR #3, merged).

## What is asked

- Owner's words: "Build this plugin fully. Open new kiln works for each phase and just continue new phase when done." This work is phase 2.
- §9 phase 2 scope: `ideate-plan`, `script` with reference scripts, `script_features.py` and `script_lint.py`, the TTS listen pass, `produce` (faceless path), the benchmark, `measure_render.py`, `qc_pacing.py`, the viewer review, `package`.
- §9 done when: "One Short and one long video are rendered from a single command. Both pass the lint, the hard QC checks and the viewer review, and `script_lint.py` and `qc_pacing.py` pass tests against fixtures."
- Source sections: §8.4 (script), §8.5 (produce, QC, package), §4 reuse map rows for hyperframes, chatterbox, VoxCPM/OmniVoice, whisperX, ffmpeg, yt-dlp, youtube-transcript-api, tt-hook-scripter, tt-humanizer, textstat, humanizer, silero-vad, PySceneDetect.

## What I found

- Phase 1 gives: snapshot store, outliers with `level` (≥5× is `study`), the queue, doctor, one JSON CLI called through `uv run --project`, retention over `research/snapshots`, `research/transcripts`, `comments/raw`.
- On this machine: `ffmpeg`, `yt-dlp`, `node`/`npx` exist; hyperframes, chatterbox, whisperX, silero-vad, textstat are not installed. No GPU checked.
- §8.4 step 2 saves transcripts as `research/reference-scripts/<platform>-<id>.json`; retention must cover that path (§7: transcripts deleted after 30 days).

## Decisions taken (auto mode; overridable)

- Every number QC uses is computed in Python from files the tools write (whisperX JSON, ffmpeg `ebur128` output, ffprobe, hyperframes JSON). Each external tool is called through one adapter function whose command is built and tested without the tool; tests that need the real tool run only when it is installed.
- The rendering half of "done when" (a real Short and long video from one command) needs hyperframes, a TTS engine and whisperX installed. This work delivers the single command and proves every step with fixtures and with ffmpeg, which is installed; the full render is an owner run, reported as not run.
- tt-humanizer's regex lists are vendored at a pinned commit with its licence, as §4 says, if a research pass can read them; otherwise a small house list ships, marked as heuristics.
- Script format: `scripts/<idea-id>/script.md` with front matter (`idea_id`, `format`, `title`) and one Markdown beat table `| time | voiceover | on-screen | visual |`.
- Sentence word cap: channel field `script.max_sentence_words`, default 25 (house default).
- Reading grade: a Flesch–Kincaid estimate computed in-house (advisory only, §4 says never a gate), so textstat is not a dependency.
- QC checks only a person or the LLM can judge (caption safe zone, originality against the last 10 uploads, policy) come in as recorded verdicts; a missing verdict is a hard fail, never a silent pass.
- The TikTok post package (6.2) belongs to phase 3 ("TikTok inbox and package modes"); phase 2 `package` does the YouTube title, description, tags, chapters (computed from beats) and thumbnail brief, and the TikTok caption text.

## Still unknown

- Exact hyperframes CLI and JSON field names, chatterbox and whisperX invocations: a research agent is reading their docs; adapters follow what it reports.

## Past learnings

- None: the project keeps no `.kiln/learnings/`.
