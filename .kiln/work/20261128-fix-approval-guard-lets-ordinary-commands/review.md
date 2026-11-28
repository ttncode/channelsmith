# Review — 20261128-fix-approval-guard-lets-ordinary-commands

lenses: reviewer reported, blind-hunter reported, edge-case-hunter reported, verification-gap reported, intent-alignment reported, code-review-specialist reported, security-auditor reported, test-engineer reported

Scope — predicted 0 · actual 4

Rules: no rule routed to this change.

## Triage log

Readers: R reviewer, B blind-hunter, E edge-case-hunter, V verification-gap, I intent-alignment, C code-review-specialist, S security-auditor, T test-engineer.

| # | Readers | Location | Finding | Verdict | Grade | Route |
|---|---|---|---|---|---|---|
| 1 | R C S B I | docs/design.md §5.4, commands/channel.md | the offered sandbox `denyWrite` on `queue/` and the brake would stop the plugin's own CLI from queueing, recording outcomes and setting the brake | confirmed | Critical · Likely | bad plan: Plan Change Log; block removed |
| 2 | S | docs/design.md §5.4 | on Linux/WSL2 a mid-path `*` in `denyWrite` matches nothing, and a path missing at session start has no effect | confirmed in the settings reference | Critical · Likely | bad plan: same entry |
| 3 | R C S T B E I V | hooks/approval_guard.py `PLAIN_CLI_CALL` | a newline after a plain `channel-manager` call, or `uv run <any program> … channel_manager.py`, passed: a regression against the base hook | confirmed (reproduced) | Critical · Likely | bad plan: Bash widening removed |
| 4 | R C V B | `WRITES_FILES` / `QUEUE_WORD` | blocked the plugin's own steps: `/channel init`'s checklist copy, a `queue add` option with `&`, any pipe | confirmed | Important · Likely | bad plan: removed |
| 5 | R C S T B E I | Bash rules | globs, quotes, variables, archives with no target, `cd … &&` from outside, `git apply` still pass | confirmed; text cannot close these | Important · Likely | note (§5.4 now lists them) |
| 6 | S | `in_a_queue`, `CHANNEL_QUEUE` | `QUEUE/` on a case-insensitive filesystem | confirmed | Minor · Possible | fixed |
| 7 | S T R | hooks.json, `FILE_TOOLS` | NotebookEdit not guarded | confirmed, pre-existing | Minor · Possible | fixed |
| 8 | T I | tests | the brake path through a symlink untested | confirmed | Minor · Possible | fixed |
| 9 | R C I | `${CLAUDE_PLUGIN_ROOT}` with `$` | the plain-call exemption refused the documented command form | moot: the exemption is removed | — | drop |
| 10 | B E | `os.path.realpath` on a NUL byte | ValueError | false: `main` catches ValueError and denies when the event names a guarded word | — | drop |

## Fixed

- fixed #6 case — test_file_tools_match_the_queue_whatever_its_case, RED on the base hook → GREEN, suite 702/702
- fixed #7 NotebookEdit — test_notebook_edit_into_a_queue_is_denied, test_hooks_json_watches_notebook_edits RED→GREEN, suite 702/702
- fixed #8 brake through a symlink — test_brake_file_through_a_symlink_is_denied RED→GREEN, suite 702/702
- fixed (kept from the plan) file tools resolve `.`, `//`, symlinks and relative paths; tokens through a symlink — test_file_tools_see_through_dots_slashes_and_symlinks, test_token_file_through_a_symlink_is_denied RED→GREEN, suite 702/702

## Rulings

- None.

## Deferred

- #1 #2 #5 the real boundary: decisions written by the owner's terminal into a directory of their own; posting needs one; that directory denied to the agent's sandbox by literal absolute path; `doctor` tries a write. Next work.

## Declined to judge

- None.
