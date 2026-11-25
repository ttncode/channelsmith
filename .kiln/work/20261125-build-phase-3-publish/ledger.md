# Ledger — 20261125-build-phase-3-publish

Baseline: verify full green (414 tests).
Pre-flight: Task 6 consumes Task 2 add_item/set_outcome/items, Task 3 read_package, Task 4 upload_video, Task 5 write_package/TikTokClient; Task 7 consumes Task 4 yutu_env; names match.
Task 1: complete (verify full --task 1/8 green; hooks smoke-run as subprocesses: deny on mismatch, no output on match).
Task 2: complete (verify full --task 2/8 green).
Task 2: complete (verify full --task 2/8 green; first run failed ruff format on the new test, formatted).
Task 3: complete (verify full --task 3/8 green). Ruling: `expect()` keeps ValueError for bad owner input under ruff TRY004 — cost if wrong: none.
Task 4: complete (verify full --task 4/8 green). Ruling: run_tool gained `env`; default_runner closes stdin so yutu's browser fallback fails fast — cost if wrong: none for non-interactive tools.
Task 5: complete (verify full --task 5/8 green; package test ran with real ffmpeg).
Task 6: complete (verify full --task 6/8 green). Ruling: approve_by_batch marks a pending item approved from an owner-approved batch (answer and batch path copied) — the batch decision itself went through queue decide — cost if wrong: none.
Task 7: complete (verify full --task 7/8 green). Ruling: `youtube.oauth_testing` defaults to true, so doctor asks for a new sign-in every 7 days until the owner marks the app verified — cost if wrong: one weekly prompt.
Task 8: complete (verify full --task 8/8 green).
