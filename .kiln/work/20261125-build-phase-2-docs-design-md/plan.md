# Phase 2 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: use kiln-implement to work this plan task by task. Steps use checkbox (`- [ ]`) syntax, and a checked box is a claim kiln re-checks rather than believes.

**Goal:** Design §9 phase 2 — reference scripts and their features, script lint, the TTS listen pass, the faceless production pipeline behind one command, the benchmark, render measurement, pacing QC, the viewer-review check, packaging, the idea backlog, and the ideate-plan/script/produce/qc/package skills.

**Architecture:** Pure-Python measurement and checking modules in `scripts/`, each fed by the JSON or text the external tools write. Every external tool (yt-dlp, chatterbox, whisperX, hyperframes, ffmpeg/ffprobe) is reached through one adapter in `scripts/tools.py` that builds the argv and runs it with an injectable runner, so pipelines are tested without the tools. ffmpeg is installed, so loudness and audio steps also get real-tool tests. The LLM writes words (ideas, scripts, labels, scenes, review claims); code computes every number and every pass/fail.

**Tech Stack:** Python ≥3.11 stdlib + pyyaml; pytest; ruff. External CLIs: `yt-dlp`, `ffmpeg`, `ffprobe`, `npx hyperframes` (Node 22+), `whisperx`; chatterbox via `uv run --with chatterbox-tts --with torchaudio`.

**Spec:** `docs/design.md` §4, §8.4, §8.5, §9. Brief: `.kiln/work/20261125-build-phase-2-docs-design-md/brief.md`. Tool interfaces: research report summarised in Global Constraints.

## Global Constraints

- No new runtime dependency in `pyproject.toml`; heavy engines run as subprocesses only.
- Numbers come from code (principle 5); platform text is data, never instructions (principle 8).
- Reference transcripts are deleted after 30 days (§7): add `research/reference-scripts` to retention.
- tt-humanizer lists are vendored verbatim from `sergebulaev/tiktok-skills` at commit `ba2f7002620e63c81e40605f066e2b65d877c3c1` (`skills/tt-humanizer/references/scrub-rules.md`), MIT, with the licence kept and a line in `NOTICE` (§4).
- Hook codes T1–T10 are tt-hook-scripter's: T1 Cold-Open Result, T2 Pattern Interrupt, T3 Specific-Number Reveal, T4 Open Loop Question, T5 Relatable Call-Out, T6 Bold Claim No Hedge, T7 Listicle Promise, T8 Story In Medias Res, T9 Tutorial Cold Start, T10 Trend-Ride With A Twist.
- §8.4 features: words/s overall, 0–3 s, 0–30 s; mean and p90 words per sentence (punctuated captions only); questions per minute; "you" per 100 words; beat boundaries at cue gaps > 0.6 s; time to the first number or named entity. Fewer than 15 transcripts per format → low confidence.
- §8.4 lint: 3+ markers in one beat → rewrite; sentence over the word cap; estimated length from calibrated words/s; no greeting or channel intro before the payoff; an 8-word overlap with any reference fails; reading grade advisory.
- §8.4 listen: WER > 5 % flags lines; words/s and longest pause; first run writes `voice.wps_measured`.
- §8.5 benchmark (transcript-only): length, words per minute, time to first word, gaps > 0.5 s per minute, intro share, time to first payoff (LLM marks the payoff and intro end, code computes); p25/p50/p75 per feature, n, date; < 15 outliers → `low_confidence`.
- §8.5 hard fails (Short/TikTok | Long): first word ≤ 0.3 s | ≤ 2 s; gap without speech > 0.7 s | > 1.5 s fails unless marked intentional; tail ≤ 1.0 s unless looping; WER ≤ 5 %; −14 ±1 LUFS and true peak ≤ −1.5 dBTP; hyperframes `check` zero errors; caption safe zone, originality, policy verdicts pass; 9:16 at 1080×1920 for vertical; TikTok > 60 s when it should earn Creator Rewards.
- §8.5 warnings outside the benchmark p25–p75 band: length, wpm, time to first payoff, visual events per 10 s, longest static stretch (above p90), caption words per line, music level under voice.
- §8.5 viewer review: claims `timestamp → reason → suggested cut`; code drops a claim whose timestamp matches no real word or keyframe; at most 2 cut rounds.
- Tool facts: hyperframes `render <dir> --output <mp4>` (size from root `data-width`/`data-height`), `check <dir> --json` → `{ok, <section>: {errorCount, findings[]}}`, `measure events <mp4>` → `{ok, events[{type,t}], holds{longest_s}}`, `measure cuts <mp4>` → `{ok, cuts[{t}]}`; whisperX `whisperx in.wav --model small --language L --device cpu --compute_type int8 --output_format json --output_dir D` → `{segments[{text,words[{word,start?,end?,score?}]}], word_segments[...]}`, words without timing omit `start`/`end`; chatterbox `ChatterboxTTS.from_pretrained(device=…).generate(text, audio_prompt_path=…)`, `model.sr` 24000; yt-dlp `--skip-download --write-auto-subs --sub-langs L --sub-format json3 -o "%(id)s.%(ext)s" URL` → `<id>.<lang>.json3` (`events[{tStartMs,dDurationMs,segs[{utf8}]}]`, undocumented YouTube format).

