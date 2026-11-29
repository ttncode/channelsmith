# Review — rename to channelsmith, 0.1.0 release files

lenses: reviewer reported, blind-hunter reported, edge-case-hunter reported, verification-gap reported, intent-alignment reported, code-review-specialist reported, security-auditor reported, test-engineer reported

Scope — predicted 0 · actual 57 · ⚠ 57 beyond prediction (a whole-tree rename; the plan named the scope as every tracked file outside `.kiln/work/`)

## Triage log

| # | Reader | Location | Finding | Verdict | Grade | Route |
|---|---|---|---|---|---|---|
| 1 | reviewer, code-review | `hooks/approval_guard.py:34` | "from channelsmith" / "import channelsmith" in prose (commit messages, PR bodies) is denied | true (reproduced) | Important · Likely | fix pass |
| 2 | blind, reviewer | `docs/design.md:3` | the blind replace rewrote the rename history | true | Minor · Likely | fix pass |
| 3 | blind, reviewer | `docs/design.md:54` | tree column misaligned | true | Minor · Likely | fix pass |
| 4 | edge, blind, verification-gap | `scripts/trend_sources.py:25` | User-Agent still says 0.0.1 | true | Minor · Likely | fix pass |
| 5 | edge, blind, security, verification-gap | README | no upgrade path for a 0.0.1 install (state folder, credentials, decisions, brake, crontab) | true | Minor · Possible | fix pass: README upgrade steps |
| 6 | edge, blind | `scripts/autopilot.py:22` | an old crontab block is not removed by `autopilot off` | true in general; false for this owner (no autopilot block in the crontab, checked 2026-11-29) | Minor · Unlikely | covered by the upgrade steps |
| 7 | edge, blind, security | `hooks/approval_guard.py` | old `.channel-manager` paths are no longer guarded | true | Minor · Unlikely | note: nothing reads them; the only old folder left is an empty `~/.config/channel-manager/decisions` |
| 8 | test-engineer, blind, code-review | `tests/test_plugin_manifest.py` | marketplace versions, owner and description not tied to `plugin.json` | true | Minor · Possible | fix pass |
| 9 | test-engineer | `tests/test_hooks.py` | plain `import channelsmith` untested | true | Minor · Possible | fix pass |
| 10 | test-engineer | `tests/test_plugin_manifest.py` | old name in paths and with a space not caught | true | Minor · Possible | fix pass |
| 11 | test-engineer, reviewer | `tests/test_plugin_files.py:126` | release files and `channelSmith` outside the spelling check | true | Minor · Possible | fix pass |
| 12 | edge, blind | `tests/test_plugin_manifest.py` | whitespace split of `git ls-files`; missing git raises | true | Minor · Unlikely | fix pass (`-z`, skip without git) |
| 13 | blind | `NOTICE` | no copyright line for the plugin itself | true | Minor · Possible | fix pass |
| 14 | intent | README | no "P2 pending" and no separate safety section | false for P2: P2 is this owner's channel setup, not the product's status | — | drop; safety stays under "How approval works" and "Status" |
| 15 | blind, code-review | `tests/test_plugin_manifest.py` | `-o` reads untracked local files | true | Minor · Unlikely | ruling (below) |
| 16 | reviewer, code-review, security | `.kiln/config.json:39-40` | unrelated auto-mode change would go public | true; uncommitted and not staged since before this session | — | not staged; owner's call |
| 17 | reviewer | repo root | sandbox placeholder dotfiles could be added by `git add -A` | true | Minor · Unlikely | note: staging is by explicit path |
| 18 | security | `.kiln/work/*/state.json` | links name the old private repo | true | Minor · Likely | note: kept as history; told the owner |
| 19 | security | owner settings | no OS rule protects the decision records | true, pre-existing | Minor · Possible | deferred: doctor prints the owner's fix |
| 20 | edge | `hooks/approval_guard.py:35` | `.channelsmith` in a command with `rm` | maybe-false: `python -m scripts.channelsmith` is not how the CLI runs | Minor · Unlikely | note |
| 21 | reviewer | guard | `python3 -m channelsmith` not denied | true, pre-existing (`-m approval_queue` too) | Minor · Unlikely | deferred |

## Fixed

fixed 1 prose false positive — the guard matches only `from <module> import` and an `import <module>` that ends the statement; test_prose_that_names_the_plugin_passes RED→GREEN, test_importing_the_cli_module_is_denied GREEN, suite 903/903
fixed 2, 3 design doc — history states both renames; tree row realigned
fixed 4 User-Agent — test_the_trend_feeds_see_the_release_version RED→GREEN, suite 903/903
fixed 5 upgrade path — README "Upgrading from channel-manager 0.0.1"
fixed 8 marketplace — test_the_marketplace_lists_the_plugin_from_its_own_repo asserts owner, versions and description, suite 903/903
fixed 10, 12 old-name test — paths, spaced spelling, `-z`, skips without git; a planted leftover in `scripts/brake.py` fails it (checked), suite 903/903
fixed 11 spelling test — covers README, NOTICE, templates and `.claude-plugin/*.json`, and `channelSmith`
fixed 13 NOTICE — names the plugin's own copyright and license

## Rulings

- Ruling: the old-name test keeps reading untracked, non-ignored files — the README, LICENSE and marketplace file are untracked until staged, and a public release must not ship a stray old name — cost if wrong: a local scratch note that names the old plugin fails the suite until it is ignored or removed.

## Deferred

- An OS-level rule for the decision records in the owner's settings (row 19).
- Denying `python3 -m <module>` in the guard (row 21).

## Declined to judge

- Whether the old repo name in past work records should be scrubbed from the public copy: the owner's call.
