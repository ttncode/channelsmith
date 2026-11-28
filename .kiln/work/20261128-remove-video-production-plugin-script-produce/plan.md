# Remove video production Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: use kiln-implement to work this plan task by task. Steps use checkbox (`- [ ]`) syntax, and a checked box is a claim kiln re-checks rather than believes.

**Goal:** The plugin manages, researches, publishes and engages; it no longer writes scripts or renders video.

**Architecture:** Delete the production modules, skills and tests. `publish` takes an owner-supplied `videos/<id>/video.mp4` and records its length; `analyze` reads format and length from the publish record.

**Tech Stack:** Python 3.11+, pytest, ruff, ffprobe.

**Spec:** brief `.kiln/work/20261128-remove-video-production-plugin-script-produce/brief.md`; `docs/design.md` is rewritten by task 3.

## Global Constraints

- A video of 180 s or less is a Short (`metrics.video_format`).
- Approval rules are unchanged: only `confirmed_by: terminal` decisions count.
- Commands stay argv lists through `tools.run_tool`.

## Risk flags

- public-api: CLI commands `lint`, `listen`, `make`, `voice`, `qc`, `review-check`, `chapters` go; the workspace path of a video changes.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Queue a supplied video | `videos/<id>/video.mp4` + valid `package.yaml` | pending publish item with `duration_s`; no lint or QC file needed | — |
| Video missing | no `video.mp4` | — | ValueError naming the path |
| Published record | item published | record carries `duration_s` | — |
| Curve of a long video | record `duration_s` 600, live 7+ days | curve pulled | — |
| Curve of a Short | record `duration_s` 45 | skipped: short | — |
| Record without length | no `duration_s` | skipped: no length in its publish record | — |
| Drop-off line | drop at ratio 0.2 of 600 s | `- 2:00 — fell … vs median …` | — |
| Old profile | `voice.tts`, `voice.wps_measured`, `providers.local_measure` present | loads without a problem | — |
| Idea status | `ready` / `produced` | accepted / ValueError | — |

## Review Focus

- A record written before this change has no `duration_s`: covered by the "Record without length" row.
- `ffprobe` missing at queue time: ToolError from `run_tool`, the existing behaviour for a missing tool.

---

### Task 1: publish and analyze work without production files

**Files:**
- Modify: `scripts/publish.py`, `scripts/analyze.py`, `scripts/dropoffs.py`, `scripts/package.py`, `scripts/ideas.py`, `scripts/channel_profile.py`, `scripts/workspace.py`
- Test: `tests/test_publish.py`, `tests/test_analyze.py` (in `test_weekly_review.py`/`test_dropoffs.py` where they live), `tests/test_package.py`, `tests/test_ideas.py`, `tests/test_channel_profile.py`, `tests/test_workspace.py`

**Acceptance:** every matrix row has a passing test.
**Verification:** `.venv/bin/python -m pytest -q -p no:cacheprovider` → all pass.
**Depends on:** none · **Size:** L

**Interfaces:**
- Produces: `publish.queue_publish(channel_md, idea_id, *, now, retry=False, runner=None)` with payload keys `idea_id, platform, video, sha256, duration_s, package`; `dropoffs.find_dropoffs(curve, baseline, *, duration_s)`; publish record key `duration_s`.

- [ ] **Step 1: Write the tests** for the matrix rows. Expected: FAIL.
- [ ] **Step 2: Implement.** `check_gates` becomes a check that the video exists; `post` passes `duration_s` into the record details.
- [ ] **Step 3: Run the suite.** Expected: PASS.

### Task 2: delete production code

**Files:**
- Delete: `scripts/{produce,speech,tts_chatterbox,measure_render,qc_pacing,review_check,script_lint,script_format}.py`, their tests, `skills/{script,produce,qc}`, `agents/qc-reviewer.md`, `templates/script.md`
- Modify: `scripts/showrunner.py` (commands and imports), `scripts/tools.py` (whisperx and hyperframes helpers), `scripts/doctor.py` (render tools), `tests/test_cli.py`, `tests/test_doctor.py`, `tests/test_tools.py`, `tests/test_plugin_files.py`

**Acceptance:** `grep -rn "produce\|whisperx\|hyperframes\|script_lint\|qc_pacing" scripts tests hooks` finds nothing but research wording; suite and ruff pass.
**Verification:** `.venv/bin/python -m pytest -q -p no:cacheprovider` and `.venv/bin/ruff check .` → pass.
**Depends on:** 1 · **Size:** L

- [ ] **Step 1: Delete and unwire.**
- [ ] **Step 2: Run suite and ruff.** Expected: PASS.

### Task 3: docs and skills say what the plugin does now

**Files:**
- Modify: `docs/design.md`, `commands/channel.md`, `skills/{channel-launch,ideate-plan,package,publish,analyze,autopilot,channel-profile}/SKILL.md`, `templates/*.md`, `.claude-plugin/plugin.json`, `pyproject.toml`

**Acceptance:** no skill or doc tells the agent to script, voice, render or QC a video; design §1 states the purpose and names `abf4d6a`.
**Verification:** `grep -rniE "tts|whisperx|hyperframes|render|qc" skills commands templates` → only owner-supplied-video wording; `tests/test_plugin_files.py` passes.
**Depends on:** 2 · **Size:** M

- [ ] **Step 1: Rewrite.**
- [ ] **Step 2: Run the suite.** Expected: PASS.
