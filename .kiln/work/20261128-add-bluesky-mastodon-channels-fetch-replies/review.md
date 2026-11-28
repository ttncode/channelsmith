# Review — Bluesky and Mastodon channels

lenses: reviewer reported, blind-hunter reported, edge-case-hunter reported, verification-gap reported, intent-alignment reported, code-review-specialist reported, security-auditor reported, test-engineer reported

Scope — predicted 0 · actual 33 · ⚠ 33 beyond prediction (the plan's `--predicted` list was partial; the beyond-prediction source files are `brake.py`, `hooks/approval_guard.py`, `auth.py`, `google_signin.py`, `engage.py`, `youtube_comments.py`, `terminal_approval.py` and their tests, each traced below; the rest are other works' untracked files, not staged)

## Triage log

| # | Reader | Location | Finding | Verdict | Grade | Route |
|---|---|---|---|---|---|---|
| 1 | reviewer | `hooks/approval_guard.py:29` | the guard did not list the new clients: a shell command could post without approval | true | Critical · Likely | fix pass |
| 2 | security, reviewer, edge, blind, code-review | `scripts/google_signin.py:30` | urllib resends the bearer token on a redirect, cross-host and to http | true (urllib `redirect_request` keeps headers) | Important · Possible | fix pass |
| 3 | security | `scripts/engage.py` `reply_for`, clients | the reply target comes from the agent-written comments file; an approved reply can land under any post | true | Important · Possible | fix pass |
| 4 | reviewer | `scripts/mastodon_client.py` reply | an `@handle` in a reply widens a DM or followers-only thread | true | Important · Possible | fix pass |
| 5 | blind, edge, code-review, test-engineer | `scripts/bluesky_client.py` reply | a lost `createRecord` answer posts twice on retry | true | Important · Possible | fix pass |
| 6 | edge, reviewer | `scripts/bluesky_client.py` comments | an empty page with a cursor loops | true | Minor · Unlikely | fix pass (one line) |
| 7 | edge, blind | `scripts/bluesky_client.py` sign-in | the session is not renewed when it expires mid-run | true | Minor · Possible | fix pass |
| 8 | edge | `scripts/bluesky_client.py` `comment` | a quote's `video_id` names another user's thread | true | Minor · Possible | fix pass |
| 9 | security | `scripts/channel_manager.py` `run_auth_mastodon` | the instance comes from the agent-editable handle at sign-in | true | Minor · Possible | fix pass: owner types the instance back |
| 10 | security | `scripts/mastodon_client.py` comments | direct messages land in the comments file | true | Minor · Likely | fix pass: not fetched |
| 11 | blind, reviewer | `scripts/mastodon_client.py` | content warnings dropped on fetch and on reply | true | Minor · Possible | fix pass |
| 12 | security | `scripts/engage.py` `faq_auto_enabled` | FAQ auto-approve would run under a consent that names YouTube | true | Minor · Possible | fix pass |
| 13 | edge, blind | `scripts/doctor.py` | a corrupt or incomplete saved sign-in passes | true | Minor · Possible | fix pass |
| 14 | intent, edge, blind, reviewer, code-review | `scripts/doctor.py:76` | yt-dlp check runs on these channels | true | Minor · Likely | fix pass |
| 15 | edge, code-review | `scripts/terminal_approval.py:45` | the no-terminal error does not name `auth` | true | Minor · Likely | fix pass |
| 16 | reviewer, blind, code-review | `hooks/approval_guard.py:40` | `bluesky*`/`mastodon*` json pattern blocks unrelated files | true | Minor · Possible | fix pass |
| 17 | code-review | `scripts/channel_manager.py` analyze | `analyze pull|dropoffs` show the TikTok message | true | Minor · Likely | fix pass |
| 18 | code-review | `scripts/doctor.py:181` | credentials file name duplicated | true | Minor · Possible | fix pass |
| 19 | verification-gap, intent, test-engineer | `tests/test_cli.py` | `social_client` dispatch and path untested | true | Important · Possible | fix pass |
| 20 | verification-gap, test-engineer | `scripts/auth.py` | `save_secret` link refusal and chmod untested | true | Important · Possible | fix pass; now write-and-rename (blind: not atomic) |
| 21 | test-engineer | `tests/test_mastodon_client.py` | a constant idempotency key passes; paging-at-window not proven | true | Important · Possible | fix pass |
| 22 | test-engineer | `tests/test_cli.py` | refused sign-in, empty secret untested at the CLI | true | Minor · Possible | fix pass |
| 23 | intent, edge, test-engineer | plan Doctor row | promised a live sign-in | true | Minor · Likely | bad plan: Plan Change Log, re-gated; ruling |
| 24 | intent | `tests/test_publish.py` | refusals tested at function level | true | Minor · Unlikely | note: `analyze` now tested at the CLI |
| 25 | blind | `scripts/bluesky_client.py:20` | accounts on a non-bsky.social PDS fail | true | Minor · Possible | deferred; in design §6.3 |
| 26 | blind | clients | comments the owner answered by hand in the app come back | true | Minor · Possible | deferred: the queue never takes a comment twice |
| 27 | blind | `scripts/bluesky_client.py` | `like_count` always 0 | true | Minor · Likely | note: in design §6.3 |
| 28 | blind | `scripts/channel_manager.py` | benchmark, metrics and other video commands have no plain refusal | true | Minor · Possible | deferred |
| 29 | blind | `scripts/bluesky_client.py` sign-in | the main password is not refused | true | Minor · Unlikely | deferred |
| 30 | security | `scripts/mastodon_client.py` | token scopes not checked | true | Minor · Unlikely | deferred |
| 31 | security | `scripts/channel_profile.py` | internal DNS names pass the instance check | true | Minor · Unlikely | note: owner now confirms the instance |
| 32 | security, reviewer | `scripts/mastodon_client.py` | a followers-only reply reaches the owner's followers | true | Minor · Possible | note: doc corrected; mirrors Mastodon's app |
| 33 | code-review | `scripts/mastodon_client.py:24` | digit-only status ids refuse GoToSocial/Akkoma | true | Minor · Unlikely | note: Mastodon only |
| 34 | code-review | `scripts/channel_profile.py` | a Bluesky handle is not format-checked | true | Minor · Unlikely | note: sign-in fails plainly |
| 35 | blind | `scripts/mastodon_client.py` | the `@acct` prefix is added after approval; a draft starting with `@author` doubles it | true | Minor · Possible | fix pass: any `@` mention in a draft is refused |
| 36 | intent | `scripts/mastodon_client.py` | idempotency per comment and text, not per comment | false: an approved batch's text cannot change (`approved_payload` digest) and a posted reply is recorded | — | drop |
| 37 | blind | post length | 300 graphemes / 500 chars never checked | false: `reply_lint` caps replies at 200 characters; `@acct ` keeps a Mastodon reply under 500 | — | drop |
| 38 | blind | `scripts/bluesky_client.py` | a fresh sign-in every run | false: one createSession per run is within the limit; renewal now covers long runs | — | drop |
| 39 | reviewer | `scripts/channel_manager.py` | `from channel_manager import …` passed the guard (pre-existing for `comments_client`) | true | Important · Possible | fix pass (one word, with row 1) |