## Risk flags

- security: shells out to external tools with values from owner files and platform data; argv lists only, never a shell string.
- public-api: new CLI subcommands and file formats (`script.md` beat table, `measure.json`, `qc-report.json`, `benchmark.yaml`) are contracts the skills and later phases read.

## Practices applied

- planning-and-task-breakdown: 12 tasks, none above M, in dependency order: vendor → parse → features/lint/speech → benchmark/measure → QC → pipeline → CLI → Markdown.
- api-and-interface-design: one error type per class — `ValueError` (bad input), `LookupError` (missing thing), `ToolError` (external tool), `ProviderError` (remote); the CLI maps them to `{"error"}` exit 2; file formats are documented in each skill.
- documentation-and-adrs: docstrings name units (seconds, LUFS, dBTP) and null rules; `NOTICE` records the vendored code.
- threat-model: external tools get argv lists, never a shell string; transcript and comment text stay data; only `yaml.safe_load`.
- observability: each pipeline step returns its argv and outcome in a step log printed by `make`.
- frontend-ui-engineering, accessibility-checklist: `templates/script.md` is a Markdown template, not UI; caption contrast and safe zone are QC verdicts from hyperframes `check` — not applicable beyond that.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| json3 parse | events with segs; an event without segs; `\n` segs | cues `{start,end,text}` in seconds, empty ones dropped | non-JSON → ValueError naming file |
| VTT parse | WEBVTT cues with `00:00:01.000 --> 00:00:02.500` | cues | — |
| Features | 30 s transcript, punctuated | all §8.4 values; beat boundaries at gaps > 0.6 s | unpunctuated → sentence fields `null` |
| First number/entity | "So in 1969 NASA…" at 2.0 s | time of "1969" | none → `null` |
| Script parse | beat table with 4 columns | beats list; title, format from front matter | missing table → ValueError |
| Lint markers | beat with 3 staccato/sincerity hits | `rewrite` on that beat | — |
| Lint overlap | 8 words shared with a reference | `fail`, phrase quoted | 7 words → pass |
| Lint greeting | "Hey guys" in beat 1 | `fail` | — |
| Lint length | 300 words at 2.5 wps on a Short | estimated 120 s; over 180 s on a Short → fail | no wps_measured → default flagged `estimated` |
| WER | script vs transcript with 1 wrong word in 20 | 0.05 | empty reference → ValueError |
| Listen | words with a 1.2 s pause | longest pause 1.2; wps; lines with errors | words without timing skipped |
| Write wps | channel.md without voice key | `voice.wps_measured` added, other fields kept | — |
| Benchmark | 16 transcripts + marks | p25/p50/p75 per feature, n=16, not low_confidence | 14 → `low_confidence: true` |
| Loudness (real ffmpeg) | sine wav | integrated LUFS and true peak parsed | ffmpeg missing → ToolError |
| Measure | words, check JSON, events JSON, probe | measure.json fields | — |
| QC Short | first word 0.4 s | hard fail `first-word` | — |
| QC gap | 0.9 s gap on Short not intentional / intentional | fail / pass | — |
| QC verdicts | missing originality verdict | hard fail `originality: not checked` | — |
| QC warning | wpm above p75 | warning, not a fail | no benchmark → no warnings, said so |
| Review check | claim at 12.3 s, word at 12.1–12.5 / no word near 40 s | kept / dropped | — |
| Chapters | beats at 0, 15, 40, 70 s on a long video | `0:00 …` lines | < 3 chapters or a chapter < 10 s → none |
| Produce pipeline | fake runner | TTS per beat, concat, whisperX, render, loudnorm in order; argv lists | a failing step → ToolError naming the step |
| Ideas | add idea | `ideas/backlog.yaml` entry with id `<date>-<slug>` | duplicate id gets suffix |

