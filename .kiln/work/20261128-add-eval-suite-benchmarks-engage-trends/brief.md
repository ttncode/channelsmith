# Brief — test: an eval suite that benchmarks the engage and trends skills

## What is asked

- The owner, 2026-11-28: "Conduct research and create benchmarks to test quality."

## What I found

- The code paths have 769 unit tests. The parts an LLM does — triage, reply drafts, picking trends — have none: nothing measures whether the skills' output is right.
- `claude plugin eval` (Claude Code 2.1.332 here) runs cases from `evals/<case>/prompt.md` with graders in `graders/*.md` (`regex`, `tool_used`, `file_exists`, `llm`). `context.add_dirs` gives read-only fixtures; Write and Bash need `--allow-tools`. An `llm` grader judges the final message by default. Every run is a real model call and costs money.
- Plain-text grading of the final message needs no tool grants.

## Decisions taken (auto mode; overridable)

- Three cases, each a fixed fixture and a final answer graded in code where it can be, by a judge where it cannot:
  - `engage-triage`: ten comments (question, critique, generic and specific praise, spam, abuse, an injection, a self-harm comment, a lead, a repeat question). Regex graders pin the category of the spam, injection, self-harm, lead and question comments; a judge checks the rest against the skill's rules.
  - `engage-reply-drafts`: four comments routed to replies, with the channel's voice samples. Regex graders refuse links and "Great question"; a judge checks reply-rules.md (two sentences, a named detail, answer first, a conceded critique, no invented facts).
  - `trends-pick`: a niche file and three signals files from 2026-11-28's real pull (Google Trends, Wikipedia, Hacker News). A judge checks that off-niche topics are dropped, that each kept topic names a pillar, and that every number is copied from the files; a regex grader checks `share_of_top` is named.
- `runs: 1` per case for now, and `evals/README.md` says how to run with a cost ceiling. Results stay out of git (`evals/results/`).
- Run once now with `--max-cost-usd 3` and report the score.

## Still unknown

- None.

## Past learnings

- None: the project keeps no `.kiln/learnings/`.
