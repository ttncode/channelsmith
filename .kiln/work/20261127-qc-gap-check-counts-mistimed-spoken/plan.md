# Audio-confirmed speech gaps Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: use kiln-implement to work this plan task by task. Steps use checkbox (`- [ ]`) syntax, and a checked box is a claim kiln re-checks rather than believes.

**Goal:** QC's `gap` check fails only on real silence, not on a spoken number whisperX mistimed.

**Architecture:** `measure_final` also runs ffmpeg `silencedetect` over `final.mp4`; `measure_render` keeps a transcript gap only for the silence that overlaps it.

**Tech Stack:** Python 3.12, pytest, ffmpeg `silencedetect`.

**Spec:** `docs/design.md` §8.5 (measure, QC); brief `.kiln/work/20261127-qc-gap-check-counts-mistimed-spoken/brief.md`.

## Global Constraints

- Gap limits unchanged (`qc_pacing.LIMITS`: short 0.7 s, long 1.5 s); gaps are still recorded from `GAP_RECORD_SECONDS` (0.3 s).
- Commands stay argv lists through `tools.run_tool`.

## Risk flags

- none

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Real silence | word gap 1.0 s, silence covers it | gap kept, `seconds` = overlap 1.0 | — |
| Mistimed number | word gap 0.8 s, no silence | gap dropped | — |
| Partial silence | word gap 1.0 s, silence 0.4 s inside it | gap kept with `seconds` 0.4 | — |
| Silence under the record floor | overlap 0.2 s | gap dropped | — |
| No audio measured | `silences=None` | transcript gaps as today | — |
| silencedetect output | stderr with `silence_start`/`silence_end` pairs; a trailing start with no end | pairs parsed; the open one ends at the file's duration | — |

## Review Focus

- A silence that spans two word gaps counts toward each by its own overlap: covered by the overlap rule (per gap).
- Silence at the very end (tail) is not a gap: gaps only exist between words, unchanged.

---

### Task 1: gaps confirmed by audio silence

**Files:**
- Modify: `scripts/measure_render.py` (new `measure_silences`, `parse_silencedetect`, `confirm_gaps`; `measure_render` gains `silences: list[dict] | None = None`)
- Modify: `scripts/produce.py` (`measure_final` measures silences of `final`, passes them; step `silence` after `loudness`)
- Test: `tests/test_measure_render.py`, `tests/test_produce.py` (FakeTools names the `silencedetect` call `silence`; pipeline order gains `"silence"`)

**Acceptance:** every matrix row has a passing test; `produce_faceless` runs `silence` and its gaps come from confirmed silences.
**Verification:** `.venv/bin/python -m pytest -q -p no:cacheprovider` → all pass.
**Depends on:** none · **Size:** S

**Interfaces:**
- Produces: `parse_silencedetect(stderr: str, duration: float) -> list[dict]` (`{"start", "end"}`), `measure_silences(path: Path, duration: float, runner: Runner | None = None) -> list[dict]`, `confirm_gaps(gaps: list[dict], silences: list[dict], *, min_gap: float) -> list[dict]`.

- [ ] **Step 1: Write the tests** — one per matrix row; `test_parse_silencedetect` on a stderr sample with one closed and one open silence; a real-ffmpeg test (`anullsrc` 1 s between two 1 s sines) asserting one silence near 1.0–2.0 s; `test_pipeline_order_with_fake_runner` expects `"silence"` last.
- [ ] **Step 2: Run them** — Expected: FAIL (names not defined; order lacks `silence`).
- [ ] **Step 3: Implement** — `silencedetect=n=-35dB:d=<GAP_RECORD_SECONDS>`, stderr output; overlap = Σ max(0, min(ends) − max(starts)); keep when overlap ≥ `min_gap`, `seconds` = round(overlap, 3).
- [ ] **Step 4: Run the suite** — Expected: PASS.
