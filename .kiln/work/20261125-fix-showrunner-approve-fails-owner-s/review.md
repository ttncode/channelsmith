# Review — 20261125-fix-showrunner-approve-fails-owner-s

lenses: reviewer reported, blind-hunter reported, edge-case-hunter reported, verification-gap reported, intent-alignment reported, code-review-specialist reported, security-auditor reported, test-engineer reported

Scope — predicted 2 · actual 2

Rules: no rule routed to this change.

## Triage log

Readers: R reviewer, B blind-hunter, E edge-case-hunter, V verification-gap, I intent-alignment, C code-review-specialist, S security-auditor, T test-engineer.

| # | Readers | Location | Finding | Verdict | Grade | Route |
|---|---|---|---|---|---|---|
| 1 | R B E C T S | tests/test_terminal_approval.py pty test | `read_until` / `waitpid` have no timeout; a hung child hangs the suite | confirmed, but the child only blocks after the parent has written its line; a crashing child closes the pty and `os.read` raises, which ends the loop | Minor · Unlikely | note |
| 2 | B E T | same test | child exit status ignored | confirmed; a child that fails before printing `got héllo` already fails the assertion | Minor · Unlikely | note |
| 3 | E C | same test | a failed `os.execv` leaves the forked child running pytest | confirmed; `sys.executable` always exists in the test process | Minor · Unlikely | drop |
| 4 | E | terminal_approval.open_terminal | raw unbuffered write may return short, truncating a long prompt | maybe-false: a blocking write to a tty in n_tty writes the whole buffer; no prompt approaches the tty buffer size | Minor · Unlikely | drop |
| 5 | B E | terminal_approval.open_terminal | raw fd leaks if `TextIOWrapper` construction fails | confirmed in principle; construction with a fixed `utf-8` encoding over an open FileIO does not raise | Minor · Unlikely | drop |
| 6 | B | same | `except OSError` does not separate ENXIO from EACCES | confirmed, unchanged by this diff; both mean the owner cannot answer here | Minor · Unlikely | drop |
| 7 | B T | same | no `newline=` argument; `\r` input | false: the tty line discipline maps CR to NL in cooked mode, and universal newlines accept `\r` anyway | — | drop |
| 8 | T | test | `pty.fork` DeprecationWarning in a multi-threaded process | false: the suite runs single-threaded and printed no warning (8 passed, clean) | — | drop |
| 9 | B T | test | POSIX-only, no Windows skip | confirmed; the project and `/dev/tty` are POSIX-only | Minor · Unlikely | drop |
| 10 | I T | CLI surface | no test drives `showrunner approve` itself on a real tty | confirmed; all three callers use the one helper, covered by the pty test; the owner's own run is the end-to-end check | Minor · Possible | note |
| 11 | S | terminal_approval (pre-existing) | an agent that spawns a pty gets a controlling terminal and could answer the prompt itself | confirmed, pre-existing; the gate stops accidental self-approval, not a hostile agent; the PreToolUse hook is the second layer | Important · Unlikely | deferred |
| 12 | C | comment at open_terminal | comment does not say why binary avoids the seek | confirmed | Minor · Likely | note |
| 13 | B | — | no changelog entry | false: the project keeps no changelog | — | drop |

## Fixed

- None: no finding reached a *fix now* cell.

## Rulings

- None.

## Deferred

- Finding 11: a hard owner check (a nonce shown only in the owner's session, or a check that the tty's session is not a descendant of the agent) belongs in a design change to principle 3, not in this fix.

## Declined to judge

- Windows support: the project targets Linux and macOS (WSL on this machine).
