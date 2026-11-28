# Review — 20261128-rename-plugin-showrunner-channel-manager

lenses: reviewer reported, blind-hunter reported, edge-case-hunter reported, verification-gap reported, intent-alignment reported, code-review-specialist reported, security-auditor reported, test-engineer reported

Scope — predicted 0 · actual 47

Rules: no rule routed to this change.

## Triage log

Readers: R reviewer, B blind-hunter, E edge-case-hunter, V verification-gap, I intent-alignment, C code-review-specialist, S security-auditor, T test-engineer.

| # | Readers | Location | Finding | Verdict | Grade | Route |
|---|---|---|---|---|---|---|
| 1 | V T E | autopilot.py `cron_block` | no test asserts the CLI file in a cron line; a wrong name stops every job silently | confirmed | Important · Possible | fixed |
| 2 | V T | hooks/approval_guard.py, brake.py | the hook's brake pattern and `BRAKE_DIR` are tested apart, never against each other | confirmed | Important · Possible | fixed |
| 3 | T | scripts, skills | a wrong spelling of the new name (`channel-manager.py`, `.channel_manager`) passes the leftover test | confirmed | Minor · Possible | fixed |
| 4 | E B C R T | tests/test_plugin_files.py | the leftover test skips `uv.lock`, other suffixes, directory names and a missing tracked path | confirmed | Minor · Possible | fixed |
| 5 | R B | docs/design.md:49,54 | tree column out of line; "`channel-manager/` holds the plugin code" beside "keeps an earlier name"; status line lacks the rename | confirmed | Minor · Likely | fixed |
| 6 | S C B E I | hooks/approval_guard.py | a workspace still on the old state directory is unguarded until it is moved, and the CLI gives only "not inside a workspace" | confirmed; the brief chose no fallback, the CLI fails closed there, the one workspace has no brake file and is moved in the same sitting | Minor · Possible | note |
| 7 | S B E C | autopilot.py markers, env var | a crontab block under the old markers would be orphaned | confirmed as a risk; `crontab -l` holds no such block | Minor · Unlikely | note |
| 8 | I B C R | outside the repo | the installed plugin's name, skill namespace and any permission rule naming the old CLI file go stale | confirmed; owner steps, listed in the release notes | Minor · Likely | note |
| 9 | B R | notify.py | the digest title changes with the name | confirmed, intended | Minor · Unlikely | drop |
| 10 | B | plugin.json | version stays 0.0.1 | confirmed; nothing is published yet | Minor · Unlikely | drop |
| 11 | C S T I R | .kiln/config.json | `auto.*` flags changed | false: not staged in this change | — | drop |
| 12 | B | skills | "a channel-manager channel" reads poorly | confirmed, wording only | Minor · Unlikely | drop |
| 13 | S | — | no security finding in the change itself | — | — | — |

## Fixed

- fixed #1 cron line names the CLI file — test_every_cron_line_runs_the_cli_file_that_exists, proven by breaking the file name (RED) and restoring (GREEN), suite 598/598
- fixed #2 guard covers what the scripts write — test_guard_covers_the_state_paths_the_scripts_write, proven by changing `BRAKE_DIR` (RED) and restoring (GREEN), suite 598/598
- fixed #3 one spelling per use — test_the_new_name_keeps_one_spelling_per_use, RED on the same mutation, suite 598/598
- fixed #4 leftover test widened (all files, `uv.lock`, paths, missing roots) — suite 598/598
- fixed #5 design wording and alignment — suite 598/598

## Rulings

- None.

## Deferred

- None.

## Declined to judge

- Whether the hook should also guard the old state directory for a time (#6): the brief chose no fallback.
