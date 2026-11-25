# Review — 20261125-build-phase-2-docs-design-md

lenses: reviewer reported, blind-hunter reported, edge-case-hunter reported, verification-gap reported, intent-alignment reported, code-review-specialist reported, security-auditor reported, test-engineer reported, performance reported

Scope — predicted 47 · actual 47

Rules: no rule routed to this change.

## Triage log

Readers: R reviewer, B blind-hunter, E edge-case-hunter, V verification-gap, I intent-alignment, C code-review-specialist, S security-auditor, T test-engineer, P performance.

| # | Readers | Location | Finding | Verdict | Grade | Route |
|---|---|---|---|---|---|---|
| 1 | V B E T C R | showrunner.run_chapters, package.chapters | a beat without voiceover shifts every later chapter title and time (`zip(strict=False)`) | confirmed (reproduced by 3) | Important · Likely | fix pass |
| 2 | E T C R | transcripts, script_features, benchmark | json3 with no text saves an empty reference; `features`/`benchmark` then fail on `cues[-1]` | confirmed (reproduced) | Important · Possible | fix pass |
| 3 | R E T | script_lint | substring matching: "What do you think happens…" (a T4 hook), "dive inside", "Welcome to the deepest…" and the hedge "Perhaps" fail lint | confirmed (reproduced) | Important · Likely | fix pass |
| 4 | R P B | produce.speak_beats, produce skill | every run re-synthesises every beat (Chatterbox samples, so the second pass drifts from the timed composition); one model load per beat | confirmed | Important · Likely | fix pass (`voice` step, beat reuse, one TTS process) |
| 5 | R B I | script skill §4 | the listen pass had no command for the preview | confirmed | Important · Likely | fix pass (`showrunner voice`, `listen` default) |
| 6 | V T | produce `ok_codes` | `check` exit 1 path never exercised; non-JSON check output crashed raw | confirmed | Important · Possible | fix pass |
| 7 | S C T R E | showrunner idea_paths/review-check, transcripts, ideas | `idea_id`, `video_id`, `target_date` used in paths unvalidated; front-matter `idea_id` vs folder could disagree | confirmed (probe `../../escape`) | Important · Possible | fix pass |
| 8 | S R | tools, produce | `npx --yes hyperframes` and `uv --with chatterbox-tts` unpinned: new releases run unreviewed | confirmed | Important · Possible | fix pass (pinned 0.9.94 / 0.1.7) |
| 9 | B E T C | measure_render.speech_gaps | an untimed whisperX word (numbers) becomes a false gap that can hard-fail QC | confirmed | Important · Likely | fix pass |
| 10 | B T C R E | speech.write_wps_measured | re-dump drops owner comments; `voice:` null crashed | confirmed (probe) | Important · Possible | fix pass (line edit) |
| 11 | B E | qc_pacing | low-confidence benchmark still raised warnings against §8.5 step 1 | confirmed | Minor · Likely | fix pass |
| 12 | V B E | qc_pacing WARNING_BANDS | four warnings can never fire; report did not say | confirmed | Minor · Likely | fix pass (`warnings_not_evaluated`) |
| 13 | V B E | measure vs benchmark wpm | two definitions | confirmed | Minor · Likely | fix pass (all words over full length, both) |
| 14 | B | write_qc_report | re-running QC wiped recorded overrides | confirmed | Important · Likely | fix pass |
| 15 | E | qc_pacing spec | long video size never checked | confirmed | Minor · Possible | fix pass (1920×1080) |
| 16 | E T C R | showrunner.quality_check | `verdicts: null` etc. crashed | confirmed | Minor · Possible | fix pass |
| 17 | B E | run_make | on-camera channel would get TTS | confirmed | Minor · Possible | fix pass (refused) |
| 18 | B | transcript fetch | ignored `providers.transcripts: manual` (decision 9 opt-out) | confirmed | Important · Possible | fix pass |
| 19 | B | transcripts | no way in for pasted/TikTok transcripts | confirmed | Minor · Likely | fix pass (`transcript import`) |
| 20 | B | yt-dlp argv | creator captions not requested | confirmed | Minor · Possible | fix pass (`--write-subs`) |
| 21 | E T | script_format | separator row assumed (first beat dropped), `Time` case, `\|` in cells | confirmed (probe) | Minor · Possible | fix pass |
| 22 | E R | script_features | mid-sentence "I" counted as an entity | confirmed | Minor · Likely | fix pass |
| 23 | B | script_lint | CJK length counted as one word; overlap regex ASCII-only | confirmed | Minor · Possible | fix pass |
| 24 | B | script_lint.find_markers | each pattern counted once per beat; "The result?" counted twice | confirmed | Minor · Possible | fix pass |
| 25 | P C R | script_lint.longest_shared_run | O(n·m) per reference, seconds per lint | confirmed (timed) | Minor · Likely | fix pass (shingles) |
| 26 | P | speech WER | full table for WER: 727 MB at 4,500 words | confirmed (timed) | Minor · Possible | fix pass (two rows for WER) |
| 27 | C R | normalise_loudness | 96 kHz output; test looser than the −1.5 dBTP gate | confirmed (ffprobe) | Minor · Likely | fix pass (`-ar 48000`, test at −1.5) |
| 28 | E | produce | no-voiceover script, relative `voice.prompt`, hung tool | confirmed | Minor · Possible | fix pass (refuse, resolve, 3600 s timeout) |
| 29 | E | review_check | dict claims file, boolean timestamps | confirmed | Minor · Unlikely | fix pass |
| 30 | E | benchmark `--marks` | non-mapping crashed | confirmed | Minor · Unlikely | fix pass |
| 31 | B | ideas | pillar and date unchecked; mapping backlog read as keys | confirmed | Minor · Possible | fix pass |
| 32 | B | features | zero-transcript formats missing from `low_confidence`; no format column | confirmed | Minor · Likely | fix pass |
| 33 | B C | skills | script skill fetched only 5× transcripts while the benchmark uses 3× | confirmed | Minor · Likely | fix pass (skill text) |
| 34 | B | produce skill | captions from the on-screen column, not whisperX words | confirmed | Minor · Likely | fix pass (skill text) |
| 35 | B | qc skill | benchmark refresh had no owner approval step | confirmed | Minor · Likely | fix pass (skill text) |
| 36 | S | composition | LLM-written HTML could load unpinned remote scripts | confirmed | Minor · Possible | fix pass (skill text) |
| 37 | V T R | tests | doctor on-camera, CLI chapters/transcript, overlap/tolerance/trailing-chapter boundaries | confirmed (mutants survived) | Important · Likely | fix pass (tests added) |
| 38 | E | produce step log | plan promised a step log | confirmed | Minor · Likely | fix pass (`steps`) |
| 39 | R | review_check.MAX_CUT_ROUNDS | defined, never used | confirmed | Minor | fix pass (removed; the limit lives in the qc skill) |
| 40 | I | §9 done-when | no real Short + long render; `make` is per idea; lint and viewer review sit in skills | true | — | declined to judge: needs the tools installed and an owner run |
| 41 | B | design.md | still names `beats.json`, research-competitors as refresh owner | true | Minor | deferred |
| 42 | B | queue | nothing puts a finished render into the weekly batch | true | — | deferred to phase 3 (`publish` and the approval queue) |
| 43 | B | on-camera / human voice | no recording path in code | true | — | deferred: §9 phase 2 is the faceless path |
| 44 | B I | silero-vad | gaps come from whisperX words, not VAD | true | Minor · Possible | ruling |
| 45 | B | benchmark | no competitor-median baseline, no source/epoch columns | true | Minor · Possible | deferred |
| 46 | B R | review_check anchors | ±0.5 s of any word passes most timestamps | true | Minor · Likely | ruling |
| 47 | T | concurrency | backlog read-modify-write, stale whisperX output | true | Minor · Unlikely | drop |
| 48 | E | edge claim | `wps_source` is `default`, not `estimated` | true, naming only | — | drop |

