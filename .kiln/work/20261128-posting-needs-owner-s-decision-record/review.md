# Review — 20261128-posting-needs-owner-s-decision-record

lenses: reviewer reported, blind-hunter reported, edge-case-hunter reported, verification-gap reported, intent-alignment reported, code-review-specialist reported, security-auditor reported, test-engineer reported

Scope — predicted 0 · actual 19

Rules: no rule routed to this change.

## Triage log

Readers: R reviewer, B blind-hunter, E edge-case-hunter, V verification-gap, I intent-alignment, C code-review-specialist, S security-auditor, T test-engineer.

| # | Readers | Location | Finding | Verdict | Grade | Route |
|---|---|---|---|---|---|---|
| 1 | S E | approval_queue.py `DECISIONS_ROOT` | the records followed `$HOME`, which the agent sets: records planted under a fake home were accepted | confirmed (PoC) | Critical · Likely | fixed |
| 2 | R | terminal_approval.py `ask` | the agent could change a pending item between its card and the owner's `y`; the record bound the swapped payload | confirmed | Critical · Possible | fixed |
| 3 | S | approval_queue.py `owner_decision` | the record did not bind `kind`: an approved decision with a hidden payload became a reply or FAQ | confirmed (PoC) | Critical · Possible | fixed |
| 4 | R S | terminal_approval.py `what_will_happen` | publish and batch cards showed the agent-writable body, not the payload the record binds | confirmed (PoC) | Important · Likely | fixed |
| 5 | S | terminal_approval.py | control characters in reply text, quotes and answers spoofed the card | confirmed (PoC) | Important · Possible | fixed |
| 6 | B S | publish.py `is_approved` | `approved_by` approved an item under `publish: never` | confirmed (PoC) | Important · Possible | fixed |
| 7 | B E R | terminal_approval.py `owner_decides` | `decide` ran before the record write: a failed write left the item approved with no record, and stopped the session | confirmed | Important · Possible | fixed |
| 8 | B R C E | publish.py, approval_queue.py | an item approved before records, or changed since, got "the owner runs approve", which never lists it | confirmed | Minor · Likely | fixed |
| 9 | V C R T | tests/test_publish.py | the legacy-payload message was hidden by a widened match | confirmed | Minor · Likely | fixed |
| 10 | B E S | doctor.py `decisions_check` | any OSError counted as protected; the Edit rule is not tested | confirmed | Minor · Possible | fixed |
| 11 | R C E | approval_queue.py | only the channel directory was `0700`; `os.open` followed a planted symlink | confirmed | Minor · Possible | fixed |
| 12 | R | channel_manager.py `run_engage_select` | `answered` trusted FAQ items with no record | confirmed | Minor · Possible | fixed |
| 13 | R | module docstrings | still named `confirmed_by: terminal` as the rule | confirmed | Minor · Likely | fixed |
| 14 | S | design §5.4 | "an unsandboxed command needs the owner's permission" is wrong for allow rules and `bypassPermissions` | confirmed in the sandboxing docs | Minor · Likely | fixed |
| 15 | S | every posting check | the checks run in a process the agent starts, which can read the OAuth tokens: code the agent writes posts directly | confirmed | Critical · Likely | discuss → task approve-and-post |
| 16 | B R T S C | approval_queue.py | a record is never used up: a posted item reset to `approved` posts again | confirmed (PoC) | Important · Possible | deferred (approve-and-post) |
| 17 | S I R | engage.py `check_postable` | a forged FAQ auto batch: cap checked only when queued, any comment ids | confirmed | Important · Possible | deferred |
| 18 | S E | records keyed by directory name | a second workspace with the same directory name | confirmed; the id is `platform-handle`, the same account | Minor · Unlikely | note |
| 19 | I | tests | no test shows a real sandbox denying the write | confirmed; `doctor` is the check | Minor · Likely | note |

## Fixed

- fixed #1 account home — test_records_follow_the_accounts_home_not_the_home_variable, test_owner_home_reads_the_account_database RED→GREEN, suite 733/733
- fixed #2 card snapshot — test_an_item_changed_after_its_card_was_shown_is_not_approved, proven by removing the check (RED) and restoring it (GREEN), suite 733/733
- fixed #3 whole item bound — test_a_record_binds_the_kind_and_text_the_owner_saw, proven by removing the compare (RED), suite 733/733
- fixed #4 real cards — test_a_publish_card_shows_the_payload_not_the_body, test_a_batch_card_lists_what_the_batch_really_approves RED→GREEN, suite 733/733
- fixed #5 escapes — test_control_characters_in_payload_text_are_shown_as_escapes RED→GREEN, suite 733/733
- fixed #6 never mode — test_batch_route_is_closed_in_never_mode, proven by mutation, suite 733/733
- fixed #7 record first — test_a_record_that_cannot_be_written_leaves_the_item_pending RED→GREEN, suite 733/733
- fixed #8 #9 messages — test_item_approved_before_records_existed_says_queue_it_again, test_legacy_publish_item_approved_now_says_queue_it_again RED→GREEN, suite 733/733
- fixed #10 doctor — test_only_a_refused_write_counts_as_protected RED→GREEN, suite 733/733
- fixed #11 modes and symlink — test_decisions_root_is_private_too, test_record_never_follows_a_planted_symlink RED→GREEN, suite 733/733
- fixed #12 #13 #14 — text and one call, suite 733/733

## Rulings

- None.

## Deferred

- #15 #16 approve-and-post: `channel-manager approve` posts in the owner's terminal; the agent's sandbox is denied read access to the credentials; scheduled runs stop posting. Task created.
- #17 check the FAQ auto-reply cap and the fetched comment ids when posting.

## Discuss

- #15: this change stops forged approvals through the plugin's own commands. It does not stop an agent that writes its own code and reads the tokens. Design §5.4 says so under "Not covered yet".

## Declined to judge

- None.
