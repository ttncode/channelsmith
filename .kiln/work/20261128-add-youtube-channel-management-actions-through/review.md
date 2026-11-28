# Review — 20261128-add-youtube-channel-management-actions-through

lenses: reviewer reported, blind-hunter reported, edge-case-hunter reported, verification-gap reported, intent-alignment reported, code-review-specialist reported, security-auditor reported, test-engineer reported

Scope — predicted 0 · actual 15

Rules: no rule routed to this change.

## Triage log

Readers: R reviewer, B blind-hunter, E edge-case-hunter, V verification-gap, I intent-alignment, C code-review-specialist, S security-auditor, T test-engineer.

| # | Readers | Location | Finding | Verdict | Grade | Route |
|---|---|---|---|---|---|---|
| 1 | S R C E B T | youtube_manage.py `approved_action` | `manage apply <path>` ran a forged YAML outside `queue/`, or another channel's item: a public change with no approval | confirmed (two readers reproduced it) | Critical · Possible | fixed |
| 2 | R T E | hooks/approval_guard.py, skill | the hook denies `manage apply <queue path>`, the documented step | confirmed | Important · Likely | fixed |
| 3 | R C B E I | youtube_manage.py quota | 50 units logged whatever the action costs: a like of N videos costs N × 50, a video update with `playlist_id` 100 | confirmed in yutu `pkg/video` (`Rate` loops per id; `Update` inserts a playlist item) | Important · Likely | fixed |
| 4 | R I B E C | design, skill, `LIKED_VIDEOS_MAX` | "never in bulk" beside 50 likes per item | confirmed | Important · Likely | fixed |
| 5 | S T B I | approval_queue.py `decide` | approval not bound to the payload: a valid edit after approval ran | confirmed (reproduced) | Important · Possible | fixed |
| 6 | R C S E B T | youtube_manage.py `apply_action` | status checked before the lock, outcome written after it: two overlapping runs both call yutu | confirmed (reproduced) | Important · Possible | fixed |
| 7 | S | terminal_approval.py `show` | control characters in a title reach the owner's terminal and can hide the card | confirmed (reproduced) | Important · Possible | fixed |
| 8 | E B | youtube_manage.py `apply_action` | only ToolError marked the item failed; a payload that is not a mapping raised AttributeError | confirmed | Minor · Possible | fixed |
| 9 | R C B E | youtube_manage.py validators | `"` in a keyword breaks yutu's comma-separated flag; `<` `>` and byte length are refused by YouTube only after approval; tags over 500 characters | confirmed | Minor · Possible | fixed |
| 10 | V T C | tests | quota never asserted; lock, kind check, optional fields and limits untested | confirmed | Important · Possible | fixed |
| 11 | V E C S T B | channel_manager.py `queue add` | `--kind manage` made an item with no payload | confirmed | Minor · Possible | fixed |
| 12 | R B | youtube_manage.py `channel-update` | channel `title`: the API's writable fields do not list it | confirmed as unverified; removed | Minor · Possible | fixed |
| 13 | R C I B | youtube_manage.py `playlist-add` | fixed `--privacy=public` nobody decided | confirmed; yutu sends an empty status without it | Minor · Possible | fixed |
| 14 | R B T C | skill, YAML | `country: NO` loads as false; all-digit id as a number | confirmed; the skill now says to quote them, and the refusal is tested | Minor · Possible | fixed |
| 15 | R C B | `action_title`, hook text, design §5.3, command | bare titles; deny text names only `publish run`; no touchpoint row; manage missing from the not-editable list | confirmed | Minor · Likely | fixed |
| 16 | R | yutu `video update` | `--embeddable` and `--containsSyntheticMedia` defaults could reset a video | false: `cmd/video/video.go` `resetFlags` nils every unset flag on `update`, and `pkg/video` changes only non-nil ones | — | drop |
| 17 | S R C E T | engage.py `post_replies`, `apply_moderation` | the same forged-path gap in `engage post` and `engage moderate` | confirmed, pre-existing | Important · Possible | deferred |
| 18 | B E T | `posting_lock` | a killed run leaves `.posting` behind and the item is refused until the owner deletes it | confirmed, pre-existing shape | Minor · Unlikely | deferred |
| 19 | E | `apply_action` | yutu exits 0 with no JSON: item `published` with `id: null` | confirmed | Minor · Unlikely | note |
| 20 | B C | `apply_action` | 50 units logged when yutu is missing and no call was made | confirmed; `upload_video` does the same, and over-counting is the safe side | Minor · Unlikely | note |
| 21 | I B | brief | "create channels" and "platforms" in the owner's words; this change is YouTube only and creates no account | confirmed; the brief says so, and platforms forbid automated account creation | Minor · Likely | note |
| 22 | I R T | — | no real yutu call is exercised | confirmed; yutu needs the owner's sign-in (P2) | Minor · Likely | note |
| 23 | B | `OUTCOMES` | a like ends with status `published` | confirmed, wording | Minor · Unlikely | drop |

## Fixed

- fixed #1 forged or foreign item — test_forged_item_outside_the_queue_is_not_run RED→GREEN, suite 673/673
- fixed #2 apply without a path — `manage apply` reads the channel's queue; test_apply_approved_runs_each_approved_item_and_reports_failures, test_manage_queue_then_apply_after_the_owners_approval, test_ordinary_commands_pass[manage apply] RED→GREEN, suite 673/673
- fixed #3 quota per write — test_video_update_into_a_playlist_costs_two_writes, test_exactly_enough_quota_runs_the_action RED→GREEN, suite 673/673
- fixed #4 one video per like — test_bad_actions_are_refused_by_name[video_ids] RED→GREEN, suite 673/673
- fixed #5 approval bound to the payload — test_action_swapped_for_another_valid_one_after_approval_is_not_run, test_decision_records_a_digest_of_the_payload_it_covered RED→GREEN, suite 673/673
- fixed #6 check inside the lock — test_second_run_started_during_the_first_does_not_run_yutu_again, test_apply_while_another_run_holds_the_item_is_refused RED→GREEN, suite 673/673
- fixed #7 title escaped on the card, control characters refused — test_control_characters_in_a_title_cannot_hide_the_card, test_bad_actions_are_refused_by_name[title] RED→GREEN, suite 673/673
- fixed #8 any failure marks the item failed — test_any_failure_of_the_run_marks_the_item_failed RED→GREEN, suite 673/673
- fixed #9 #12 #13 #14 validators — test_bad_actions_are_refused_by_name (16 new rows), test_actions_at_their_limits_are_accepted RED→GREEN, suite 673/673
- fixed #10 missing assertions — quota, kind, rejected item, every optional field in argv, suite 673/673
- fixed #11 `queue add --kind manage` refused — test_queue_add_cannot_make_a_manage_item RED→GREEN, suite 673/673
- fixed #15 titles, hook text, design §5.3 row, command — suite 673/673

## Rulings

- None.

## Deferred

- #17 `engage post` and `engage moderate` take an item path the same way: bind them to the channel's queue and the payload hash. A follow-up fix opens right after this change.
- #18 say how old a `.posting` lock is and how the owner clears a stale one.

## Declined to judge

- Whether a run in which yutu never started should cost quota units (#20).
