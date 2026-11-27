# Brief — fix: QC's gap check counts a spoken number as silence

Follows `20261127-loudnorm-true-peak-overshoots-after-aac` (PR #11, merged).

## What is asked

- `showrunner make` on three of the owner's Shorts hard-fails QC `gap` (limit ≤ 0.7 s): 0.761 s at 8.976 s, 0.821 s at 16.86 s, 0.841 s at 14.996 s.

## What I found

- Each gap sits right after a year in `words.json`:
  - `1954,[8.696-8.976] psychologist[9.737-10.357]`
  - `2018,[16.339-16.74] a[16.76-16.86] survey[17.681-18.002]`
  - `2018,[14.756-14.996] researcher[15.837-16.258]`
- `ffmpeg silencedetect=n=-35dB:d=0.25` over each window of `voice.wav` finds no silence at all: the voice is speaking through every "gap".
- whisperX's wav2vec2 aligner has no digits in its character set, so a digit token gets a squeezed span. The words beside it then carry the time the spoken number took, as in `a[16.76-16.86]` before the second gap.
- `measure_render.speech_gaps` already bridges a word with no timing ("often a number"). A digit word whose timing came back wrong is not bridged.

## Decisions taken (auto mode; overridable)

- Confirm each transcript gap against the audio: `ffmpeg silencedetect` (−35 dB, at least `GAP_RECORD_SECONDS`) over `final.mp4`; a gap counts only for the silence that overlaps it. Not "bridge digit words": in the second case the squeezed time lands one word later (`a` → `survey`), so a word rule misses it, while the audio is the ground truth for dead air.
- `measure_render` takes the silences as an optional argument; `None` keeps today's transcript-only gaps for callers that have no audio.

## Still unknown

- None.

## Past learnings

- None: the project keeps no `.kiln/learnings/`.
