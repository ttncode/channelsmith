# Loudnorm true-peak margin Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: use kiln-implement to work this plan task by task. Steps use checkbox (`- [ ]`) syntax, and a checked box is a claim kiln re-checks rather than believes.

**Goal:** a normalised render passes QC's true-peak limit after the AAC encode.

**Architecture:** loudnorm targets a true peak 1 dB under QC's limit, the margin the AAC encode eats.

**Tech Stack:** Python 3.12, pytest, ffmpeg loudnorm.

**Spec:** `docs/design.md` (loudness, QC); brief `.kiln/work/20261127-loudnorm-true-peak-overshoots-after-aac/brief.md`.

## Global Constraints

- Delivery: −14 LUFS ±1, true peak ≤ −1.5 dBTP, 48 kHz (QC limit unchanged).

## Risk flags

- none

## Review Focus

- None found: one constant; the owner's render is the measured case.

---

### Task 1: loudnorm targets a true peak under QC's limit

**Files:**
- Modify: `scripts/produce.py` (`LOUDNORM`, `normalise_loudness` docstring)
- Test: `tests/test_produce.py`

**Acceptance:** the loudnorm `TP` is at least 1 dB below `qc_pacing.MAX_TRUE_PEAK_DBTP`.
**Verification:** `.venv/bin/python -m pytest -q -p no:cacheprovider` → all pass.
**Depends on:** none · **Size:** XS

- [ ] **Step 1: Write the test** — `test_loudnorm_true_peak_leaves_aac_margin`: parse `TP=` from the loudnorm `-af` argument of a `produce_faceless` run (FakeTools); assert `tp <= MAX_TRUE_PEAK_DBTP - 1.0`.
- [ ] **Step 2: Run it** — Expected: FAIL (`-1.5 <= -2.5` is false).
- [ ] **Step 3: Implement** — `LOUDNORM = "loudnorm=I=-14:TP=-2.5:LRA=11"` with a one-line why comment; docstring says the target is −2.5.
- [ ] **Step 4: Run the suite** — Expected: PASS.