## Fixed

fixed #1 chapters misalign on silent beats — test_silent_beat_gets_zero_duration_and_no_shift, test_durations_must_match_beats, test_chapters_keep_silent_beats_aligned RED→GREEN, suite 414/414
fixed #2 empty references — test_empty_subtitles_refused, test_read_references_skips_empty_cue_files, test_empty_reference_gives_no_row RED→GREEN, suite 414/414
fixed #3 lint false positives — test_legitimate_lines_pass[4 cases], test_dead_closer_only_counts_in_last_beat RED→GREEN, suite 414/414
fixed #4 TTS re-synthesis and per-beat model loads — test_second_run_reuses_the_voice, test_changed_beat_is_the_only_one_spoken_again, test_tts_argv_chatterbox RED→GREEN, suite 414/414
fixed #5 no listen-pass command — test_voice_command_prepares_the_voice, test_listen_defaults_to_the_voice_transcript RED→GREEN, suite 414/414
fixed #6 check exit codes — test_check_findings_do_not_abort, test_check_without_json_names_the_step, test_check_crash_still_fails RED→GREEN, suite 414/414
fixed #7 unvalidated ids in paths — test_idea_id_with_path_parts_refused[3], test_front_matter_idea_id_must_match_folder, test_bad_video_id_refused[3], test_bad_target_date_rejected RED→GREEN, suite 414/414
fixed #8 unpinned tools — test_hyperframes_is_pinned, test_tts_argv_chatterbox RED→GREEN, suite 414/414
fixed #9 false gaps across untimed words — test_untimed_word_bridges_the_gap RED→GREEN, suite 414/414
fixed #10 wps write loses comments, null voice — test_write_wps_keeps_comments_and_null_voice, test_write_wps_replaces_existing_value RED→GREEN, suite 414/414
fixed #11 low-confidence warnings — test_low_confidence_benchmark_gives_no_warnings RED→GREEN, suite 414/414
fixed #12 silent warnings — test_unevaluated_warnings_are_listed RED→GREEN, suite 414/414
fixed #13 wpm definitions — test_words_per_minute_counts_every_word and the benchmark wpm assertion RED→GREEN, suite 414/414
fixed #14 overrides wiped — test_rewrite_keeps_recorded_overrides RED→GREEN, suite 414/414
fixed #15 long video size — test_long_video_must_be_1920_by_1080, test_check_not_run_says_so RED→GREEN, suite 414/414
fixed #16 null QC inputs — test_qc_inputs_with_nulls RED→GREEN, suite 414/414
fixed #17 make on on-camera — test_make_refuses_on_camera RED→GREEN, suite 414/414
fixed #18 manual transcripts ignored — test_manual_transcripts_setting_blocks_fetch RED→GREEN, suite 414/414
fixed #19 transcript import — test_import_transcript_file, test_transcript_import RED→GREEN, suite 414/414
fixed #20 creator captions — test_yt_dlp_asks_for_creator_and_auto_subtitles RED→GREEN, suite 414/414
fixed #21 beat-table parsing — test_table_without_separator_keeps_first_beat, test_escaped_pipe_stays_in_cell, test_front_matter_validated[2], test_parse_vtt_crlf RED→GREEN, suite 414/414
fixed #22 pronoun I — test_pronoun_i_is_not_an_entity RED→GREEN, suite 414/414
fixed #23 CJK and accents in lint — test_japanese_length_counts_characters, test_accented_words_overlap RED→GREEN, suite 414/414
fixed #24 marker counting — test_one_phrase_counts_once, test_repeated_tell_counts_each_time, test_single_reveal_bridge_is_exactly_replace RED→GREEN, suite 414/414
fixed #25 slow overlap — test_overlap_boundary_is_exactly_eight_words (shingle version), suite 414/414
fixed #26 WER memory — test_word_error_rate on the two-row version, suite 414/414
fixed #27 96 kHz and loose peak test — test_loudnorm_delivers_48_khz RED→GREEN, test_concat_and_loudnorm_real_ffmpeg now asserts ≤ −1.5 dBTP with real ffmpeg, suite 414/414
fixed #28 produce edge cases — test_script_without_voiceover_refused, test_voice_prompt_resolves_from_the_channel, test_timeout_is_tool_error RED→GREEN, suite 414/414
fixed #29 claims file shape — test_boolean_timestamp_is_not_a_time, test_claims_must_be_a_list, test_tolerance_boundary RED→GREEN, suite 414/414
fixed #30 marks shape — test_marks_must_be_a_mapping RED→GREEN, suite 414/414
fixed #31 idea backlog checks — test_bad_pillar_rejected, test_backlog_must_be_a_list RED→GREEN, suite 414/414
fixed #32 features per format — test_features_reports_formats_without_transcripts RED→GREEN, suite 414/414
fixed #37 test gaps — test_on_camera_channel_skips_render_tools, test_trailing_short_chapter_is_merged added; boundary tests above; suite 414/414
fixed #38 step log — test_pipeline_order_with_fake_runner asserts `steps`, suite 414/414

