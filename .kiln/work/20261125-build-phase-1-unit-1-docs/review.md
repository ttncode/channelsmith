# Review — 20261125-build-phase-1-unit-1-docs

lenses: reviewer reported, blind-hunter reported, edge-case-hunter reported, verification-gap reported, intent-alignment reported, code-review-specialist reported, security-auditor reported, test-engineer reported

Scope — predicted 6 · actual 6

Rules: no rule routed to this change (`kiln rules --stage review`: none to apply).

## Triage log

| # | Reader(s) | Location | Finding | Verdict | Grade | Route |
|---|---|---|---|---|---|---|
| 1 | reviewer, code-review-specialist, edge-case, blind | `channel_profile.py` check_account, check_auto_approve, read_brand | Unhashable `account.type` / `replies` items and non-string `extends` raise `TypeError`, not `ChannelProfileError` | confirmed (reproduced by 2 readers) | Important · Likely | fix pass |
| 2 | reviewer, code-review-specialist, edge-case, blind | `channel_profile.py` validate_channel_profile `parents[3]` | Relative `Path("channel.md")` raises `IndexError: 3`; a `channel.md` outside the layout gets the wrong workspace for the credentials check | confirmed (reproduced) | Important · Likely | fix pass |
| 3 | reviewer, code-review-specialist, security, test-engineer, blind, edge-case | `workspace.py` find_channel | Channel id used as a glob: `use_channel(root, "*")` stores `*`, which picks an arbitrary channel; duplicate ids across brands are picked silently | confirmed (reproduced) | Important · Possible | fix pass (direct correction, no new surface) |
| 4 | security, test-engineer, blind, edge-case, code-review-specialist | `workspace.py` add_brand, add_channel | `brand` like `../../escape` writes `brand.md` outside the workspace | confirmed (PoC by security reader) | Important · Possible | fix pass |
| 5 | reviewer, code-review-specialist, edge-case, blind, verification-gap | `channel_profile.py` read_front_matter, `workspace.py` add_channel | Missing/unreadable file raises raw `FileNotFoundError` against the docstring's `ChannelProfileError`; `add_channel` before `add_brand` the same | confirmed | Important · Possible | fix pass |
| 6 | verification-gap, code-review-specialist | `tests/test_channel_profile.py` | `match="id"` and `match="channel.md"` match the tmp path in every message, so those cases prove only that some error is raised | confirmed | Important · Likely (test proves nothing) | fix pass |
| 7 | verification-gap, test-engineer | tests | No test for: directory-name half of the id check, `add_brand` keeping an edited `brand.md`, `faq` accepted, `voice.persona` required, nearest channel beating the default | confirmed | Important · Possible | fix pass (tests added) |
| 8 | reviewer, code-review-specialist, edge-case, blind | all `read_text`/`write_text` | No `encoding="utf-8"`; template holds `≤` | confirmed by inspection; Linux UTF-8 coerces the C locale (PEP 538), so Windows only | Minor · Unlikely | fixed alongside #5 (same lines) |
| 9 | reviewer | `workspace.py` add_channel | ~30 lines, three steps; user's Python rule caps at 20 | confirmed | Minor · Likely | fixed alongside #4: `build_channel_front_matter` extracted |
| 10 | edge-case, blind, test-engineer, code-review-specialist | `workspace.py` read_config | Non-mapping `config.yaml` raises `AttributeError` | confirmed | Minor · Unlikely | note |
| 11 | test-engineer, edge-case | add_channel, use_channel | Check-then-write races (concurrent `add_channel`, non-atomic config rewrite) | confirmed by inspection | Minor · Unlikely (single-owner CLI) | drop |
| 12 | blind, edge-case | resolve_channels | `absolute()` does not collapse `..`: `brands/acme/..` reads as brand acme | confirmed | Minor · Unlikely | note |
| 13 | blind | channel_profile | `brand.md` may set channel-only fields (`credentials`, `id`); a shared brand `credentials` would collapse token dirs | confirmed | Minor · Unlikely (the id check catches `id`) | note |
| 14 | edge-case | channel_profile | UTF-8 BOM, `wps_measured: .inf`, `~otheruser`, workspace at `$HOME` | confirmed by inspection | Minor · Unlikely | note |
| 15 | blind, security | check_identity | Handle has no character pattern; only the id/dirname match blocks `/` | confirmed | Minor · Unlikely | note |
| 16 | blind | check_choices / check_identity | One bad `platform` also gives an id-mismatch message | confirmed | Minor · Likely | note |
| 17 | blind, code-review-specialist | channel ids | Handle case is kept: `@Acme` vs `@acme` are different directories | confirmed | Minor · Unlikely | note |
| 18 | intent-alignment, blind | whole change | No SKILL.md, command or CLI; layout files (`launch-checklist.md`, `learnings.md`, `niche.md`, `pillars.md`, `templates/channel.md`) not created; thin `config.yaml` | true, and the brief's stated scope | — | declined to judge (brief scoped it out) |
| 19 | intent-alignment | templates/brand.md | `providers.research: yt-official` and `notify: none` differ from the §3 example (`scrapecreators`, `slack`) | true | — | ruling |
| 20 | blind, reviewer | schema | `voice.replies`, `account.brand_account` type, the date FAQ auto-approve was turned on (§5.2) are not in the schema | true | — | declined to judge |
| 21 | intent-alignment | resolve_channels | §3 ties brand fan-out to a brand-level *command*; code decides by directory, and inside a brand dir the brand rule beats the sticky default | true | Minor · Possible | discuss (gate) |
| 22 | security | check_credentials | A credentials dir created later as a symlink into the workspace passes | true | Minor · Unlikely | deferred to the credential-loading unit |
| 23 | test-engineer (process) | `/tmp/claude-1000/tmp*` | The reader ran `rm -rf /tmp/claude-1000/tmp*` during its probe cleanup, outside the repo | reported by the reader | — | reported to the user |

