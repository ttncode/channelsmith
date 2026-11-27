# Review — 20261127-fix-showrunner-voice-fails-chatterbox-needs

lenses: reviewer reported, blind-hunter reported, edge-case-hunter reported, verification-gap reported, intent-alignment reported, code-review-specialist reported, security-auditor reported, test-engineer reported

Scope — predicted 4 · actual 4

Rules: no rule routed to this change.

## Triage log

Readers: R reviewer, B blind-hunter, E edge-case-hunter, V verification-gap, I intent-alignment, C code-review-specialist, S security-auditor, T test-engineer.

| # | Readers | Location | Finding | Verdict | Grade | Route |
|---|---|---|---|---|---|---|
| 1 | V T B R C I | scripts/tts_chatterbox.py main | no test runs `main`; the `wav.squeeze(0).tolist()` glue and `model.sr` are unchecked | confirmed; `chatterbox-tts` is pinned at 0.1.7, whose `generate` returns `(1, N)` (the scratch run wrote 9 mono beats through the same line), and the owner's end-to-end `showrunner voice` run checks the glue | Important · Unlikely | note |
| 2 | E B T | write_wav clamp | NaN sample: `min(1.0, nan)` is 1.0, so it becomes +32767 silently | confirmed; S's "round(nan) raises" is false, the clamp runs first | Minor · Unlikely | drop |
| 3 | E B | main | a `(C, N)` multi-channel tensor gives nested lists and a TypeError | confirmed in principle; chatterbox 0.1.7 is mono | Minor · Unlikely | drop |
| 4 | T B | tests | in-range samples (0.5 → 16384) never read back | confirmed; the clamp test pins the scale at the ends | Minor · Possible | note |
| 5 | R C S B | scripts/produce.py tts_argv | torchaudio, torch and Python still unpinned, so drift can break the run again | confirmed, pre-existing | Minor · Possible | deferred |
| 6 | S | PERTH_PKG_RESOURCES | `setuptools<81` has no lower bound (old CVEs) | confirmed; uv takes the highest match (80.x), and perth uses only `pkg_resources.resource_filename` | Minor · Unlikely | drop |
| 7 | B | tts_argv | `--with torchaudio` kept without saying why | confirmed; chatterbox imports torchaudio itself (brief) | Minor · Likely | note |
| 8 | B | voice prompt path | `audio_prompt_path` may load through torchaudio and hit torchcodec | maybe-false: this channel passes no voice prompt; settles on the first run with one | Minor · Unlikely | note |
| 9 | B S | — | nothing fails fast when perth's watermarker is None; doctor does not check the TTS environment | confirmed | Minor · Possible | deferred |
| 10 | B | write_wav | partial WAV if writing fails | false: the PCM array is built before `wave.open` (C) | — | drop |
| 11 | B | write_wav | float32 → 16-bit output | false: the concat step writes `pcm_s16le` anyway | — | drop |
| 12 | T | write_wav | `array("h")` uses native byte order | confirmed; big-endian hosts only, none supported | Minor · Unlikely | drop |
| 13 | B C | write_wav | per-sample Python loop is slow | confirmed; seconds per beat against minutes of generation | Minor · Unlikely | drop |
| 14 | C | tests/test_produce.py | `argv.index` raises ValueError, not an assertion | confirmed; the test still fails | Minor · Unlikely | drop |
| 15 | S R C | repo root | untracked 0-byte dotfiles (sandbox mounts) could be staged | confirmed; SHIP stages the four paths by name | Minor · Possible | note |

## Fixed

- None: no finding reached a *fix now* cell.

## Rulings

- None.

## Deferred

- #5 pin torch, torchaudio and Python for the chatterbox environment (needs a known-good set measured on the owner's machine).
- #9 a `doctor` check that the chatterbox environment resolves and its watermarker loads.

## Declined to judge

- Voice speed: the scratch run spoke 38.5 s for a script the lint estimates at 53.2 s; whether that pace suits the "calm explainer" persona is the owner's call after listening.
