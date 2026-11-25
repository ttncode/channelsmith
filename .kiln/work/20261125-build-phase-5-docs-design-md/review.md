# Review — 20261125-build-phase-5-docs-design-md

lenses: reviewer reported, blind-hunter reported, edge-case-hunter reported, verification-gap reported, intent-alignment reported, code-review-specialist reported, security-auditor reported, test-engineer reported, performance reported

Scope — predicted 1 · actual 32 · ⚠ 31 beyond prediction (the plan gate's predicted list was not taken; every file is one the plan's tasks name)

Rules: no rule routed to this change.

## Triage log

Readers: R reviewer, B blind-hunter, E edge-case-hunter, V verification-gap, I intent-alignment, C code-review-specialist, S security-auditor, T test-engineer, P performance.

| # | Readers | Location | Finding | Verdict | Grade | Route |
|---|---|---|---|---|---|---|
| 1 | S | approval_queue.edit_item, terminal_approval.show | owner approves the body; posting reads the payload; `queue edit` changes only the body (also phase 3 publish items) | confirmed (PoC) | Critical · Possible | fix pass |
| 2 | R B E C I | select_replies + engage | FAQ auto-approve unreachable: answered keys were hearted before drafting | confirmed | Important · Likely | fix pass (ruling 1) |
| 3 | R B S C I | engage.queue_replies | category, comment id, quote taken from the model's drafts; selection not enforced; FAQ key not matched | confirmed | Important · Possible | fix pass (comments file is the source) |
| 4 | R B E C T | engage, youtube_comments | same comment replied twice: re-queued across passes, partly embedded replies, own top-level comments | confirmed | Important · Likely | fix pass |
| 5 | R E C T P | engage.post_replies | interrupted or timed-out post re-posts everything; overlapping runs | confirmed | Important · Likely | fix pass (per-reply record, lock) |
| 6 | I B C S | brake | brake only set by the model; checked only when every channel braked; posting commands ignore it | confirmed | Important · Likely | fix pass (code checks; autopilot errors set it) |
| 7 | R B E C | autopilot.cron_block | no PATH, no log, no lock; `%`/newline in a path injects cron lines | confirmed (PoC) | Important · Likely | fix pass |
| 8 | V T B E C | autopilot.without_block | missing end marker deleted the user's later cron lines; last line without newline joined the block | confirmed (probe) | Important · Possible | fix pass |
| 9 | I T S | approval_guard | Python imports of engage, youtube_comments, brake, publish… and `rm -r .showrunner` passed the hook | confirmed (probe) | Important · Possible | fix pass |
| 10 | I B R | skills/autopilot | daily job never posted approved replies, moderation or publish runs | confirmed | Important · Likely | fix pass |
| 11 | B E C P | early job | failed pass relaunched Claude every 15 min for the window | confirmed | Minor · Likely | fix pass (`--claim`) |
| 12 | E B | engage fetch | a second fetch the same day wiped the triage | confirmed | Minor · Likely | fix pass |
| 13 | E S B | check_postable | withdrawn consent/setting did not stop a queued auto batch; no way to revoke | confirmed | Minor · Possible | fix pass (`consent revoke`, re-check) |
| 14 | S | reply_lint | `allow_link` set by the model | confirmed | Minor · Possible | fix pass (links only in owner-approved answers) |
| 15 | B E | reply_lint | sentence rule unchecked; ⭐ and other emoji missed; "Thanksgiving" read as a stock opening | confirmed | Minor · Possible | fix pass |
| 16 | E T | engage | consent JSON not an object crashed; moderation status unchecked at queue; partial moderation unrecorded | confirmed | Minor · Possible | fix pass |
| 17 | E | select_replies | null published_at, unknown platform; repeat commenter lost its category rank | confirmed | Minor · Possible | fix pass |
| 18 | E | notify, google_signin | ntfy topic unquoted; string `error` body crashed | confirmed | Minor · Unlikely | fix pass |
| 19 | E T | autopilot | record without video_id due forever; corrupt passes.json; zero channels passed check | confirmed | Minor · Possible | fix pass |
| 20 | E B | youtube_comments.held | first page only | confirmed | Minor · Unlikely | fix pass |
| 21 | B | open_terminal | error named only `approve` | confirmed | Minor · Likely | fix pass |
| 22 | V T | tests | auto batch posting, forged batch, cross-batch cap, non-terminal FAQ | confirmed | Important · Likely | fix pass (tests added) |
| 23 | B I | approve | no per-reply edit, so no owner edits feed voice-samples.md | true | Minor | deferred |
| 24 | B | doctor | no checks for brake, consent, notify destination, crontab | true | Minor | deferred |
| 25 | P | approval_queue.items | full queue parse per call, grows ~1/day | true | Minor · Likely | note |
| 26 | E | google_signin | cached token not refreshed inside one long run | true | Minor · Unlikely | note |
| 27 | C | auto_replies_today | UTC day, not owner's | true | Minor | note |
| 28 | I | §5.1 digest | one per channel, not per run | true | Minor | ruling 3 |
| 29 | all | live API, cron, claude -p | not run on the owner's machine | true | — | declined to judge |

