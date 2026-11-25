# Review — 20261125-build-phase-1-remainder-docs-design

lenses: reviewer reported, blind-hunter reported, edge-case-hunter reported, verification-gap reported, intent-alignment reported, code-review-specialist reported, security-auditor reported, test-engineer reported, performance reported

Scope — predicted 32 · actual 33 · ⚠ 1 beyond prediction (`scripts/channel_profile.py`: `credentials_dir` helper added so doctor and the CLI resolve credentials the way validation does)

Rules: no rule routed to this change.

## Triage log

Readers: R reviewer, B blind-hunter, E edge-case-hunter, V verification-gap, I intent-alignment, C code-review-specialist, S security-auditor, T test-engineer, P performance.

| # | Readers | Location | Finding | Verdict | Grade | Route |
|---|---|---|---|---|---|---|
| 1 | R C B I | showrunner.py, research-trends SKILL | VPH, VSR, likes/1k, bought flag, cadence and trend stage unreachable from the CLI; skills told the LLM to derive them (principle 5) | confirmed (grep) | Important · Likely | fix pass |
| 2 | R C B | run_search_youtube | discovery prints no handle, subscribers or upload count, which §1/§2 and `competitors.yaml` need | confirmed | Important · Likely | fix pass |
| 3 | R C B T E | providers/manual.py, snapshot.make_record | bad/naive `published_at`, negative or empty values import, then break `outliers` for 30 days; short row raises TypeError | confirmed (reproduced by 3 readers) | Important · Likely | fix pass |
| 4 | R E B | approval_queue.decide | approving an item with options and no choice records no niche | confirmed (reproduced) | Important · Likely | fix pass |
| 5 | R | showrunner.py `PEER_UPLOADS = 30` | pool is 30 uploads of any format, not 30 of the same format | confirmed (reproduced) | Important · Likely | fix pass |
| 6 | R B I | channel-launch P0, templates/niche.md | P0 asks for outliers before H5 makes snapshots possible; outliers.csv lacks subscribers | confirmed | Important · Likely | fix pass |
| 7 | C P E T B | run_snapshot_youtube | one failing handle drops every record already fetched | confirmed | Important · Possible | fix pass |
| 8 | C B I V | snapshot handlers vs §7 | retention left to the LLM remembering | confirmed | Important · Possible | fix pass |
| 9 | C B E T R | KNOWN_ERRORS | FileNotFoundError, YAMLError, TypeError print tracebacks, breaking the JSON contract | confirmed (reproduced) | Important · Likely | fix pass |
| 10 | E C R B | fetch_json, reach_url | TimeoutError / ConnectionResetError / SSL errors escape | confirmed | Important · Possible | fix pass |
| 11 | E C R B | YouTubeReader.get | quota not logged on failed calls; no refusal at 10,000 units | confirmed | Minor · Possible | fix pass (same function as #10) |
| 12 | S E | doctor.run_checks, showrunner.youtube_reader | relative `credentials` resolved from cwd at use, from channel dir at validation | confirmed | Important · Unlikely (default is absolute) | fix pass (direct correction, one helper) |
| 13 | S C | doctor | key file mode never checked though the fix says chmod 600 | confirmed | Minor · Possible | fix pass |
| 14 | B | doctor youtube-quota | spent search bucket fails the whole quota check and stops `/channel next` | confirmed | Minor · Likely | fix pass (split into two checks) |
| 15 | T E | retention.file_date | invalid date prefix (2026-13-45) aborts the whole purge | confirmed (reproduced) | Important · Unlikely | fix pass |
| 16 | E C R | retention CLI | local `date.today()` vs UTC file names | confirmed | Minor · Possible | fix pass |
| 17 | E R C | metrics.views_at_age | duplicate observation ages → ZeroDivisionError | confirmed | Minor · Possible | fix pass |
| 18 | C R B | score_video | `age_matched: exact` on rows with no score | confirmed | Minor · Likely | fix pass |
| 19 | E C | cadence | future (scheduled) uploads counted | confirmed | Minor · Possible | fix pass |
| 20 | E C R | channel_status.launch_phase | phase not checked against P0–P5 | confirmed | Minor · Possible | fix pass |
| 21 | B | /channel approve | `edit <n>` had no way to save the edit; no origin to route decisions | confirmed | Important · Likely | fix pass (`queue edit`, `--origin`) |
| 22 | S | approval_queue.decide | any YAML path accepted | confirmed | Minor · Unlikely | fix pass (must be in `queue/`) |
| 23 | E | read_item | non-mapping or broken queue YAML → AttributeError | confirmed | Minor · Unlikely | fix pass |
| 24 | E | showrunner `--own` | TikTok handle sent to YouTube | confirmed | Minor · Possible | fix pass |
| 25 | E C | approved_competitors | non-list or entries without handle → AttributeError / bare `'handle'` | confirmed | Minor · Possible | fix pass |
| 26 | V T | tests | no CLI test for `snapshot youtube`, `search youtube`, competitor filter, `--own`; no subprocess test; env-key, zero-median, 30-peer window, quota-fail untested | confirmed | Important · Likely (core flows) | fix pass (tests added) |
| 27 | B | /channel research from brand dir | single-channel commands exit 2 | confirmed | Minor · Likely | fix pass (command text: loop per channel) |
| 28 | B | init vs P2 | init required doctor green before P0, P2 owns credentials | confirmed | Minor · Likely | fix pass (command text) |
| 29 | R | trend_score `weights=WEIGHTS` | mutable default against the user's Python rule | confirmed | Minor · Likely | fix pass |
| 30 | R | metrics `86_400` | magic number | confirmed | Minor · Likely | fix pass |
| 31 | T | metrics line 63 | dead branch after the pairwise loop | confirmed | Minor | fix pass (removed) |
| 32 | T | slugify | trailing `-` after the 60-char cut; non-Latin titles become `item` | confirmed | Minor · Possible | fixed trailing `-`; non-Latin noted |
| 33 | S | queue decide | an agent that read injected platform text could run `queue decide … approve` itself (LLM01/LLM06) | confirmed, prompt-enforced only | Important · Unlikely in phase 1 (decisions only) | ruling + deferred to phase 3 |
| 34 | E | quota | `search.list` costs 100 data units | false: design §6.1 — since 2026-06-01 `search.list` has its own bucket, 1 unit per call | — | dropped |
| 35 | P | outlier_scores | O(V²) per channel; 2.2 s at 100 competitors | confirmed (benchmarked) | Minor · Unlikely | note |
| 36 | B C | providers ↔ scripts imports | mutual import relies on both on sys.path | confirmed | Minor · Unlikely | note |
| 37 | B C R | manual `channel_id` fallback | handle vs `UC…` id splits one channel into two peer pools | confirmed | Minor · Possible | note |
| 38 | I B | init/doctor/next vs §5.1 | no OAuth token health check, no yutu/companion-plugin check, no "last runs" | true | — | deferred: OAuth and yutu are phase 3 |
| 39 | I B | research-trends | trendspyg, last30days, brand-name-checker are named but not checked | true | Minor · Possible | note (skills say "when installed") |
| 40 | B | §8.2 step 4 | `commentThreads.list` for outliers missing | true | Minor · Possible | deferred to phase 5 (engage reads comments) |
| 41 | T C | concurrency | check-then-write races in `unique_path`, `decide`, appends | true | Minor · Unlikely (single owner) | drop |
| 42 | I | §9 "fixture snapshots" | fixtures built in code, not committed files | true | — | ruling (ledger Task 2) |
| 43 | I | §9 done-when first half | owner must run a real channel to P2 | true | — | declined to judge: needs the owner |

## Fixed

fixed #1 metrics unreachable — test_outlier_rows_carry_rates_and_channel, test_outlier_vph_from_latest_pair, test_trend_score_computes_stage_from_vph, test_outliers_report_cadence RED→GREEN, suite 219/219
fixed #2 discovery without handle/subscribers/uploads — test_search_youtube_ranks_and_enriches, test_channels_by_ids_gives_handles_and_counts RED→GREEN, suite 219/219
fixed #3 bad manual rows — test_published_at_needs_timezone, test_published_at_normalised_to_utc_z, test_negative_count_rejected, test_bad_row_names_its_row[4 cases] RED→GREEN, suite 219/219
fixed #4 approve without choice — test_approve_with_options_needs_a_choice RED→GREEN, suite 219/219
fixed #5 30-upload pool — UPLOADS_PER_SNAPSHOT = 100; test_outlier_uses_30_most_recent_peers RED→GREEN, suite 219/219
fixed #6 P0 order and subscribers — outliers.csv gains channel_handle and subscribers (test_outliers_csv_header RED→GREEN); channel-launch P0 rewritten, suite 219/219
fixed #7 one bad handle loses the run — test_snapshot_youtube_only_approved_and_survives_a_bad_handle RED→GREEN, suite 219/219
fixed #8 retention on every snapshot — same test asserts `deleted`, RED→GREEN, suite 219/219
fixed #9 tracebacks instead of JSON — test_missing_body_file_exit_2, test_competitors_file_must_be_a_list_of_handles RED→GREEN, suite 219/219
fixed #10 network errors escape — test_network_failures_become_provider_errors[3 cases] RED→GREEN, suite 219/219
fixed #11 quota on failure and at 10,000 — test_failed_call_still_logs_quota, test_spent_daily_units_refuse_before_calling RED→GREEN, suite 219/219
fixed #12 relative credentials — test_relative_credentials_resolve_from_channel_dir RED→GREEN, suite 219/219
fixed #13 key file mode — test_readable_key_file_fails RED→GREEN, suite 219/219
fixed #14 one quota check for two buckets — test_spent_daily_units_fail_quota, test_spent_searches_fail_only_the_search_check RED→GREEN, suite 219/219
fixed #15 invalid date prefix — test_invalid_date_prefix_falls_back_to_mtime RED→GREEN, suite 219/219
fixed #17 duplicate ages — test_views_at_age_duplicate_ages, suite 219/219 (passed on first run: the duplicate pair was skipped by the old loop for this input; the guard now covers the equal-age-equal-query case)
fixed #18 age_matched without score — test_few_peers_has_no_age_match RED→GREEN, suite 219/219
fixed #19 future uploads in cadence — test_cadence_ignores_future_uploads RED→GREEN, suite 219/219
fixed #20 unknown phase — test_unknown_phase_rejected RED→GREEN, suite 219/219
fixed #21 edit and origin — test_edit_body_of_pending_item, test_edit_decided_item_refused, test_origin_recorded, test_queue_edit_and_origin RED→GREEN, suite 219/219
fixed #22 decide outside queue/ — test_decide_outside_a_queue_dir_refused RED→GREEN, suite 219/219
fixed #23 malformed queue item — test_malformed_item_named RED→GREEN, suite 219/219
fixed #24 `--own` on TikTok — test_snapshot_youtube_own_refused_on_tiktok RED→GREEN, suite 219/219
fixed #25 competitors.yaml shape — test_competitors_file_must_be_a_list_of_handles RED→GREEN, suite 219/219
fixed #26 coverage gaps — test_script_runs_as_a_subprocess, test_snapshot_youtube_own_goes_to_analytics, test_key_from_environment_wins, test_outlier_zero_median, test_snapshot_youtube_without_competitors_names_h5 added; behaviour already held, so they passed first time; suite 219/219
fixed #29 mutable default weights — test_weights_can_be_tuned, suite 219/219

#16, #27, #28, #30, #31, #32 were changed on lines the fixes above already touched (UTC date, command text, constant, dead branch, slug rstrip); suite 219/219.

## Rulings

- Ruling: #33 approval of a queue item stays prompt-enforced in phase 1 — the command now says only the owner's own answer in the conversation approves an item, and `decide` refuses files outside `queue/`; phase 1 queues only decisions (niche, brand, competitors), nothing public — cost if wrong: a wrongly approved competitor list or niche, reversible by editing the files.
- Ruling: #42 snapshot fixtures are built in code and round-tripped through JSONL — readable next to the asserts — cost if wrong: move them to `tests/fixtures/`.
- Ruling: #1 velocity V and the other three trend inputs are still rated 0–1 by the LLM from printed numbers, as §8.3 defines them as ratings; the stage is now computed — cost if wrong: add a velocity normaliser later.

## Deferred

- #33 code-enforced owner approval (a hook that checks the owner's latest message, or a terminal confirmation) before the phase 3 `publish` kind is used.
- #38 OAuth token health check and yutu check: phase 3, where OAuth and yutu arrive.
- #40 `commentThreads.list` for outliers: phase 5 (`engage`).

## Declined to judge

- #43 the first half of §9 phase 1 "done when" (a real channel reaching P2 with real `niche.md` and `brand.md`) needs the owner to run the plugin with a real API key.
- Whether `${CLAUDE_PLUGIN_ROOT}` expands inside fenced code blocks of command and skill bodies: the docs say "anywhere in the Markdown body"; not verified live.
- Linear scaling from (0, 0) for peers first seen older than the video: the brief's method, labelled `estimated`.