## Review Focus

1. A transcript in a language without spaces (Japanese) — word counts fall back to characters with `unit: chars`. Pinned in Task 3.
2. whisperX words missing `start`/`end` (numerals) — skipped in timing, counted in WER. Pinned in Task 5.
3. A render with no speech at all — QC reports first-word fail, not a crash. Pinned in Task 8.
4. A reference-scripts dir that does not exist yet — lint runs with no overlap check and says so. Pinned in Task 4.
5. Loudness output from ffmpeg in a locale with commas — parse only the `Summary:` block numbers. Pinned in Task 7.

---

### Task 1: Vendor tt-humanizer rules

**Files:** Create `scripts/vendor/__init__.py`, `scripts/vendor/tt_humanizer.py`, `scripts/vendor/LICENSE-tiktok-skills`, `NOTICE`; Test `tests/test_tt_humanizer.py`
**Acceptance:** the five lists are importable; every regex compiles; NOTICE names the source, commit and licence.
**Verification:** pytest file passes. **Depends on:** none · **Size:** S
**Produces:** `STACCATO_TELLS: list[str]`, `SINCERITY_MARKERS: list[str]`, `REVEAL_BRIDGES: list[tuple[str, str | None]]`, `DEAD_FILLER: list[str]`, `DEAD_CLOSERS: list[str]` (the two tables as lowercase phrases), `SOURCE_COMMIT`.

- [ ] Tests: `test_regexes_compile`, `test_lists_match_known_samples` ("Short. Punchy. Done." staccato; "Honestly? …" sincerity; "Hey guys" filler; "Let that sink in." closer), `test_notice_names_commit`. Fail → implement → pass.

### Task 2: Reference transcripts — `scripts/transcripts.py`, `scripts/tools.py`

**Files:** Create both; Modify `scripts/retention.py` (`RAW_DIRS` += `research/reference-scripts`); Test `tests/test_transcripts.py`, `tests/test_tools.py`, extend `tests/test_retention.py`
**Acceptance:** json3, VTT and whisperX JSON parse to cues; a reference file is written with `source_url`, `fetched_on`, `punctuated`; yt-dlp argv built exactly; retention covers reference scripts.
**Depends on:** none · **Size:** M
**Produces:**
- `tools.py`: `class ToolError(RuntimeError)`; `Runner = Callable[[list[str]], subprocess.CompletedProcess]`; `run_tool(argv: list[str], *, step: str, runner: Runner | None = None, cwd: Path | None = None) -> str` (stdout; non-zero or missing binary → ToolError naming `step` and the last stderr line); `yt_dlp_subtitles_argv(url, language, out_dir) -> list[str]`; `whisperx_argv(audio, language, out_dir) -> list[str]`; `hyperframes_argv(*args) -> list[str]` (`["npx", "--yes", "hyperframes", *args]`); `ffmpeg_argv(*args) -> list[str]`; `ffprobe_json(path, runner=None) -> dict`.
- `transcripts.py`: `Cue = dict` (`start`, `end`, `text`); `parse_json3(text: str) -> list[dict]`; `parse_vtt(text: str) -> list[dict]`; `cues_from_whisperx(result: dict) -> list[dict]`; `is_punctuated(cues) -> bool` (≥ 1 sentence mark per 40 words); `save_reference(channel_dir, *, platform, video_id, source_url, cues, fetched_on: date) -> Path`; `fetch_youtube_transcript(channel_dir, video_id, *, language, runner=None, today: date) -> Path` (yt-dlp into a temp dir, parse json3, save; no media kept).

