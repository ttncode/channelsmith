# Review — 20261127-qc-gap-check-counts-mistimed-spoken

lenses: reviewer reported, blind-hunter reported, edge-case-hunter reported, verification-gap reported, intent-alignment reported, code-review-specialist reported, security-auditor reported, test-engineer reported

Scope — predicted 4 · actual 4

Rules: no rule routed to this change.

## Triage log

Readers: R reviewer, B blind-hunter, E edge-case-hunter, V verification-gap, I intent-alignment, C code-review-specialist, S security-auditor, T test-engineer.

| # | Readers | Location | Finding | Verdict | Grade | Route |
|---|---|---|---|---|---|---|
| 1 | T B E S | measure_render.py `measure_render` | no silence events (format change, no audio) → `silences == []` drops every gap; QC passes dead air | confirmed | Important · Possible | fixed |
| 2 | T B I | tests/test_produce.py | pipeline test never shows silences reach `measure_render`; FakeTools words have no gap | confirmed | Important · Possible | fixed |
| 3 | E | measure_render.py `SILENCE_EVENT` | `2.08333e-05` parsed as 2.08333 | confirmed | Minor · Possible | fixed |
| 4 | R I | real renders | fix not shown on the failing `final.mp4` files | false: measured on all three plus #1 with this code — transcript max 0.761/0.821/0.841/0.681 s → confirmed max 0.388/0.465/0.393/0.548 s, so real pauses still register | — | drop |
| 5 | B E C I R | produce.py `measure_final` | silences measured on the mix; a music bed above −35 dB would hide real gaps | confirmed as future risk; the composition carries the voice only, no music step exists | Minor · Possible | note |
| 6 | B E R | measure_render.py `measure_silences` | `d=0.3` misses a pause split into runs under 0.3 s (QC more lenient) | confirmed | Minor · Possible | note |
| 7 | V T | `confirm_gaps` | summing several silences in one gap unpinned; sum vs longest run undecided | confirmed | Minor · Possible | note |
| 8 | B C | `confirm_gaps` | confirmed gap keeps transcript `start`/`end` while `seconds` is the silent part | confirmed; consumers read `seconds` and position only | Minor · Unlikely | note |
| 9 | B | measure.json | measured silences and dropped gaps not recorded for audit | confirmed | Minor · Possible | deferred |
| 10 | B | docs/design.md §8.5 | design does not mention silencedetect confirmation | confirmed | Minor · Likely | deferred |
| 11 | E T | `parse_silencedetect` | two starts in a row overwrite; end without start ignored | confirmed; silencedetect alternates on a mono mix | Minor · Unlikely | drop |
| 12 | E T | `confirm_gaps` | `>=` here vs `>` in `speech_gaps` | confirmed | Minor · Unlikely | drop |
| 13 | R | measure_silences | no `-vn`, video decoded needlessly | confirmed, matches `measure_loudness` | Minor · Unlikely | drop |
| 14 | C B | produce.py | duration parsed twice; steps list kept by hand | confirmed, pre-existing pattern | Minor · Unlikely | drop |
| 15 | S | — | no security finding | — | — | — |

## Fixed

- fixed #1 fail-open on no measured silence — test_no_silence_measured_keeps_the_transcript_gaps RED→GREEN, suite 734/734
- fixed #2 pipeline wiring unverified — test_measured_silence_confirms_the_pipeline_gaps, proven by undoing the `silences=` wiring (RED, seconds 1.2) then restoring (GREEN), suite 734/734
- fixed #3 scientific-notation timestamps — test_parse_silencedetect_reads_scientific_notation RED→GREEN, suite 734/734

## Rulings

- None.

## Deferred

- #9 record the measured silences (or the dropped transcript gaps) in `measure.json` for audit.
- #10 `docs/design.md` §8.5: gaps are confirmed against ffmpeg `silencedetect`.
- #5 when a music bed is added, measure silence on the voice track rather than the mix.

## Declined to judge

- Sum of silent parts versus longest single silence as a gap's length (#7): the owner's call on what counts as dead air.
