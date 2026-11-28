# Review — 20261128-fix-engage-post-moderate-run-forged

lenses: reviewer reported, blind-hunter reported, edge-case-hunter reported, verification-gap reported, intent-alignment reported, code-review-specialist reported, security-auditor reported, test-engineer reported

Scope — predicted 0 · actual 12

Rules: no rule routed to this change.

## Triage log

Readers: R reviewer, B blind-hunter, E edge-case-hunter, V verification-gap, I intent-alignment, C code-review-specialist, S security-auditor, T test-engineer.

| # | Readers | Location | Finding | Verdict | Grade | Route |
|---|---|---|---|---|---|---|
| 1 | R V T B E | engage.py `for_each_approved` | a quota or token ProviderError was caught: the brake never fired and every later batch failed on its first reply, its comments never queued again | confirmed | Important · Likely | fixed |
| 2 | E S B | approval_queue.py `approved_payload` | `payload: null` with no hash passed (`None == None`), then a TypeError stopped the run | confirmed | Minor · Possible | fixed |
| 3 | R | engage.py `post_approved` | batches posted back to back, no gap between them | confirmed | Minor · Likely | fixed |
| 4 | R B T | skills/engage | a 10-minute timeout over several batches makes a killed run likelier; a killed run leaves `.posting` and the batch is refused for good | confirmed (lock behaviour pre-existing) | Minor · Possible | fixed (advice); deferred (stale lock) |
| 5 | V T C I | tests | no CLI test for `engage moderate`; no lock, no-hash or braked test for moderation or `post_approved` | confirmed | Important · Possible | fixed |
| 6 | E R C | docs/design.md | "every decided item carries" the hash; batch-approved publish items carry none | confirmed | Minor · Likely | fixed |
| 7 | R | youtube_manage.py `apply_approved` | same ProviderError swallow, from PR #15 | confirmed | Minor · Possible | fixed |
| 8 | S | approval_queue.py `payload_digest` | the hash has no secret: an agent that can write into `queue/` writes a valid "approved" item | confirmed (PoC by the reader); the hash proves "unchanged", not "approved by the owner" | Critical · Possible | discuss |
| 9 | S | hooks/approval_guard.py | `cp … queue`, `ln -st queue`, `./queue/`, `//`, a symlinked alias, string-built paths and `tar -C` all reach `queue/` past the hook | confirmed (PoC by the reader), pre-existing | Critical · Possible | discuss |
| 10 | S | engage.py `check_postable` | a forged FAQ auto batch skips the 5-a-day cap and names any comment | confirmed; needs #8 or #9 to write the file | Important · Possible | deferred |
| 11 | S | publish.py `run_publish` | no `own_item`, no payload hash; batch approvals store none | confirmed, pre-existing | Important · Possible | deferred |
| 12 | R B | approval_queue.py | "queue it again" cannot be done for a reply batch: its comments count as queued | confirmed | Minor · Likely | deferred |
| 13 | E C T | approval_queue.py `items` | one unreadable YAML in `queue/` stops the whole run | confirmed, pre-existing (`manage apply`, `publish run`) | Minor · Unlikely | deferred |
| 14 | B | exit code | errors in `errors` exit 0 | confirmed; same as `publish run --all` and `manage apply`; ProviderError now exits 2 | Minor · Unlikely | note |
| 15 | B I | skills/autopilot | the daily row gained `manage apply` | confirmed; it follows PR #15, one line | Minor · Unlikely | note |
| 16 | B | engage.py | `ProviderError` import placement | false: the import is gone with fix #1 | — | drop |

## Fixed

- fixed #1 quota stops the run — test_quota_error_stops_the_run_and_leaves_the_other_batches_approved, proven by restoring the catch (RED) and removing it (GREEN), suite 695/695
- fixed #2 null payload refused — test_approved_item_with_no_payload_is_refused_not_crashed RED→GREEN, suite 695/695
- fixed #3 spacing between batches — test_batches_are_spaced_like_replies RED→GREEN, suite 695/695
- fixed #4 skill says run in the background and how the owner clears a stale lock — text, suite 695/695
- fixed #5 test_engage_moderate_runs_every_approved_moderation_item RED→GREEN, test_moderation_while_another_run_holds_the_item_is_refused, test_moderation_decided_before_hashes_existed_is_refused, test_braked_channel_posts_no_batch_through_post_approved RED→GREEN, suite 695/695
- fixed #6 design sentence — suite 695/695
- fixed #7 manage apply stops on quota — test_apply_approved_stops_on_a_quota_error_so_the_brake_can_fire RED→GREEN, suite 695/695

## Rulings

- None.

## Deferred

- #8 #9 #10 the queue is guarded only by a text-matching hook. Next work: make the hook resolve file paths, and deny writes to `**/channels/*/queue/**` in the sandbox settings the owner installs; consider an HMAC on decisions keyed in the credentials directory.
- #11 `publish run`: `own_item`, the payload hash, and a hash recorded by the batch approval.
- #12 let a refused reply batch's comments be queued again.
- #13 skip and report an unreadable queue file.
- #4 a lock that records its process and is ignored once that process is gone.

## Discuss

- #8 #9: this fix closes forged items outside `queue/`. A forged item inside `queue/` still posts when the agent gets a file there past the hook. That was true before this change too. The fix for it is its own work (Deferred, first line).

## Declined to judge

- None.