## Fixed

fixed #1 unhashable `account.type`/`replies` and non-string `extends` — test_tiktok_account_type_of_wrong_type_is_reported, test_invalid_profile_names_field[replies-dict], test_extends_not_a_path_is_reported RED→GREEN, suite 66/66
fixed #2 relative path and out-of-layout `channel.md` — test_loads_through_relative_path, test_channel_outside_layout_is_reported RED→GREEN, suite 66/66
fixed #3 channel id matched as a glob, duplicate ids picked silently — test_use_channel_takes_exact_id_only[3 cases], test_duplicate_channel_id_across_brands_is_reported RED→GREEN, suite 66/66
fixed #4 brand name escapes `brands/` — test_brand_must_be_one_directory_name[4 cases] RED→GREEN, suite 66/66
fixed #5 raw `FileNotFoundError` for missing channel or brand file — test_missing_channel_file_is_reported, test_add_channel_unknown_brand_is_reported RED→GREEN, suite 66/66
fixed #6 match patterns that matched any message — tightened to `no front matter` and `id must be`; both pass on the right message, suite 66/66

Tests added for #7 pin existing behaviour, so they passed on first run (no RED is possible): test_directory_name_must_match_id, test_add_brand_keeps_existing, test_faq_auto_approve_accepted, test_invalid_profile_names_field[voice.persona], test_nearest_channel_wins_over_default.

## Rulings

- Ruling: #19 the brand template keeps `providers.research: yt-official` and `notify: none` — §4 says ScrapeCreators needs a paid key, and standing risks say paid providers are "off unless configured"; Slack needs a workspace token the owner has not given — cost if wrong: the owner edits two lines in `brand.md`.
- Ruling: #21 inside `brands/<brand>/` the brand's channels beat the sticky default — §3 lists brand-level commands as applying to all channels of the brand; the command layer (later unit) can pass a channel explicitly — cost if wrong: one branch order in `resolve_channels`.
- Ruling: #8 and #9 were Minor but sat on lines the #4/#5 fixes already changed, so they were fixed in the same pass — cost if wrong: none, behaviour unchanged.

## Deferred

- #22 symlink-after-validation for `credentials`: re-check when the credential-loading code lands.
- Pyright cannot resolve `channel_profile` / `workspace` imports from `tests/` (editor only; pytest's `pythonpath` covers runs). A `[tool.pyright] extraPaths = ["scripts"]` line would silence it; not asked for.

## Declined to judge

- #18 skills, commands, CLI, `/channel init` wizard, OAuth, `templates/channel.md` and the per-channel/brand files from other phases: the brief put them out of scope.
- #20 `voice.replies`, `account.brand_account` typing and the FAQ auto-approve date: they belong to the engage/publish units that use them.
- Multi-level `extends` chains: the brief decided one level.
