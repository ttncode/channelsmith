# Fix the chatterbox voice run Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: use kiln-implement to work this plan task by task. Steps use checkbox (`- [ ]`) syntax, and a checked box is a claim kiln re-checks rather than believes.

**Goal:** `showrunner voice` speaks a script with chatterbox and writes each beat's WAV.

**Architecture:** Pin `setuptools<81` in the uv environment so perth's watermarker imports; write the WAV with the stdlib `wave` module instead of `torchaudio.save`, which now needs torchcodec.

**Tech Stack:** Python 3.12 stdlib (`wave`, `array`), pytest; chatterbox-tts 0.1.7 in its own uv environment.

**Spec:** `docs/design.md` §4 (TTS in its own environment); brief `.kiln/work/20261127-fix-showrunner-voice-fails-chatterbox-needs/brief.md`.

## Global Constraints

- The plugin's own venv gets no torch or numpy.
- No new dependency in `pyproject.toml`.

## Risk flags

- none

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|---------------|----------------------------|----------------|
| Normal samples | floats in [-1, 1], rate 24000 | mono 16-bit WAV at 24000 Hz, one frame per sample | — |
| Out-of-range samples | 1.5, -2.0 | clamped to 32767 and -32767 | — |
| uv environment | `tts_argv("chatterbox", …)` | argv carries `--with setuptools<81` | — |

## Review Focus

- A sample of exactly 1.0 or -1.0 must not overflow int16: covered by the clamp row.

---

### Task 1: Voice run writes audio

**Files:**
- Modify: `scripts/tts_chatterbox.py` (`main`, new `write_wav`)
- Modify: `scripts/produce.py` (`tts_argv`)
- Test: `tests/test_tts_chatterbox.py` (new), `tests/test_produce.py`

**Acceptance:** `write_wav` writes a readable mono 16-bit WAV with clamped samples; `tts_argv` pins `setuptools<81`; `main` no longer imports torchaudio.
**Verification:** `.venv/bin/python -m pytest -q -p no:cacheprovider` → all pass.
**Depends on:** none · **Size:** S

**Interfaces:**
- Produces: `write_wav(path: Path, samples: Sequence[float], sample_rate: int) -> None`.

- [ ] **Step 1: Write the failing tests**
  - `test_write_wav_is_mono_16_bit_at_the_rate`: `write_wav(p, [0.0, 0.5, -0.5], 24000)`; `wave.open(p)` gives 1 channel, sample width 2, rate 24000, 3 frames.
  - `test_write_wav_clamps_out_of_range_samples`: `[1.5, -2.0]` read back as `array('h')` equals `[32767, -32767]`.
  - `test_tts_argv_pins_setuptools_for_perth`: `"setuptools<81"` follows a `--with` in `tts_argv("chatterbox", …)`.
- [ ] **Step 2: Run them** — Expected: FAIL (`write_wav` not defined; no setuptools pin).
- [ ] **Step 3: Implement** `write_wav` with `wave` and `array('h')`; `main` calls it with `wav.squeeze(0).tolist()` and `model.sr`; add `"--with", "setuptools<81"` to the argv.
- [ ] **Step 4: Run the suite** — Expected: PASS.
