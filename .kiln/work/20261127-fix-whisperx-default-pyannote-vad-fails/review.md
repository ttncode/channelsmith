# Review — 20261127-fix-whisperx-default-pyannote-vad-fails

lenses: reviewer reported, blind-hunter reported, edge-case-hunter reported, verification-gap reported, intent-alignment reported, code-review-specialist reported, security-auditor reported, test-engineer reported

Scope — predicted 2 · actual 2

Rules: no rule routed to this change.

## Triage log

Readers: R reviewer, B blind-hunter, E edge-case-hunter, V verification-gap, I intent-alignment, C code-review-specialist, S security-auditor, T test-engineer.

| # | Readers | Location | Finding | Verdict | Grade | Route |
|---|---|---|---|---|---|---|
| 1 | R B E C T S | scripts/doctor.py:34 | install hint `pipx install whisperx` is unpinned: a fresh install pulls torch ≥2.9 (breaks whisperX) and an old whisperX lacks `--vad_method` | confirmed; the line predates this change, which makes an old whisperX fail on the new flag | Important · Possible | deferred |
| 2 | S B E C | whisperx vads/silero.py:26-30 | Silero loads through `torch.hub` from GitHub with `trust_repo=True`, unpinned, on a cache miss | confirmed (S read the installed source); needs an upstream compromise; the cache is populated here | Minor · Unlikely | note |
| 3 | E B C | first run | Silero and the alignment model need the network once | confirmed; the alignment model already needed it | Minor · Possible | note |
| 4 | I T B | tests | the argv test cannot show transcription succeeds | confirmed; the owner's run `showrunner voice` exit 0, `listen` exit 0 (WER 0.045) with this tree proves it | Minor · Unlikely | note |
| 5 | B | docs/design.md 135, 505 | design does not say whisperX now uses Silero for VAD | confirmed | Minor · Likely | note |
| 6 | B | speech timings | VAD change may shift word timings used by QC pacing | maybe-false: settles when QC runs on batch-01 | Minor · Possible | note |
| 7 | T | tests/test_produce.py | no failing-whisperx step test | confirmed; `run_tool` names the step the same way for every tool (render test) | Minor · Unlikely | drop |
| 8 | B | release notes | no release.md yet | false: written at SHIP | — | drop |

## Fixed

- None: no finding reached a *fix now* cell.

## Rulings

- None.

## Deferred

- #1 pin the whisperX install hint in `doctor.py` to the working command (`uv tool install --python 3.13 whisperx==3.7.2 --with "torch<2.9" --with "torchaudio<2.9" --index https://download.pytorch.org/whl/cpu`), and a doctor check that `whisperx --help` lists `--vad_method`.

## Declined to judge

- Silero versus pyannote segment quality: the owner judges on real output.
