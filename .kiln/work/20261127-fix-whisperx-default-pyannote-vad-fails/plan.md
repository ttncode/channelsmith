# Use Silero VAD for whisperX Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: use kiln-implement to work this plan task by task. Steps use checkbox (`- [ ]`) syntax, and a checked box is a claim kiln re-checks rather than believes.

**Goal:** `showrunner voice` transcribes the spoken script with whisperX and writes `voice.json`.

**Architecture:** Pass `--vad_method silero` so whisperX does not load the pyannote VAD checkpoint that torch 2.6+ refuses.

**Tech Stack:** Python 3.12, pytest; whisperX 3.7.2 as an installed tool.

**Spec:** `docs/design.md` (listen pass); brief `.kiln/work/20261127-fix-whisperx-default-pyannote-vad-fails/brief.md`.

## Global Constraints

- No new dependency.

## Risk flags

- none

## Review Focus

- None found: the argv is a constant list with no input classes beyond the audio path, already covered.

---

### Task 1: whisperX argv uses Silero VAD

**Files:**
- Modify: `scripts/tools.py` (`whisperx_argv`)
- Test: `tests/test_tools.py` (`test_whisperx_argv`)

**Acceptance:** the argv carries `--vad_method silero` before `--output_format`.
**Verification:** `.venv/bin/python -m pytest -q -p no:cacheprovider` → all pass.
**Depends on:** none · **Size:** XS

- [ ] **Step 1: Update the test** — the expected list gains `"--vad_method", "silero"` after `"int8"`.
- [ ] **Step 2: Run it** — Expected: FAIL (argv lacks the flag).
- [ ] **Step 3: Implement** — add the two items to `whisperx_argv`.
- [ ] **Step 4: Run the suite** — Expected: PASS.
