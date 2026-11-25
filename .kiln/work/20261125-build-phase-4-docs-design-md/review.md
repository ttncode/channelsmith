# Review — 20261125-build-phase-4-docs-design-md

lenses: reviewer reported, blind-hunter reported, edge-case-hunter reported, verification-gap reported, intent-alignment reported, code-review-specialist reported, security-auditor reported, test-engineer reported

Scope — predicted 0 · actual 15 · 15 beyond prediction (the plan gate was given no predicted list; every file is one the plan's tasks name)

Rules: no rule routed to this change.

## Triage log

Readers: R reviewer, B blind-hunter, E edge-case-hunter, V verification-gap, I intent-alignment, C code-review-specialist, S security-auditor, T test-engineer.

| # | Readers | Location | Finding | Verdict | Grade | Route |
|---|---|---|---|---|---|---|
| 1 | R B E V C T | analyze.write_dropoffs | re-running dropoffs for the same week rewrote the file and wiped filled labels | confirmed (reproduced by C, T) | Important · Likely | fix pass |
| 2 | R B E V C T | analyze.video_section | "Baseline insufficient" / "No duration" sections got a `## ` heading and were never judged again; a new channel's first videos never got drop-offs | confirmed (reproduced) | Important · Likely | fix pass (waiting list) |
| 3 | R B E C T | analyze.pull_curves, dropoffs.median_curve | empty API answer cached as a header-only CSV forever and counted toward the 3-curve baseline | confirmed (reproduced) | Important · Possible | fix pass |
| 4 | R | dropoffs.beat_at | beats timed from the script's planned `time` cells, not the rendered audio | confirmed | Important · Likely | fix pass (beat wav durations) |
| 5 | R E S C | weekly_review.retention_scores, analyze | `video_id` / `idea_id` from publish records named files unchecked (plan constraint) | confirmed | Minor · Unlikely | fix pass |
| 6 | R B E I C | weekly_review.kpis | uploads-by-day-30 counted every upload; past `--week` counted later uploads; `met` False when unknown; 1k views from one week only | confirmed | Minor · Likely | fix pass (day-30 window, week cutoff, met null, lifetime views from own snapshots) |
| 7 | R B E C T | weekly_review | top and bottom overlap with 4–5 videos | confirmed | Minor · Likely | fix pass |
| 8 | T | tiktok_export | spreadsheet export with BOM / blank trailing row refused | confirmed (reproduced) | Important · Likely | fix pass |
| 9 | R B E C T | youtube_analytics.access_token | token without `expiry` → KeyError; client secret without keys sent `client_id=None` | confirmed | Minor · Possible | fix pass |
| 10 | E | analyze | unreadable measure.json aborted the report; record without idea_id → KeyError | confirmed | Minor · Possible | fix pass |
| 11 | E B | weekly_review | blank `relativeRetentionPerformance` cell aborted the review | confirmed | Minor · Possible | fix pass |
| 12 | E | dropoffs.clock_seconds | beat time ranges (`0:00–0:05`) parsed as no time | confirmed | Minor · Possible | fix pass |
| 13 | B | showrunner analyze dropoffs | TikTok channel got a silent empty result | confirmed | Minor · Possible | fix pass |
| 14 | B | weekly_review | learning candidates re-offered every week | confirmed | Minor · Likely | fix pass (skip labels already in learnings.md) |
| 15 | T | write_review | an existing file without the marker was overwritten | confirmed | Minor · Unlikely | fix pass |
| 16 | B | numbers_markdown | top/bottom/outliers printed as raw JSON | confirmed | Minor · Likely | fix pass (tables) |
| 17 | I B R | design.md §8.8 | step 1 still named the Display API, step 2 still called OQ10 open | confirmed | Minor · Likely | fix pass |
| 18 | B | skills/analyze | described a Sunday job that is phase 5 | confirmed | Minor · Likely | fix pass |
| 19 | V T | tests | no label round trip, populated markdown, default week, insufficient branch | confirmed | Important · Likely | fix pass (tests added) |
| 20 | B E | drop_labels | label counts span all weeks | true | Minor | ruling 1 |
| 21 | B I | write_dropoffs | `--week` names the file; contents are every uncovered curve | true | Minor | ruling 2 |
| 22 | E | youtube_analytics | 401 on a cached token not retried; >200 videos not paged | true | Minor · Unlikely | note |
| 23 | I E | dropoffs | static holds not joined: measure.json has no hold positions | true | Minor | deferred |
| 24 | I B | §8.8 step 4 | own top videos into features.csv `source: own` | true | — | deferred (brief) |
| 25 | S | analytics_client | credentials-outside-workspace guard | false — load_channel_profile runs check_credentials | — | dropped |
| 26 | S | analytics retention | own analytics kept indefinitely | true | Minor | no change: §7 already says own-channel analytics are kept under open question 4 |
| 27 | B | review | traffic sources pulled but not shown | true | Minor · Likely | note |
| 28 | all | live API | query shapes (`video,creatorContentType` + `engagedViews`, `youtubeProduct==CORE`) and yutu's scope only exercised on fakes | true | — | declined to judge |
| 29 | T | own_outliers | snapshot → outlier_scores glue monkeypatched in review tests | true | Minor | ruling 3 |

## Fixed

fixed #1 labels wiped on re-run — test_rerunning_dropoffs_keeps_filled_labels RED→GREEN, suite 611/611
fixed #2 waiting videos never judged — test_video_waiting_for_a_baseline_is_analysed_later, test_unreadable_measure_waits RED→GREEN, suite 611/611
fixed #3 empty curves cached and counted — test_empty_curve_is_not_cached, test_median_ignores_empty_curves RED→GREEN, suite 611/611
fixed #4 planned beat timing — test_drops_use_the_rendered_beat_timing RED→GREEN, suite 611/611
fixed #5 unchecked ids — test_bad_ids_and_blank_cells_do_not_break_retention, test_record_without_idea_is_skipped RED→GREEN, suite 611/611
fixed #6 KPI windows — test_kpis_count_only_what_was_due, test_lifetime_views_from_own_snapshots RED→GREEN, suite 611/611
fixed #7 top/bottom overlap — test_top_and_bottom_do_not_overlap RED→GREEN, suite 611/611
fixed #8 spreadsheet export — test_spreadsheet_export_with_bom_and_blank_rows RED→GREEN, suite 611/611
fixed #9 token and client secret — test_token_without_expiry_is_refreshed, test_client_secret_without_keys_names_the_file RED→GREEN, suite 611/611
fixed #10 unreadable measure, missing idea — test_unreadable_measure_waits, test_record_without_idea_is_skipped RED→GREEN, suite 611/611
fixed #11 blank cells — test_bad_ids_and_blank_cells_do_not_break_retention RED→GREEN, suite 611/611
fixed #12 beat time ranges — test_beat_time_ranges_and_rendered_starts RED→GREEN, suite 611/611
fixed #13 TikTok dropoffs — test_dropoffs_on_tiktok_points_to_studio RED→GREEN, suite 611/611
fixed #14 learnings re-offered — test_learnings_already_kept_are_not_offered_again RED→GREEN, suite 611/611
fixed #15 file without marker — test_write_review_keeps_text_of_a_file_without_marker RED→GREEN, suite 611/611
fixed #16 raw JSON rows — test_populated_numbers_show_reasons_and_reach RED→GREEN, suite 611/611
fixed #19 missing coverage — test_rerunning_dropoffs_keeps_filled_labels (label round trip through review), test_populated_numbers_show_reasons_and_reach, test_default_week_is_last_iso_week (passed first: coverage of existing behaviour) RED→GREEN, suite 611/611

## Rulings

- Ruling 1: drop-off label counts span all weeks — a pattern is the point, and learning candidates need 3 videos across weeks; the review heading says "all weeks" — cost if wrong: one week's labels are not shown alone.
- Ruling 2: `analyze dropoffs --week` names the report and fills it with every curve not yet covered — curves arrive 7+ days after go-live, so a week's report is "judged this week", as the skill says — cost if wrong: a reader may expect only videos published that week.
- Ruling 3: `own_outliers` stays monkeypatched in the weekly-review tests; `outlier_scores` is covered in test_metrics and `lifetime_views` reads real snapshots in test_lifetime_views_from_own_snapshots — cost if wrong: the level filter on real snapshots is untested.
- Ruling 4: #17 and #18 are doc-only fixes, checked by the full suite and test_plugin_files.

## Deferred

- #23 static holds in drop-off events: needs hold positions in measure.json (phase 2's `measure events`).
- #24 own top videos into `features.csv` with `source: own`.
- #22 401 retry and paging beyond 200 videos.
- #27 traffic sources in the review markdown.

## Declined to judge

- #28 whether the live Analytics API accepts the yutu `youtube` scope and these query shapes: needs the owner's channel; the first `analyze pull` shows it, and its error names the fix.
- §9 phase 4 "done when" (a review and drop-off report from real data): needs the owner's channel.