## Fixed

fixed 1 guard modules — test_the_social_clients_cannot_be_driven_from_a_shell RED→GREEN, suite 893/893
fixed 2 redirects — `token_request` refuses redirects; test_a_token_request_does_not_follow_a_redirect RED→GREEN, suite 893/893
fixed 3 reply target — each client checks the live post's text against the approved quote; test_a_post_whose_text_is_not_the_approved_quote_is_not_answered and test_a_status_whose_text_is_not_the_approved_quote_is_not_answered RED→GREEN, suite 893/893
fixed 4, 35 mentions — test_a_reply_that_mentions_someone_is_refused RED→GREEN, suite 893/893
fixed 5 Bluesky retry — test_a_reply_already_posted_is_not_posted_again RED→GREEN, suite 893/893
fixed 6 empty page — test_an_empty_page_ends_paging_even_with_a_cursor RED→GREEN, suite 893/893
fixed 7 expired session — test_an_expired_session_signs_in_again_once RED→GREEN, suite 893/893
fixed 8 quote subject — test_a_quote_names_the_quoted_post_and_a_mention_its_subject RED→GREEN, suite 893/893
fixed 9 instance confirmation — test_auth_mastodon_needs_the_owner_to_confirm_the_instance RED→GREEN, suite 893/893
fixed 10 direct messages — test_direct_messages_are_not_fetched RED→GREEN, suite 893/893
fixed 11 content warnings — test_a_content_warning_is_part_of_the_fetched_text and test_a_reply_keeps_the_parents_content_warning RED→GREEN, suite 893/893
fixed 12 FAQ auto — test_faq_auto_approve_stays_off_on_social_channels RED→GREEN, suite 893/893
fixed 13, 14, 18 doctor — test_an_unreadable_social_sign_in_fails RED→GREEN, suite 893/893
fixed 15 no-terminal message — names `auth bluesky|mastodon`
fixed 16 guard pattern — test_other_files_named_after_the_platforms_pass RED→GREEN, suite 893/893
fixed 17 analyze — test_video_analytics_are_refused_on_a_social_channel RED→GREEN, suite 893/893
fixed 19 dispatch — test_each_social_channel_gets_its_own_client_on_the_saved_sign_in GREEN, suite 893/893
fixed 20 save_secret — test_a_saved_secret_replaces_a_planted_link_and_leaves_its_target RED→GREEN, test_a_saved_secret_makes_an_existing_shared_file_private GREEN, suite 893/893
fixed 21 keys and paging — test_different_replies_send_different_idempotency_keys and test_paging_stops_at_the_window GREEN, suite 893/893
fixed 22 CLI auth paths — test_a_refused_sign_in_saves_nothing and test_an_empty_secret_saves_nothing GREEN, suite 893/893
fixed 39 channel_manager import — in test_the_social_clients_cannot_be_driven_from_a_shell, suite 893/893

## Rulings

- Ruling: doctor checks the saved sign-in is present, private and complete, not that it signs in — `auth` proved it at save time, and a session per doctor run spends Bluesky's sign-in limit — cost if wrong: a revoked secret shows at the next fetch as a ProviderError.
- Ruling: YouTube's reply client takes the approved quote but does not check it yet (a `shortcut:` comment marks it) — the check costs a read per reply and the forged-target risk there predates this change — cost if wrong: a forged YouTube comments file can still point an approved reply at another YouTube comment.
- Ruling: the Read tool is not guarded for `bluesky.json` and `mastodon.json`, as for YouTube's token — that is task #19 — cost if wrong: the agent can read the secrets.

## Deferred

- Accounts on a Bluesky PDS other than `bsky.social` (row 25).
- Comments answered by hand in the app are fetched again (row 26).
- Plain refusals in benchmark, metrics and the other video commands (row 28).
- Refusing a main Bluesky password; checking Mastodon token scopes (rows 29, 30).

## Declined to judge

- Bluesky threadgates and blocked parents: only live calls show their answers.
- Whether YouTube's reply client should also check its target now: owner's call on the quota cost.
