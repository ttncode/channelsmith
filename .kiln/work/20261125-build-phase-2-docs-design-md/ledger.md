# Ledger — 20261125-build-phase-2-docs-design-md

Baseline: verify full green (219 tests).
Pre-flight: Tasks 3–10 consume Task 2 `cues`/`tools.run_tool`, Task 4 `parse_script`, Task 5 `whisperx_words`/`word_error_rate`, Task 7 `measure_render`; names match Produces.
Tool interfaces from a research pass over the tools' repos (hyperframes ed2a55c, chatterbox ab55923, whisperX 8d8e43b, silero-vad bfa5f8c, tiktok-skills ba2f700, yt-dlp da452a5).
Task 1: complete (verify full --task 1/12 green).
Task 2: complete (verify full --task 2/12 green).
Task 3: complete (verify full --task 3/12 green; first run: two test expectations used cue-start instead of mid-slot token times, fixed in the test). Ruling: "you per 100 words" counts the you-family (you, your, you're, yours, yourself, you'll, you've, you'd) — cost if wrong: narrow the set.
Task 4: Ruling: overlap reports the longest shared run per reference, not every 8-word shingle — one clear phrase to rewrite — cost if wrong: list shingles.
Task 4: Ruling: greeting check looks at beat 1 only (the hook precedes any payoff) — cost if wrong: extend to beats before a marked payoff.
Task 4: complete (verify full --task 4/12 green; two test inputs corrected before GREEN: 3-marker line had 2, overlap phrase is the full run).
Task 5: complete (verify full --task 5/12 green).
Task 6: complete (verify full --task 6/12 green).
Task 7: complete (verify full --task 7/12 green; real ffmpeg loudness test ran). Ruling: run_tool gained `output="stderr"` for ffmpeg meters — cost if wrong: none.
Task 8: complete (verify full --task 8/12 green). Ruling: transcript-only benchmark has no visual-events/static/caption/music bands, so those warnings appear only once a benchmark carries them (local-measure mode) — cost if wrong: none, the checks are wired.
Task 9: complete (verify full --task 9/12 green).
Task 10: Ruling: only chatterbox has a TTS adapter; voxcpm/omnivoice raise "no adapter yet" — their APIs were not researched — cost if wrong: multilingual channels need an adapter.
Task 10: Ruling: run_tool gained ok_codes so `hyperframes check` findings (exit 1) still yield the JSON report — cost if wrong: none.
Task 10: complete (verify full --task 10/12 green; real ffmpeg concat + loudnorm landed within -15..-13 LUFS).
Task 11: Ruling: no separate `measure` subcommand — produce writes measure.json and `qc` re-runs on it — cost if wrong: add one.
Task 11: Ruling: QC inputs only a person or LLM can give live in renders/<id>/qc-inputs.yaml (verdicts, intentional_gaps, loops, creator_rewards, payoff_s); keyframe times in keyframes.json — cost if wrong: file names.
Task 11: complete (verify full --task 11/12 green).
Task 12: complete (verify full --task 12/12 green; first run failed test_command_routes_plan_and_make on the route wording, fixed in commands/channel.md).
Review: 9 readers reported; fix pass fixed #1–#39 (review.md); suite 414/414, verify full green.
