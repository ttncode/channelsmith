# Brief — fix: QC fails every render on true peak after the AAC encode

Follows `20261127-fix-whisperx-default-pyannote-vad-fails` (PR #10, merged).

## What is asked

- `showrunner make` on the owner's first Short renders, then QC hard-fails: `loudness` value `{"lufs": -14.4, "true_peak_dbtp": -1.0}`, limit `−14 ±1 LUFS, true peak ≤ −1.5 dBTP`.

## What I found

- `produce.LOUDNORM` is `loudnorm=I=-14:TP=-1.5:LRA=11`: the target true peak equals QC's limit (`qc_pacing.MAX_TRUE_PEAK_DBTP = -1.5`), with no margin.
- `normalise_loudness` writes `final.mp4`, so ffmpeg re-encodes the audio to AAC after loudnorm. On the owner's render (`video.mp4`, 41.4 s of speech), measured with `ebur128=peak=true`:

| loudnorm TP | output | integrated | true peak |
|---|---|---|---|
| −1.5 | PCM wav, before AAC | −14.3 LUFS | −1.5 dBTP |
| −1.5 | AAC 128k (today) | −14.4 | −1.0 |
| −2.0 | AAC 128k | −14.4 | −1.6 |
| −2.5 | AAC 128k | −14.5 | −2.2 |
| −1.5 | AAC 256k | −14.3 | −1.5 |

- The AAC encode adds about 0.5 dB of true peak. TP −2.5 leaves 0.7 dB of margin and keeps loudness inside −14 ±1.
- `tests/test_produce.py` checks the loudnorm argv's `-ar 48000` only.

## Decisions taken (auto mode; overridable)

- Target TP −2.5 in `LOUDNORM`; QC's limit stays −1.5 (the delivery spec). Not a two-pass loudnorm: one constant fixes the measured overshoot.

## Still unknown

- None.

## Past learnings

- None: the project keeps no `.kiln/learnings/`.
