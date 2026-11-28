# Review — 20261128-fix-doctor-reports-sandbox-read-only

lenses: reviewer reported, blind-hunter reported, edge-case-hunter reported, verification-gap reported, intent-alignment reported, code-review-specialist reported, security-auditor reported, test-engineer reported

Scope — predicted 0 · actual 2

Rules: no rule routed to this change.

## Triage log

Readers: R reviewer, B blind-hunter, E edge-case-hunter, V verification-gap, I intent-alignment, C code-review-specialist, S security-auditor, T test-engineer.

| # | Readers | Location | Finding | Verdict | Grade | Route |
|---|---|---|---|---|---|---|
| 1 | E R C I T S | doctor.py `probe_write` | a refusal from `mkdir` or `chmod` counted as protected though the directory might take a file; the owner's sandbox case was exactly that (EROFS from `chmod`) | confirmed | Important · Likely | fixed |
| 2 | E | doctor.py `probe_write` | a written probe that cannot be removed counted as protected | confirmed | Minor · Possible | fixed |
| 3 | S | doctor.py `decisions_check` | the default sandbox makes the check pass with no rule set; the file tools and unsandboxed commands stay open, and the pass hid the settings entries | confirmed | Important · Likely | fixed |
| 4 | B E C T | errno-less PermissionError | now fails | confirmed; the OS always sets errno; moot with the probe returning a verdict | Minor · Unlikely | drop |
| 5 | B E | EROFS on a broken mount | reported as protected | confirmed; the owner's own approve then fails loudly | Minor · Unlikely | note |
| 6 | R B C | doctor.py | a 106-character line | false: reformatted | — | drop |
| 7 | R T | tests | the EPERM and EACCES cases test no new path | confirmed; kept as matrix rows | Minor · Unlikely | note |
| 8 | C | .kiln/config.json | flags changed | false: not staged | — | drop |

## Fixed

- fixed #1 only the write's refusal counts — test_a_refused_chmod_alone_does_not_count_as_protected RED→GREEN, suite 739/739
- fixed #2 — test_a_probe_that_was_written_counts_as_writable_even_if_it_cannot_be_removed RED→GREEN, suite 739/739
- fixed #3 the pass names the settings entries — test_a_pass_still_names_the_settings_entries RED→GREEN, suite 739/739

## Rulings

- None.

## Deferred

- None.

## Declined to judge

- None.
