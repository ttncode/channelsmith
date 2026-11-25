# Ledger — 20261125-build-phase-1-remainder-docs-design

Baseline: verify full green (lint 0, unit 0, 66 tests).
Pre-flight: Task 2 and 5 consume Task 1 `read_snapshots`/`make_record`; Task 6 consumes Task 4 `list_pending` and Task 5 `usage`/`read_api_key`; Task 7 consumes all; names match Produces.
Tests run with `.venv/bin/python -m pytest` (uv cache read-only in sandbox).
Task 1: complete (verify full --task 1/8 green).
Task 2: Ruling: fixture snapshots are built in a pytest fixture and written to JSONL under tmp_path, not committed files — the fixture is code, readable next to the asserts — cost if wrong: move into tests/fixtures/.
Task 2: Ruling: added [tool.pyright] extraPaths for scripts and providers — editor errors on every new test file — cost if wrong: drop 2 lines.
Task 2: complete (verify full --task 2/8 green; first attempt failed lint, fixed).
Task 3: complete (verify full --task 3/8 green).
Task 4: complete (verify full --task 4/8 green). Ruling: Tasks 3 and 4 written in one RED/GREEN round — independent modules, no shared code — cost if wrong: none.
Task 5: complete (verify full --task 5/8 green).
Task 6: complete (verify full --task 6/8 green).
Task 7: Ruling: `status` and `doctor` return {"channels": [...]} for every resolved channel, and `queue list --all` covers the workspace — /channel approve shows everything pending in one list (5.1) — cost if wrong: callers unwrap one level.
Task 7: complete (verify full --task 7/8 green; subprocess smoke run from /tmp: exit 0 and exit 2 as designed).
Task 8: Ruling: skills and the command call the CLI through `uv run --quiet --project "${CLAUDE_PLUGIN_ROOT}" python …` — system python3 may lack pyyaml; uv reads pyproject deps — cost if wrong: one line per Markdown file.
Task 8: complete (verify full --task 8/8 green; `uv run --project` smoke from /tmp exit 0).
Review: 9 readers reported; fix pass fixed #1–#32 (review.md); suite 219/219, verify full green.
