# Review — 20261125-build-phase-3-publish

lenses: reviewer reported, blind-hunter reported, edge-case-hunter reported, verification-gap reported, intent-alignment reported, code-review-specialist reported, security-auditor reported, test-engineer reported

Scope — predicted 26 · actual 29 · 4 beyond prediction (scripts/channel_profile.py, scripts/terminal_approval.py, tests/test_channel_profile.py, tests/test_terminal_approval.py: the fix pass's terminal approval and profile validation) · 1 predicted-not-touched (pyproject.toml change reverted with the prompt hook)

Rules: no rule routed to this change.

## Triage log

Readers: R reviewer, B blind-hunter, E edge-case-hunter, V verification-gap, I intent-alignment, C code-review-specialist, S security-auditor, T test-engineer.

| # | Readers | Location | Finding | Verdict | Grade | Route |
|---|---|---|---|---|---|---|
| 1 | all 8 | hooks/approval_guard.answer_refusal, approval_queue.decide | an approval only needed the owner's latest chat message, whatever it said ("tell me more" approved an upload); verdict and choice not tied to the answer | confirmed | Critical · Likely | fix pass (terminal approval, see Ruling 1) |
| 2 | S B E C | approval_guard.bash_decision | `cd queue && sed`, `bash -c`, `python -c`/heredoc importing approval_queue, other program names bypassed the guard | confirmed (probes) | Critical · Likely | fix pass |
| 3 | S B I | yutu CLI / MCP | direct `yutu video insert` or yutu MCP write tools posted without the queue | confirmed | Critical · Possible | fix pass (hook denies yutu write verbs and `mcp__.*yutu.*` writes) |
| 4 | S E | approval_guard | prompts dir reachable via `~`/`$HOME`; prompt files world-readable; exception let the call through | confirmed | Important · Possible | fix pass (prompt recorder removed; guard fails closed; token files denied) |
| 5 | B E R | publish.override_recorded | text under any later heading counted as an override | confirmed | Important · Likely | fix pass |
| 6 | E C R | youtube_publish.inserted_id | JSON followed by text, or a brace before it, gave no id after a real upload | confirmed | Important · Possible | fix pass (raw_decode) |
| 7 | B E S | publish.run_publish | video swapped after approval was uploaded; past publish_at uploaded; two runs could double-upload | confirmed | Important · Possible | fix pass (sha256 pin, run-time publish_at check, O_EXCL lock) |
| 8 | B E | publish.queue_publish | failed YouTube upload could be re-queued straight away, risking a duplicate | confirmed | Important · Possible | fix pass (`--retry`, error kept in outcome) |
| 9 | I B | publish.approval_body, queue_batch | owner approved without seeing privacy, publish_at, disclosure, QC status | confirmed | Important · Likely | fix pass |
| 10 | B E | published.record_owner_post | recorded over a YouTube record; queue item stayed packaged | confirmed | Minor · Possible | fix pass |
| 11 | B | publish.post inbox | inbox mode wrote no caption or checklist | confirmed | Minor · Likely | fix pass |
| 12 | E T C | package.read_package | empty/101-char title, `<>`, long description, string tags, comma tags, string booleans, thumbnail outside render dir, long caption accepted | confirmed | Important · Possible | fix pass |
| 13 | S E C | tiktok_publish.store_token | chmod after write (readable window); refresh without new refresh token raised KeyError; HTML error page crashed json | confirmed | Important · Possible | fix pass (0600 create + replace, keep old token, ProviderError) |
| 14 | E | TikTokClient.upload_to_inbox | 0-byte video sent | confirmed | Minor · Unlikely | fix pass |
| 15 | E T C | doctor | malformed token file crashed; no tiktok-app.json check; OAuth file modes unchecked | confirmed | Minor · Possible | fix pass |
| 16 | B E | channel_profile | `publish.tiktok_mode` and `youtube.oauth_testing` unvalidated | confirmed | Minor · Possible | fix pass |
| 17 | B C | showrunner.run_auth_youtube | yutu ran without the channel's YUTU_ROOT/credential env | confirmed | Important · Likely | fix pass |
| 18 | E R | showrunner.run_publish_run | unknown idea returned success; unexpected exception stopped `--all` | confirmed | Minor · Possible | fix pass |
| 19 | B | youtube_publish quota | thumbnail and playlist calls (50 units each) not counted | confirmed | Minor · Likely | fix pass |
| 20 | C | doctor YUTU_INSTALL | npm hint unpinned | confirmed | Minor · Likely | fix pass |
| 21 | T V | tests | go_live public/scheduled, inbox end to end, multi-chunk, runner env, mcp merge, auth failure, oauth_testing false, token missing/expired, hook as subprocess | confirmed | Important · Likely | fix pass (tests added) |
| 22 | C R | tiktok_publish.MIN_CHUNK | unused | confirmed | Minor | fix pass (removed) |
| 23 | S | auth.mcp_config | write-capable yutu MCP servers bypass the queue | true | Important · Possible | fix pass via #3 (hook denies their write tools); documented in publish skill |
| 24 | I B | docs/design.md §6.1/§10 | still says unverified uploads are locked private; Testing token lifetime unstated | true | Minor | deferred |
| 25 | S | per-channel safety brake | no kill switch for autopilot | true | — | deferred to phase 5 (autopilot) |
| 26 | I | §9 done-when | no real upload or TikTok exchange run | true | — | declined to judge: needs owner credentials |

## Fixed

fixed #1 approval tied to any latest message — test_owner_approves_and_rejects, test_options_need_a_choice, test_skip_and_unclear_answers_leave_it_pending, test_approval_not_typed_in_the_terminal_does_not_count, test_approve_without_a_terminal_refuses RED→GREEN, suite 556/556
fixed #2 guard shell bypasses — test_bash_bypasses_are_denied[cd queue, python -c, heredoc], test_queue_yaml_outside_a_workspace_is_not_ours RED→GREEN, suite 556/556
fixed #3 yutu writes outside the queue — test_bash_bypasses_are_denied[yutu insert/update], test_yutu_mcp_write_tools_are_denied, test_hooks_json_wires_the_guard RED→GREEN, suite 556/556
fixed #4 guard fails open, token reads — test_hook_fails_closed_on_broken_input, test_file_tools_on_tokens_are_denied, test_bash_bypasses_are_denied[token files] RED→GREEN, suite 556/556
fixed #5 override cut at next heading — test_section_after_overrides_is_not_an_override RED→GREEN, suite 556/556
fixed #6 inserted id with surrounding text — test_output_with_text_around_the_json RED→GREEN, suite 556/556
fixed #7 swapped video, stale publish_at, double run — test_video_changed_after_approval_is_refused, test_publish_at_passed_by_run_time_is_refused, test_item_being_published_elsewhere_is_refused RED→GREEN, suite 556/556
fixed #8 re-queue after failed upload — test_failed_upload_needs_retry_flag_to_requeue RED→GREEN, suite 556/556
fixed #9 approval body — test_approval_body_shows_what_goes_public, test_batch_lists_qc_for_each_item RED→GREEN, suite 556/556
fixed #10 owner post record — test_owner_post_marks_the_queue_item_published, test_owner_post_refused_for_youtube RED→GREEN, suite 556/556
fixed #11 inbox package files — test_inbox_mode_end_to_end RED→GREEN, suite 556/556
fixed #12 package limits — test_youtube_field_limits[9], test_tiktok_field_limits[3] RED→GREEN, suite 556/556
fixed #13 token storage — test_refresh_without_new_refresh_token_keeps_the_old_one, test_html_error_page_is_a_provider_error, test_token_file_is_private RED→GREEN, suite 556/556
fixed #14 empty video — test_empty_video_refused RED→GREEN, suite 556/556
fixed #15 doctor robustness — test_tiktok_token_states[4], test_tiktok_app_file_checked_in_inbox_mode, test_readable_oauth_files_fail RED→GREEN, suite 556/556
fixed #16 profile publish settings — test_optional_publish_settings_validated[2] RED→GREEN, suite 556/556
fixed #17 auth youtube env — test_auth_youtube_uses_the_channel_env RED→GREEN, suite 556/556
fixed #18 publish run errors — test_publish_run_for_an_unknown_idea, test_publish_run_continues_after_an_unexpected_error RED→GREEN, suite 556/556
fixed #19 follow-up quota — test_thumbnail_and_playlist_count_against_data_quota RED→GREEN, suite 556/556
fixed #21 missing coverage — test_go_live_time[2], test_multi_chunk_upload_sends_every_byte, test_refused_chunk_raises, test_env_reaches_the_real_subprocess, test_mcp_config_keeps_other_servers, test_auth_youtube_failure_records_nothing, test_verified_google_app_never_needs_weekly_sign_in, test_hook_runs_as_a_subprocess RED→GREEN, suite 556/556

## Rulings

- Ruling 1: owner approval moved from chat into the owner's own terminal (`showrunner approve`, reads `/dev/tty`); `queue decide` and the UserPromptSubmit prompt recorder are removed, and `publish run` posts only `confirmed_by: terminal` items — text matching on the owner's chat can't tell approval from any other message, and the agent's shell has no controlling terminal — cost if wrong: approving takes one terminal command instead of a chat reply; if Claude Code ever gives tool shells a TTY, the boundary weakens to the hook. Both removed surfaces were added in this same change and never shipped.
- Ruling 2: #20 and #22 are Minor fixes taken because they were one line each.
- Ruling 3: the hook stays text matching and is documented as defence in depth, not a boundary — cost if wrong: a determined agent can still write a queue file by an unusual route, but `publish run` still refuses an item not confirmed in the terminal.

## Deferred

- #24 design.md §6.1/§10 wording for Q1 (unverified uploads no longer locked private, 2026-11-02) and Q2 (Testing refresh tokens last 7 days).
- #25 per-channel safety brake: phase 5, with autopilot.

## Declined to judge

- #26 a real YouTube upload and TikTok code exchange: needs the owner's credentials. TikTok PKCE and redirect rules for desktop apps stay unverified, as the publish skill says.
- Whether `! <command>` in Claude Code has a controlling terminal: the channel command tells the owner to use a separate terminal.
