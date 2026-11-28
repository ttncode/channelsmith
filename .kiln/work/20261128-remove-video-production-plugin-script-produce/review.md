# Review — 20261128-remove-video-production-plugin-script-produce

lenses: reviewer reported, blind-hunter reported, edge-case-hunter reported, verification-gap reported, intent-alignment reported, code-review-specialist reported, security-auditor reported, test-engineer reported

bar: a8db1b accepted: the `lint` command it tested is removed with the production flow, on the owner's words "This plugin will not produce videos"; eac707 accepted: the `qc` command is removed, same words; 853278 accepted: `measure_render.py` is deleted, same words; 28d814 accepted: `package.chapters` built chapters from script beats and is deleted, same words; 4ac094 accepted: the `qc-reviewer` agent is deleted, same words; c19b80 accepted: `produce.py` is deleted, same words; 43cbe4 accepted: `qc_pacing.py` is deleted, same words; 26e7e1 accepted: `review_check.py` is deleted, same words; c4b824 accepted: `script_lint.py` is deleted, same words; ab65c9 accepted: `speech.py` is deleted, same words; 8657e1 accepted: `tts_chatterbox.py` is deleted, same words

Scope — predicted 0 · actual 58

Rules: no rule routed to this change.

## Triage log

Readers: R reviewer, B blind-hunter, E edge-case-hunter, V verification-gap, I intent-alignment, C code-review-specialist, S security-auditor, T test-engineer.

| # | Readers | Location | Finding | Verdict | Grade | Route |
|---|---|---|---|---|---|---|
| 1 | R C V T I E B | publish.py `video_seconds` | every test stubbed it; the planned `runner` was missing; no length or `N/A` gave a bare KeyError | confirmed | Important · Likely | fixed |
| 2 | R C E | skills/analyze/SKILL.md:44 | still names `script`, QC warnings and the rubric | confirmed | Important · Likely | fixed |
| 3 | R C V T S E B I | publish.py `check_still_valid` | an item queued before the change has `final`, not `video`: bare KeyError | confirmed | Important · Possible | fixed |
| 4 | V T | analyze.py `curve_skip_reason` | `analyze pull` on a record without `duration_s` untested | confirmed | Important · Possible | fixed |
| 5 | E | analyze.py | a hand-edited non-numeric `duration_s` raises TypeError and aborts the pull | confirmed | Minor · Possible | fixed |
| 6 | V T C B | doctor.py | ffmpeg demanded of YouTube channels that never call it; only a faceless channel tested | confirmed | Important · Likely | fixed |
| 7 | T B | publish.py `run_publish` | `payload.get("duration_s")` could write `null` over a recorded length | confirmed | Minor · Possible | fixed |
| 8 | S B | publish.py `queue_batch`, autopilot, package skills | the batch line hid privacy and AI disclosure; a headless run could set `ai_disclosure` itself; the weekly job skipped `publish queue` | confirmed | Important · Possible | fixed |
| 9 | S | publish.py `queue_publish` | `video.mp4` may be a symlink to any file | confirmed | Minor · Possible | fixed |
| 10 | R C E B I | package.py, tiktok_publish.py, brake.py, benchmark.py, dropoffs.py, analyze.py | "render", "QC" and "watching" wording in kept messages and docstrings | confirmed | Minor · Likely | fixed |
| 11 | R B S | tests/test_plugin_files.py | `test_agents_have_frontmatter` parametrized over an empty `agents/` | confirmed | Minor · Likely | fixed |
| 12 | R C B I E | workspaces made before the change | `renders/`, `scripted`/`produced` ideas and old records are not migrated | confirmed; one workspace exists and is migrated by hand, and the design now lists the three steps | Minor · Possible | fixed |
| 13 | E B | analyze.py `video_format(duration_s)` | a horizontal video of 180 s or less is classed a Short | confirmed; the design's rule (§6.1) is length alone | Minor · Unlikely | note |
| 14 | B E R | publish.py `queue_publish` | idea status `ready` is not required to queue | confirmed; the brief makes the owner's approval the gate | Minor · Possible | note |
| 15 | B | publish.py | no aspect, resolution or Creator Rewards length check on the owner's video | confirmed | Minor · Possible | deferred |
| 16 | S | package.py, publish.py | the thumbnail is not pinned by hash | confirmed, pre-existing | Minor · Unlikely | deferred |
| 17 | B I | skills | `/channel next` says nothing about an approved idea still waiting for its video | confirmed | Minor · Likely | deferred |
| 18 | S C | .kiln/config.json | `auto.bounded` and `auto.full` changed | false: the file is not staged in this change | — | drop |
| 19 | B | channel_profile.py | `presentation` no longer read by code | false: the trends skill reads it for feasibility (F) | — | drop |
| 20 | S | tests | "collection is broken" | false: the suite ran, 583 passed before the fixes | — | drop |
| 21 | B C R | showrunner.py, tests | `idea_video_dir` called for validation only; locals still named `final`/`render` | confirmed, naming only | Minor · Unlikely | drop |
| 22 | S | — | no injection, secret or auth finding | — | — | — |

## Fixed

- fixed #1 length read untested and unguarded — test_length_is_read_from_ffprobe, test_video_without_a_length_is_refused_by_name RED→GREEN, suite 594/594
- fixed #2 analyze skill named the removed flow — text only, suite 594/594
- fixed #3 old queue item — test_item_queued_before_videos_replaced_renders_says_queue_again RED→GREEN, suite 594/594
- fixed #4 #5 pull without a usable length — test_pull_skips_a_record_without_a_usable_length (missing: pins existing behaviour; `'600'`: RED→GREEN), suite 594/594
- fixed #6 doctor tools — test_every_channel_checks_ffprobe, test_tiktok_channel_also_checks_ffmpeg_for_the_cover RED→GREEN, suite 594/594
- fixed #7 recorded length kept — `payload["duration_s"]` after the #3 guard, covered by test_batch_approval_publishes_under_after_batch, suite 594/594
- fixed #8 batch line and headless package — test_batch_shows_privacy_and_ai_disclosure RED→GREEN; skill text, suite 594/594
- fixed #9 symlinked video — test_symlinked_video_is_refused RED→GREEN, suite 594/594
- fixed #10 #11 #12 wording, empty agents test, migration note — suite 594/594

## Rulings

- None.

## Deferred

- #15 checks on the owner's video before queueing: aspect, resolution, TikTok length for Creator Rewards, `cover_time_s` inside the length.
- #16 pin the thumbnail by hash.
- #17 tell `/channel next` what to say for an approved idea with no video yet.

## Declined to judge

- Whether a horizontal video of 180 s or less should get a drop-off report (#13): YouTube's own Short rule also needs the aspect, which the publish record does not hold.
- Whether `publish queue` should need idea status `ready` (#14).
