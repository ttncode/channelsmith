# Review — 20261127-loudnorm-true-peak-overshoots-after-aac

lenses: reviewer reported, blind-hunter reported, edge-case-hunter reported, verification-gap reported, intent-alignment reported, code-review-specialist reported, security-auditor reported, test-engineer reported

Scope — predicted 2 · actual 2 (plus `skills/produce/SKILL.md`, fixed in review)

Rules: no rule routed to this change.

## Triage log

Readers: R reviewer, B blind-hunter, E edge-case-hunter, V verification-gap, I intent-alignment, C code-review-specialist, S security-auditor, T test-engineer.

| # | Readers | Location | Finding | Verdict | Grade | Route |
|---|---|---|---|---|---|---|
| 1 | R B V C | skills/produce/SKILL.md:25 | still says loudnorm targets "true peak −1.5 dBTP"; an agent reading it may revert the constant | confirmed | Minor · Likely | fixed (doc) |
| 2 | V I T C B E | tests/test_produce.py:271 | no test measures true peak of the AAC-encoded output; the new test checks the argv only | confirmed; the owner's render re-made with this tree measures −14.5 LUFS, −2.2 dBTP, QC `pass` | Important · Possible | discuss |
| 3 | T E C | scripts/produce.py:31 | AAC overshoot depends on content: T measured pink noise at TP −2.5 → −0.6 dBTP (fails); gated tones fine | confirmed for broadband audio; this channel's Shorts are voice only, no music bed | Important · Possible | discuss |
| 4 | B C | scripts/produce.py:79 | AAC codec and bitrate not pinned; the margin holds for ffmpeg's default AAC 128k | confirmed | Minor · Possible | note |
| 5 | B C E | tests/test_produce.py:281, produce.py:30 | margin 1.0 in the test vs "about 0.5 dB" in the comment; nothing ties them | confirmed: 1.0 is the measured 0.5 plus headroom | Minor · Possible | note |
| 6 | B T | single-pass loudnorm | integrated loudness at TP −2.5 is −14.5 LUFS, 0.5 LU inside the band, unguarded on AAC | confirmed | Minor · Possible | note |
| 7 | B C | tests/test_produce.py:187 | pre-existing real-ffmpeg test hardcodes −1.5 and writes PCM | confirmed, pre-existing | Minor · Unlikely | deferred |
| 8 | E | tests/test_produce.py:278 | filter parse breaks if LOUDNORM gains a chained filter | confirmed; the test then errors loudly | Minor · Unlikely | drop |
| 9 | R | scripts/produce.py:30 | comment repeats QC's −1.5 value | confirmed; the test guards the relation | Minor · Unlikely | drop |
| 10 | B | diff line 48 | reviewed patch shows the pre-format line | false: `ruff format` ran before the readers; the working tree is the reflowed form, lint exit 0 | — | drop |
| 11 | S | — | no security finding | — | — | — |

## Fixed

- fixed #1 skills/produce/SKILL.md:25 — doc-only, no test can fail on prose; now "true peak target −2.5 dBTP, under QC's −1.5 limit"; suite green after.

## Rulings

- Ruling: #2/#3 not fixed here — the brief scopes the fix to the measured speech render, and the channel's Shorts carry no music bed; a real AAC test with broadband audio would fail today, so it needs a design choice (higher AAC bitrate, two-pass loudnorm, or measure-and-retry) — cost if wrong: a render with dense audio hard-fails QC after a full render, which QC catches before publish.

## Deferred

- #2/#3: a `needs_ffmpeg` test through `normalise_loudness` into `.mp4` asserting `true_peak_dbtp <= MAX_TRUE_PEAK_DBTP` and LUFS in band, plus the approach for broadband audio (pin `-c:a aac -b:a 192k`+, two-pass, or retry).
- #7: the PCM real-ffmpeg test's hardcoded −1.5.

## Declined to judge

- Whether a future music bed is in scope for this channel: the owner decides.
