# Ledger — phase 5

Pre-flight: Task 4 consumes 1 (CommentsClient), 2 (selection), 3 (lint); Task 6 consumes 5 (brake); Task 7 consumes all. No conflicts.
Task 1: Ruling: threads are listed `order=time` and stop at the 7-day window, not `order=relevance` — relevance order cannot be cut by date; select_replies does the ranking — cost if wrong: none for a small channel; a big one pages more.
Task 1: complete (tests: kiln verify full → exit 0)
Task 2: complete (tests: kiln verify full → exit 0)
Task 3: complete (tests: kiln verify full → exit 0)
Task 4: Ruling: consent prompt lives in engage.record_consent (takes the tty), not terminal_approval.py — one caller; the CLI opens the terminal with open_terminal — cost if wrong: none.
Task 4: Ruling: approved FAQ answers are exempt from reply_lint's batch rules (opening, stock-opening, repeated-phrase) — they are posted word for word by design — cost if wrong: several identical FAQ replies in one batch, which selection already limits by turning duplicates into hearts.
Task 4: Ruling: queue kinds gain `faq` and `moderation`; reply batches use the existing `reply` kind.
Task 4: complete (tests: kiln verify full → exit 0)
Task 5: complete (tests: kiln verify full → exit 0)
Task 6: complete (tests: kiln verify full → exit 0)
Task 7: Ruling: the safety brake is set by the autopilot skill (`showrunner brake set`) when a job hits QC, policy, quota or token errors, not inside publish/engage code — the code cannot tell an autopilot run from the owner's — cost if wrong: a skill that skips the step leaves the channel running; `autopilot check` still stops braked channels.
Task 7: Ruling: `engage due --exit-code` and `autopilot check` signal "nothing to do" / "all braked" through exit 2 (KNOWN_ERRORS), which cron's `&&` uses — cost if wrong: none.
Task 7: complete (tests: kiln verify full → exit 0)