#33–#36 and #39 are skill-text or dead-constant changes on lines the fixes above touched.

## Rulings

- Ruling: #44 gaps and first/last word come from whisperX word timings, not silero-vad — whisperX already aligns every word, and untimed words now bridge gaps (#9) — cost if wrong: add a VAD pass if WER-free silences slip through.
- Ruling: #46 the viewer-review check only drops claims in silence or past the end; it cannot prove a claim, and the docstring says so — cost if wrong: anchor to keyframes only.
- Ruling: #40 the single command is per idea (`showrunner make <idea-id>`), and `/channel make` runs it for each approved idea; lint and the viewer review stay LLM-driven steps of the skills, with code checks (`lint`, `review-check`) around them — cost if wrong: fold lint into `make`.
- Ruling: hyperframes is pinned at 0.9.94 (npm registry, read 2026-11-25) and Chatterbox at 0.1.7 (the version the research pass read) — cost if wrong: bump the two constants.
- Ruling: only Chatterbox has a TTS adapter; VoxCPM and OmniVoice raise "no adapter yet" (ledger, Task 10).

## Deferred

- #41 update `docs/design.md` for: intentional gaps in `qc-inputs.yaml` (not `beats.json`), the benchmark refresh in the qc skill, captions from whisperX words.
- #42 queueing a finished render into the weekly batch: phase 3 (`publish`).
- #43 the on-camera and recorded-voice paths: after the faceless path proves out.
- #45 competitor-median baseline and source/epoch columns in the benchmark.

## Declined to judge

- #40 the §9 "done when" first half: one real Short and one real long video rendered and passing every check needs hyperframes (Node 22+), Chatterbox and whisperX installed, and an owner run. Not run here.
- Exact hyperframes, whisperX and Chatterbox JSON field names and flags: taken from their repositories at pinned commits by the research pass; not verified against installed tools.
