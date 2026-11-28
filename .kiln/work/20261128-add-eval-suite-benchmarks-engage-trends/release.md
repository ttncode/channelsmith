# Release — eval suite for the engage and trends skills

- `evals/`: three `claude plugin eval` cases (`engage-triage`, `engage-reply-drafts`, `trends-pick`) with fixtures, sample answers, regex graders and judges whose criteria carry what they check against.
- `tests/test_evals.py`: runs every regex grader against right and wrong sample answers, checks the triage vocabulary against `select_replies`, the tool grant, the setup script and the fixtures.
- `.gitignore`: `evals/results/`.
- Baseline 2026-11-28: 1.0 on all three cases, $0.34 for one pass.
