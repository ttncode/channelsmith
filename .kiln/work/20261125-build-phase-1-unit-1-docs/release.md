# 20261125-build-phase-1-unit-1-docs — workspace layout and channel profile

## Change
- Added: a Python library that creates the channels workspace (config, brand, channel directories), loads and validates a channel's profile with what it inherits from its brand, and finds the active channel from the current directory or the sticky default.

## Before release
- [x] `kiln verify --phase full`: lint exit 0, unit exit 0, 66 tests passed (checked)
- [x] The change carries no migration and reads no new environment value; it adds `pythonpath = ["scripts"]` to pytest's settings in `pyproject.toml` (checked)
- [x] No dependency added: only `pyyaml`, already in `pyproject.toml` (checked)

## Release steps
1. Merge the pull request. No skill or command calls this code yet, so nothing else changes for the owner.

## After release
- [ ] On `main`, `uv run --group dev pytest -q` passes (confirm)

## Rollback
- Trigger: the suite fails on `main` after the merge.
- Steps: revert the merge commit with `git revert -m 1 <merge sha>`.
- Time: one revert commit; nothing outside the repository holds state from this change.
