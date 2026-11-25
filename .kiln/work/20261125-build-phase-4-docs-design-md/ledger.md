# Ledger — phase 4

Pre-flight: Task 4 consumes Task 2 (drop label files written by Task 5 dropoffs md) and Task 3 (rewards_share); Task 5 consumes 1–4. No conflicts.
Ruling: work base is ef4224e (phase 3 commit) not merge 56ae023 — kiln open ran before main was fetched; trees are identical, so ranges are unaffected — cost if wrong: none.
No CI config in this repo; ci-cd practice read, nothing applies.
Task 2: Ruling: median_curve returns {ratio: median} instead of list[float] — curves of different lengths align by ratio, not position — cost if wrong: none, Task 4/5 consume the dict.
Task 1: complete (tests: kiln verify full → exit 0)
Task 2: complete (tests: kiln verify full → exit 0)
Task 3: complete (tests: kiln verify full → exit 0)
Task 4: Ruling: "a video with 1k+ views" reads the week's per-video views, not lifetime views — the Analytics pull is per week — cost if wrong: an older video that crossed 1k earlier reads as not met that week.
Task 4: Ruling: own_outliers is monkeypatched in weekly_review tests; outlier_scores itself is covered by test_metrics — cost if wrong: the snapshot-reading glue is covered only by the CLI test in Task 5.
Task 4: complete (tests: kiln verify full → exit 0)
Task 5: Ruling: pull/dropoffs logic lives in a new scripts/analyze.py, CLI handlers in showrunner.py stay thin; CLI tests appended to tests/test_cli.py (a separate file needed a noqa'd fixture import) — cost if wrong: none.
Task 5: Ruling: design.md §8.8 step 1 now says CTR/impressions are Reporting-API-only and not pulled — the Analytics API has no such metric — cost if wrong: the review lacks CTR until the Reporting API is built.
Task 5: complete (tests: kiln verify full → exit 0)