## Fixed

fixed #1 payload vs body — test_owner_sees_what_will_post_not_the_body, test_items_that_post_a_payload_cannot_be_edited RED→GREEN, suite 718/718
fixed #2 FAQ path unreachable — test_duplicates_in_a_batch_get_a_heart_and_answered_ones_are_flagged, test_auto_batch_posts_and_a_forged_one_does_not RED→GREEN, suite 718/718
fixed #3 drafts trusted — test_drafts_must_answer_fetched_comments_and_take_their_quote, test_triage_category_wins_over_the_draft, test_auto_approve_needs_the_matching_faq_key RED→GREEN, suite 718/718
fixed #4 duplicate replies — test_a_comment_already_queued_is_not_queued_again, test_channel_own_top_level_comments_are_skipped, test_partly_embedded_replies_count_as_maybe_answered RED→GREEN, suite 718/718
fixed #5 re-post after interruption — test_interrupted_post_resumes_without_reposting RED→GREEN, suite 718/718
fixed #6 brake in code — test_braked_channel_posts_nothing, test_braked_channel_publishes_nothing, test_quota_error_under_autopilot_sets_the_brake, test_the_same_error_by_hand_sets_no_brake RED→GREEN, suite 718/718
fixed #7 cron environment and injection — test_block_sets_path_lock_log_and_the_autopilot_flag, test_paths_cron_would_misread_are_refused RED→GREEN, suite 718/718
fixed #8 crontab loss — test_missing_end_marker_is_refused_not_truncated, test_last_line_without_newline_is_kept RED→GREEN, suite 718/718
fixed #9 hook side doors — test_module_and_brake_side_doors_are_denied RED→GREEN, suite 718/718
fixed #11 early relaunch loop — test_due_claim_runs_each_pass_once RED→GREEN, suite 718/718
fixed #12 triage wiped — test_second_fetch_keeps_the_triage RED→GREEN, suite 718/718
fixed #13 withdrawn consent — test_withdrawn_setting_stops_a_queued_auto_batch, test_consent_revoke RED→GREEN, suite 718/718
fixed #14 model-set links — test_link_only_inside_an_owner_approved_answer RED→GREEN, suite 718/718
fixed #15 lint gaps — test_three_sentences_and_more_emoji_forms, test_stock_opening_is_a_whole_word RED→GREEN, suite 718/718
fixed #16 engage robustness — test_consent_file_that_is_not_an_object, test_moderation_status_checked_when_queued RED→GREEN, suite 718/718
fixed #17 selection edges — test_repeat_critique_keeps_its_rank, test_missing_published_at_and_unknown_platform RED→GREEN, suite 718/718
fixed #18 notify and errors — test_ntfy_topic_is_quoted, test_google_error_as_a_string RED→GREEN, suite 718/718
fixed #19 autopilot edges — test_due_needs_a_video_id_and_survives_a_corrupt_passes_file, test_autopilot_check_with_no_channels RED→GREEN, suite 718/718
fixed #20 held paging — test_held_comments_page_through RED→GREEN, suite 718/718
fixed #21 terminal message — test_no_terminal_message_names_the_owner_commands RED→GREEN, suite 718/718
fixed #22 missing coverage — test_daily_cap_holds_across_batches, test_faq_not_approved_in_the_terminal_is_no_answer (passed first: existing behaviour now pinned) RED→GREEN, suite 718/718

## Rulings

- Ruling 1: "a question already answered" (§8.7 step 4) means a repeat earlier in the same batch; a question whose FAQ key has an owner-approved answer gets that answer word for word, which FAQ auto-approve may post (§5.2). design.md §8.7 updated — cost if wrong: approved FAQ questions get a reply instead of a heart.
- Ruling 2: a thread with more replies than the list embeds is skipped as possibly answered — no comment gets a second reply — cost if wrong: some busy threads get no reply.
- Ruling 3: one digest per channel per run, since each channel has its own destination — cost if wrong: two messages for a two-channel workspace.
- Ruling 4: autopilot sets the brake in code for quota, token and tool errors (`SHOWRUNNER_AUTOPILOT=1`); QC failures and policy flags are set by the skill — the QC commands report a failing render as data, not an error — cost if wrong: a skill that skips it lets a failing render reach the batch, which still needs the owner's approval.
- Ruling 5: plan interface listed `thread_id`; the comment id is the thread id for top-level comments, so it is not duplicated.

## Deferred

- #23 per-reply edits in `showrunner approve`, feeding `comments/voice-samples.md`.
- #24 doctor checks for brake, consent, notify destination and the crontab block.
- #25 queue scans by kind glob; #26 token refresh inside one long run; #27 owner-timezone day.

## Declined to judge

- #29 a live comments call, a real cron week, and headless `claude -p` permissions: they need the owner's machine and channel (§9 done-when).
- Open question 11: whether the recorded terminal consent meets YouTube's "specific and express consent".
