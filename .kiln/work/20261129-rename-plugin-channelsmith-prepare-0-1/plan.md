# channelsmith 0.1.0 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: use kiln-implement to work this plan task by task. Steps use checkbox (`- [ ]`) syntax, and a checked box is a claim kiln re-checks rather than believes.

**Goal:** the plugin is called channelsmith everywhere and passes `claude plugin validate . --strict` with a README, an MIT LICENSE, an author and a marketplace file.

**Architecture:** a mechanical rename (`git mv` plus whole-word replacement outside `.kiln/work/`), then release files.

**Tech Stack:** sed, uv, pytest, `claude plugin validate`.

**Spec:** brief `.kiln/work/20261129-rename-plugin-channelsmith-prepare-0-1/brief.md`.

## Global Constraints

- `channel-manager` → `channelsmith`, `channel_manager` → `channelsmith`, `CHANNEL_MANAGER` → `CHANNELSMITH`; `.kiln/work/` untouched.
- Version 0.1.0 in `plugin.json` and `pyproject.toml`; `uv.lock` regenerated.

## Risk flags

- public-api: the CLI path, the state folder, the config folder and an env var are renamed.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Old name | any tracked file outside `.kiln/work/` | no `channel-manager`, `channel_manager` or `CHANNEL_MANAGER` | pytest fails |
| Manifest | `plugin.json` | name `channelsmith`, version 0.1.0, author, license MIT | pytest fails |
| Validate | `claude plugin validate . --strict` | passes | — |
| Guard | `python3 -c 'from channelsmith import social_client'` | denied | — |
| CLI | `uv run … scripts/channelsmith.py doctor` in the owner's workspace | runs, reads `.channelsmith/` | — |

## Review Focus

- A path the code builds from the old name (a state or config folder) that tests do not exercise.
- The approval guard still allowing the plugin's own CLI and refusing imports of the renamed module.

---

### Task 1: rename, release files, owner's workspace

**Files:**
- Rename: `scripts/channel_manager.py` → `scripts/channelsmith.py`
- Modify: every tracked file outside `.kiln/work/` that names the old spellings; `uv.lock`
- Create: `README.md`, `LICENSE`, `.claude-plugin/marketplace.json`
- Test: `tests/test_plugin_manifest.py`

**Acceptance:** every matrix row holds.
**Verification:** `.venv/bin/python -m pytest -q -p no:cacheprovider` → all pass; `claude plugin validate . --strict` → passes.
**Depends on:** none · **Size:** L

- [ ] **Step 1: Write the manifest and no-old-name tests.** Expected: FAIL.
- [ ] **Step 2: Rename and write the release files.**
- [ ] **Step 3: Run the suite and the validator; move the owner's state folder; run doctor there.** Expected: PASS.