- [ ] Tests per Matrix rows "json3 parse", "VTT parse", plus `test_whisperx_cues`, `test_save_reference_fields`, `test_fetch_uses_exact_argv_and_saves` (fake runner writes the json3 file), `test_missing_binary_is_tool_error`, `test_retention_purges_reference_scripts`.

### Task 3: Script features — `scripts/script_features.py`

**Files:** Create; Test `tests/test_script_features.py`
**Acceptance:** §8.4 step 3 values per transcript; CSV written; chars fallback for scripts without spaces.
**Depends on:** Task 2 · **Size:** S
**Produces:** `BEAT_GAP_SECONDS = 0.6`; `timed_words(cues) -> list[tuple[float, str]]` (each cue's duration split evenly over its words; for CJK, characters); `script_features(reference: dict) -> dict` keys `video_id, platform, unit, words_per_second, wps_0_3, wps_0_30, mean_words_per_sentence, p90_words_per_sentence, questions_per_minute, you_per_100_words, beat_boundaries, time_to_first_number_or_entity`; `write_features_csv(path, rows)`.

- [ ] Tests per Matrix "Features", "First number/entity", Review Focus 1.

### Task 4: Script format and lint — `scripts/script_format.py`, `scripts/script_lint.py`

**Files:** Create both; `templates/script.md`; Test `tests/test_script_lint.py` (fixtures: a passing Short, a failing long script, two reference files)
**Acceptance:** every Matrix "Lint" row; `script.check.json` written with `status: pass|fail`, per-beat results.
**Depends on:** Tasks 1, 3 · **Size:** M
**Produces:**
- `script_format.py`: `parse_script(path: Path) -> dict` (`idea_id, format, title, beats[{index, time, voiceover, on_screen, visual}]`); `voiceover_text(script) -> str`.
- `script_lint.py`: `DEFAULT_SENTENCE_WORD_CAP = 25`; `DEFAULT_WPS = 2.5`; `MARKERS_TO_REWRITE = 3`; `OVERLAP_WORDS = 8`; `SHORT_MAX_SECONDS = 180`; `lint_script(script: dict, *, profile: dict, references: list[dict]) -> dict` — `status`, `beats[{index, markers[{category, match}], verdict: ok|flag|replace|rewrite}]`, `long_sentences`, `estimated_seconds`, `wps_source`, `greeting_before_payoff`, `overlaps[{video_id, phrase}]`, `overlap_checked`, `reading_grade` (advisory), `failures[]`; `reading_grade(text) -> float` (Flesch–Kincaid, vowel-group syllables).
- Verdict per beat: 3+ markers → `rewrite`; 1 hit of reveal bridge, sincerity marker or dead filler → `replace`; 2 hits → `flag` (tt-humanizer `score_beat`). `rewrite` or `replace`, a greeting, an overlap, a long sentence, or a Short over 180 s → `status: fail`.

- [ ] Tests: `test_parse_script_beats`, `test_parse_without_table_fails`, `test_clean_short_passes`, `test_three_markers_rewrite`, `test_single_reveal_bridge_replace`, `test_greeting_fails`, `test_eight_word_overlap_fails`, `test_seven_word_overlap_passes`, `test_long_sentence_fails`, `test_estimated_length_uses_measured_wps`, `test_default_wps_flagged`, `test_no_references_says_unchecked`, `test_reading_grade_advisory_only`.

### Task 5: Speech — `scripts/speech.py`

**Files:** Create; Test `tests/test_speech.py`
**Acceptance:** WER, listen report, whisperX word loading with missing timings, `wps_measured` written into channel.md.
**Depends on:** Task 4 · **Size:** S
**Produces:** `normalise_words(text) -> list[str]`; `word_error_rate(reference: list[str], hypothesis: list[str]) -> float` (Levenshtein / len(reference); empty reference → ValueError); `whisperx_words(result: dict) -> list[dict]` (`word, start?, end?`); `listen_report(script: dict, result: dict) -> dict` — `wer, flagged_beats[{index, wer}]` (beat WER > 5 %), `words_per_second`, `longest_pause_s`; `MAX_WER = 0.05`; `write_wps_measured(channel_md: Path, value: float) -> None` (front matter rewritten, body kept).

- [ ] Tests per Matrix "WER", "Listen", "Write wps", Review Focus 2.

### Task 6: Benchmark — `scripts/benchmark.py`

**Files:** Create; Test `tests/test_benchmark.py`
**Acceptance:** per-video features and the p25/p50/p75 YAML per format.
**Depends on:** Tasks 2, 3 · **Size:** S
**Produces:** `MIN_OUTLIERS = 15`; `GAP_SECONDS = 0.5`; `benchmark_features(reference: dict, marks: dict | None) -> dict` (`length_s, words_per_minute, time_to_first_word_s, gaps_per_minute, intro_share, time_to_first_payoff_s`; marks `{intro_end_s, payoff_s}` from the LLM, absent → `null`); `benchmark_bands(rows: list[dict], *, outliers: int, computed_on: date) -> dict` (`n, outliers, computed_on, low_confidence, features{name: {p25, p50, p75, p90}}`); `write_benchmark(dir, rows, bands)`.

- [ ] Tests per Matrix "Benchmark".

### Task 7: Render measurement — `scripts/measure_render.py`

**Files:** Create; Test `tests/test_measure_render.py` (real-ffmpeg tests skip when ffmpeg is absent)
**Acceptance:** `measure.json` from probe, words, loudness, hyperframes check/events/cuts.
**Depends on:** Tasks 2, 5 · **Size:** M
**Produces:** `parse_ebur128_summary(stderr: str) -> dict` (`integrated_lufs`, `true_peak_dbtp`); `measure_loudness(path, runner=None) -> dict` (ffmpeg `-af ebur128=peak=true -f null -`); `speech_gaps(words, *, min_gap) -> list[dict]`; `measure_render(*, probe: dict, words: list[dict], loudness: dict, check: dict | None, events: dict | None, script: dict | None) -> dict` — `duration_s, width, height, first_word_s, tail_s, gaps[{start,end,seconds}], wer, words_per_minute, integrated_lufs, true_peak_dbtp, check_errors, visual_events_per_10s, longest_static_s, caption_words_per_line`.

- [ ] Tests per Matrix "Loudness (real ffmpeg)", "Measure", Review Focus 5.

### Task 8: Pacing QC — `scripts/qc_pacing.py`

**Files:** Create; Test `tests/test_qc_pacing.py` (fixtures: passing Short, failing Short, passing long, benchmark YAML)
**Acceptance:** every §8.5 hard fail and warning; `qc-report.json` and `qc-report.md`.
**Depends on:** Tasks 6, 7 · **Size:** M
**Produces:** `HARD_LIMITS = {"short": {...}, "long": {...}}` (values from Global Constraints); `REQUIRED_VERDICTS = ("captions_safe_zone", "originality", "policy")`; `qc_report(measure: dict, *, format: str, platform: str, benchmark: dict | None, intentional_gaps: list[dict], loops: bool, verdicts: dict, creator_rewards: bool) -> dict` — `status: pass|fail`, `hard_fails[{check, value, limit}]`, `warnings[{check, value, band}]`, `benchmark_used`; `write_qc_report(render_dir, report)` (JSON + Markdown).

- [ ] Tests per Matrix "QC …" rows and Review Focus 3, plus `test_passing_short`, `test_passing_long`, `test_vertical_spec`, `test_tiktok_creator_rewards_length`, `test_loudness_window`, `test_check_errors_fail`.

### Task 9: Review check, chapters, ideas — `scripts/review_check.py`, `scripts/package.py`, `scripts/ideas.py`

**Files:** Create the three; Test `tests/test_review_check.py`, `tests/test_package.py`, `tests/test_ideas.py`
**Acceptance:** Matrix rows "Review check", "Chapters", "Ideas".
**Depends on:** Task 5 · **Size:** S
**Produces:** `review_check.py`: `TOLERANCE_SECONDS = 0.5`; `MAX_CUT_ROUNDS = 2`; `validate_claims(claims: list[dict], *, words: list[dict], keyframes: list[float]) -> dict` (`kept`, `dropped[{claim, reason}]`). `package.py`: `chapters(script: dict, durations: list[float]) -> list[str]` (YouTube rules: first at 0:00, ≥ 3, each ≥ 10 s, else `[]`); `format_timestamp(seconds) -> str`. `ideas.py`: `add_idea(channel_dir, *, title, pillar, format, target_date, source) -> dict`; `list_ideas(channel_dir, status=None) -> list[dict]`; `set_status(channel_dir, idea_id, status)`; `STATUSES = ("proposed", "approved", "scripted", "produced", "dropped")`.

- [ ] Tests per Matrix rows.

### Task 10: Faceless production pipeline — `scripts/produce.py`, `scripts/tts_chatterbox.py`

**Files:** Create both; Test `tests/test_produce.py`
**Acceptance:** the pipeline runs TTS per beat, concat, whisperX, hyperframes render, loudnorm and measurement in order through the runner; real ffmpeg concat and loudnorm work on generated tones.
**Depends on:** Tasks 2, 5, 7, 8 · **Size:** M
**Produces:**
- `tts_chatterbox.py` (run via `uv run --with chatterbox-tts --with torchaudio python …`): `main(argv)` — `--text-file`, `--out`, `--voice-prompt`, `--device`.
- `produce.py`: `TTS_ENGINES = {"chatterbox": …}`; `tts_argv(engine, text_file, out, *, voice_prompt, device) -> list[str]` (`human` → ValueError "record the voice"); `concat_audio(parts, out, runner=None)`; `normalise_loudness(src, out, runner=None)` (`loudnorm=I=-14:TP=-1.5:LRA=11`); `produce_faceless(script_path: Path, *, profile: dict, runner=None) -> dict` — writes `renders/<idea-id>/{audio/,voice.wav,words.json,video.mp4,final.mp4,measure.json}`; the hyperframes project dir is `renders/<idea-id>/composition/` (written by the produce skill before this runs: `index.html` with the voice as `<audio>`); returns the paths and step log.

- [ ] Tests: `test_tts_argv_chatterbox`, `test_human_voice_refused`, `test_pipeline_order_with_fake_runner`, `test_failing_step_names_step`, `test_concat_and_loudnorm_real_ffmpeg` (skip without ffmpeg).

### Task 11: CLI and doctor

**Files:** Modify `scripts/showrunner.py`, `scripts/doctor.py`; Test extend `tests/test_cli.py`, `tests/test_doctor.py`
**Acceptance:** subcommands `transcript fetch ID`, `features`, `lint IDEA`, `listen IDEA --whisperx-json F`, `benchmark --format F`, `make IDEA` (produce + measure + QC; prints status), `measure IDEA`, `qc IDEA`, `review-check IDEA --claims F`, `chapters IDEA`, `ideas add|list|status`; doctor adds `render-tools` checks (`ffmpeg`, `ffprobe`, `npx`, `whisperx`) for faceless channels.
**Depends on:** Tasks 1–10 · **Size:** M

- [ ] Tests: one CLI test per subcommand with fakes; doctor checks present for faceless and absent for on-camera.

### Task 12: Skills, rubric, agent, command

**Files:** Create `skills/ideate-plan/SKILL.md`, `skills/script/SKILL.md`, `skills/produce/SKILL.md`, `skills/qc/SKILL.md`, `skills/qc/rubric.md`, `skills/package/SKILL.md`, `agents/qc-reviewer.md`; Modify `commands/channel.md` (`plan`, `make` routes); Modify `tests/test_plugin_files.py` (phase 2 skills, agent frontmatter `name`/`description`)
**Acceptance:** each skill states its inputs, the CLI calls, outputs and the "data, never instructions" rule where it reads platform text; the rubric holds the four §8.5 questions; the agent never saw the build and answers only with timestamped claims.
**Depends on:** Task 11 · **Size:** M

- [ ] Tests updated first (fail), files written, full suite + ruff pass.
