# Rename to channel-manager Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: use kiln-implement to work this plan task by task. Steps use checkbox (`- [ ]`) syntax, and a checked box is a claim kiln re-checks rather than believes.

**Goal:** Every name the owner or the agent sees says `channel-manager`.

**Architecture:** A mechanical rename: text `showrunner` → `channel-manager`, Python identifiers and the CLI file → `channel_manager`, env var → `CHANNEL_MANAGER_AUTOPILOT`.

**Tech Stack:** Python 3.11+, pytest, ruff.

**Spec:** brief `.kiln/work/20261128-rename-plugin-showrunner-channel-manager/brief.md`.

## Global Constraints

- Plugin name `channel-manager`; CLI file `scripts/channel_manager.py`; workspace state `.channel-manager/`; default credentials `~/.config/channel-manager/<channel-id>/`.
- Behaviour is unchanged apart from names.

## Risk flags

- public-api: the CLI file, the workspace state directory and the env var are renamed.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| New workspace | `init --root …` | `.channel-manager/config.yaml`; credentials `~/.config/channel-manager/<id>/` | — |
| Hook guard | edit under `.channel-manager/brake` | denied | — |
| Old workspace | only `.showrunner/config.yaml` | not found as a workspace | the existing "no workspace" error |
| Manifest | `plugin.json` | name `channel-manager` | — |
| No leftover | `git grep -i showrunner` outside `.kiln/` and the design's history note | nothing | — |

## Review Focus

- A leftover old name in an owner-facing message: covered by the "No leftover" row (a test greps the tree).
- Autopilot's cron line names the new CLI file: the existing autopilot tests assert the line.

---

### Task 1: rename

**Files:**
- Rename: `scripts/showrunner.py` → `scripts/channel_manager.py`
- Modify: every tracked file that holds the name, outside `.kiln/`; `uv.lock` by `uv lock`
- Test: `tests/test_plugin_manifest.py` (name), `tests/test_plugin_files.py` (no leftover), existing suite

**Acceptance:** the matrix rows hold; suite and ruff pass.
**Verification:** `.venv/bin/python -m pytest -q -p no:cacheprovider` → all pass.
**Depends on:** none · **Size:** M

- [ ] **Step 1: Write the tests** (manifest name, no leftover). Expected: FAIL.
- [ ] **Step 2: Rename.**
- [ ] **Step 3: Run suite and ruff.** Expected: PASS.
